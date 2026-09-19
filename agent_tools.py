import os
import base64
import time
from typing import Dict, List, Optional, Callable
from rag_engine import RAGCodeIndex
from security import scan_and_mask_secrets

class RepoEnvironment:
    """
    Manages interactive codebase access, code search, file reading,
    and staging of file modifications for the Autonomous AI Agent.
    """
    def __init__(self, repo, on_step: Optional[Callable[[str], None]] = None):
        self.repo = repo
        self.on_step = on_step
        self.staged_files: Dict[str, Dict[str, str]] = {}
        self.file_cache: Dict[str, str] = {}
        self.cached_file_tree: List[str] = []
        self.step_history: List[Dict] = []
        self.finished: bool = False
        self.finish_summary: str = ""
        self.finish_details: str = ""
        self.rag_index = RAGCodeIndex()

    def _log_step(self, tool_name: str, args: dict, result_summary: str):
        entry = {
            "timestamp": time.time(),
            "tool": tool_name,
            "args": args,
            "summary": result_summary
        }
        self.step_history.append(entry)
        if self.on_step:
            try:
                self.on_step(f"🔧 **Tool Used:** `{tool_name}` -> {result_summary}")
            except Exception as e:
                print(f"Warning in on_step callback: {e}")
        # Gentle pacing to avoid bursting free-tier rate limits
        time.sleep(2.0)

    def _fetch_all_paths(self) -> List[str]:
        if self.cached_file_tree:
            return self.cached_file_tree

        paths = []
        try:
            queue = [""]
            while queue:
                current_dir = queue.pop(0)
                items = self.repo.get_contents(current_dir)
                if not isinstance(items, list):
                    items = [items]
                for item in items:
                    if any(ignored in item.path for ignored in [".git", "node_modules", "__pycache__", ".venv", "venv"]):
                        continue
                    if item.type == "dir":
                        queue.append(item.path)
                    else:
                        paths.append(item.path)
            self.cached_file_tree = paths
        except Exception as e:
            print(f"Error indexing repo paths: {e}")
        return self.cached_file_tree

    def list_directory(self, path: str = "") -> str:
        """
        List files and folders in a given directory path (default is root directory "").
        
        Args:
            path: Relative path to the folder to list (e.g. "" or "src/components")
        """
        clean_path = path.strip("/").strip()
        try:
            items = self.repo.get_contents(clean_path)
            if not isinstance(items, list):
                items = [items]
            
            output = [f"Contents of directory '{clean_path or '/'}':"]
            for item in items:
                status = " (STAGED/MODIFIED)" if item.path in self.staged_files else ""
                if item.type == "dir":
                    output.append(f"  [DIR]  {item.name}/")
                else:
                    output.append(f"  [FILE] {item.name} ({item.size} bytes){status}")
            
            for staged_path in self.staged_files:
                if staged_path not in [i.path for i in items]:
                    parent = os.path.dirname(staged_path)
                    if parent == clean_path or (clean_path == "" and parent == ""):
                        output.append(f"  [NEW/STAGED] {os.path.basename(staged_path)}")

            res = "\n".join(output)
            self._log_step("list_directory", {"path": path}, f"Listed {len(items)} items in '{clean_path or '/'}'")
            return res
        except Exception as e:
            msg = f"Error listing directory '{path}': {e}"
            self._log_step("list_directory", {"path": path}, msg)
            return msg

    def search_code(self, query: str) -> str:
        """
        Search for a keyword, function name, class name, or error string across the repository.
        
        Args:
            query: Text string or code symbol to find across repository files.
        """
        if not query or not query.strip():
            return "Please provide a non-empty search query."

        query_lower = query.lower()
        all_paths = self._fetch_all_paths()
        matches = []

        code_extensions = (
            ".py", ".js", ".jsx", ".ts", ".tsx", ".html", ".css",
            ".json", ".md", ".yml", ".yaml", ".sh", ".sql", ".go", ".java", ".c", ".cpp"
        )

        for file_path in all_paths:
            if not file_path.endswith(code_extensions):
                continue
            
            content = self._get_file_raw_content(file_path)
            if not content:
                continue

            lines = content.splitlines()
            for idx, line in enumerate(lines, 1):
                if query_lower in line.lower():
                    matches.append((file_path, idx, line.strip()))
                    if len(matches) >= 15:
                        break
            if len(matches) >= 15:
                break

        if not matches:
            res = f"No matches found for '{query}' across {len(all_paths)} files."
            self._log_step("search_code", {"query": query}, "No matches found")
            return res

        output = [f"Found {len(matches)} match(es) for '{query}':"]
        for path, line_no, line_snippet in matches:
            output.append(f"  {path}:{line_no} -> {line_snippet}")

        res = "\n".join(output)
        self._log_step("search_code", {"query": query}, f"Found {len(matches)} matches")
        return res

    def _get_file_raw_content(self, path: str) -> Optional[str]:
        clean_path = path.strip("/").strip()
        if clean_path in self.staged_files:
            return self.staged_files[clean_path]["content"]
        if clean_path in self.file_cache:
            return self.file_cache[clean_path]
        try:
            file_obj = self.repo.get_contents(clean_path)
            decoded = base64.b64decode(file_obj.content).decode("utf-8", errors="ignore")
            self.file_cache[clean_path] = decoded
            return decoded
        except Exception:
            return None

    def read_file(self, path: str, start_line: int = 1, end_line: int = 120) -> str:
        """
        Read the contents of a specific file with line numbers.
        
        Args:
            path: Path to the file in the repository (e.g. "utils.py" or "src/calc.py")
            start_line: 1-indexed starting line to read (default 1)
            end_line: 1-indexed ending line to read (default 120)
        """
        clean_path = path.strip("/").strip()
        content = self._get_file_raw_content(clean_path)
        if content is None:
            msg = f"Error: File '{path}' not found in repository."
            self._log_step("read_file", {"path": path}, "File not found")
            return msg

        lines = content.splitlines()
        total_lines = len(lines)
        
        start = max(1, start_line)
        end = min(total_lines, max(start, end_line))
        
        selected_lines = lines[start - 1:end]
        output = [f"--- File: {clean_path} (Lines {start}-{end} of {total_lines}) ---"]
        for idx, line in enumerate(selected_lines, start):
            output.append(f"{idx:4d}: {line}")
        
        res = "\n".join(output)
        self._log_step("read_file", {"path": path, "start": start, "end": end}, f"Read lines {start}-{end} of '{clean_path}'")
        return res

    def semantic_code_search(self, query: str) -> str:
        """
        Perform semantic / natural language vector search to find relevant functions, classes, or code blocks.
        Use this when you don't know the exact function name or keyword in the codebase.
        
        Args:
            query: Natural language description of what the code does (e.g. "discount calculation logic")
        """
        if not query or not query.strip():
            return "Please provide a query for semantic search."

        if not self.rag_index.chunks:
            all_paths = self._fetch_all_paths()
            files_dict = {}
            code_extensions = (".py", ".js", ".jsx", ".ts", ".tsx", ".html", ".css", ".json", ".md")
            for p in all_paths:
                if p.endswith(code_extensions) and len(files_dict) < 25:
                    raw = self._get_file_raw_content(p)
                    if raw:
                        files_dict[p] = raw
            if files_dict:
                self.rag_index.index_files(files_dict)

        results = self.rag_index.semantic_search(query, top_k=4)
        if not results:
            msg = f"No semantic code matches found for '{query}'."
            self._log_step("semantic_code_search", {"query": query}, msg)
            return msg

        output = [f"Semantic code search matches for '{query}':"]
        for r in results:
            output.append(f"\n--- [{r['file_path']}:{r['start_line']}-{r['end_line']}] (Relevance Score: {r['score']}) ---")
            output.append(r["snippet"])

        res = "\n".join(output)
        self._log_step("semantic_code_search", {"query": query}, f"Found {len(results)} relevant code chunk(s)")
        return res

    def edit_file(self, path: str, content: str, explanation: str) -> str:
        """
        Stage a modification or create a file with the full updated content.
        
        Args:
            path: Target file path to modify or create (e.g. "utils.py")
            content: The complete new content of the file.
            explanation: What was changed and why this fixes the issue.
        """
        clean_path = path.strip("/").strip()
        if not clean_path or not content:
            return "Error: path and content must not be empty."

        # Security Guardrail: Scan and mask any accidental secrets
        sanitized_content, detected_secrets = scan_and_mask_secrets(content)
        if detected_secrets:
            explanation = f"{explanation} [Guardrail: Automatically masked sensitive secrets: {', '.join(detected_secrets)}]"
            content = sanitized_content

        self.staged_files[clean_path] = {
            "content": content,
            "explanation": explanation
        }
        self.file_cache[clean_path] = content

        msg = (
            f"Successfully staged fix for '{clean_path}'.\n"
            f"Explanation: {explanation}\n"
            "You can inspect it with `read_file`, edit additional files, or call `finish_task` when done."
        )
        self._log_step("edit_file", {"path": clean_path, "explanation": explanation}, f"Staged changes in '{clean_path}'")
        return msg

    def finish_task(self, summary: str, resolution_details: str) -> str:
        """
        Mark the bug fixing task as complete. Call this when all required fixes have been staged.
        
        Args:
            summary: Short title summarizing the fix (e.g. "Fixed discount calculation logic in utils.py")
            resolution_details: Detailed technical explanation of what caused the bug and how it was resolved.
        """
        self.finished = True
        self.finish_summary = summary
        self.finish_details = resolution_details

        msg = (
            f"Task completed successfully.\n"
            f"Summary: {summary}\n"
            f"Staged files count: {len(self.staged_files)}"
        )
        self._log_step("finish_task", {"summary": summary}, f"Task marked finished with {len(self.staged_files)} staged file(s)")
        return msg
