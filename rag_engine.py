import math
import os
import re
from typing import List, Dict, Any, Optional
from google import genai

def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)

class CodeChunk:
    def __init__(self, file_path: str, start_line: int, end_line: int, content: str, symbol_name: str = ""):
        self.file_path = file_path
        self.start_line = start_line
        self.end_line = end_line
        self.content = content
        self.symbol_name = symbol_name
        self.embedding: Optional[List[float]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "file_path": self.file_path,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "symbol_name": self.symbol_name,
            "content": self.content
        }

class RAGCodeIndex:
    """
    Code chunking and semantic vector search index powered by Gemini embeddings.
    Allows large repositories to be indexed and searched semantically.
    """
    def __init__(self, gemini_api_key: Optional[str] = None):
        self.api_key = gemini_api_key or os.getenv("GEMINI_API_KEY")
        self.client = genai.Client(api_key=self.api_key) if self.api_key else None
        self.chunks: List[CodeChunk] = []
        self._indexed_files: Dict[str, str] = {} # path -> content hash

    def chunk_file(self, file_path: str, content: str) -> List[CodeChunk]:
        """
        Splits source code into logical chunks based on function/class definitions
        or fixed overlapping windows for other files.
        """
        chunks = []
        lines = content.splitlines()
        total_lines = len(lines)

        if total_lines == 0:
            return chunks

        # Simple AST/Regex based chunker for Python, JS, TS, etc.
        def_pattern = re.compile(r"^(?:async\s+)?(?:def|class|function)\s+([a-zA-Z0-9_]+)")

        current_start = 1
        current_name = "module_header"
        current_lines = []

        for i, line in enumerate(lines, 1):
            match = def_pattern.match(line.strip())
            if match and len(current_lines) > 5:
                # Flush previous block
                chunk_text = "\n".join(current_lines)
                chunks.append(CodeChunk(file_path, current_start, i - 1, chunk_text, current_name))
                current_start = i
                current_name = match.group(1)
                current_lines = [line]
            else:
                current_lines.append(line)

            # If chunk is getting too big (> 80 lines), flush
            if len(current_lines) >= 80:
                chunk_text = "\n".join(current_lines)
                chunks.append(CodeChunk(file_path, current_start, i, chunk_text, current_name))
                current_start = i + 1
                current_name = f"block_{current_start}"
                current_lines = []

        if current_lines:
            chunk_text = "\n".join(current_lines)
            chunks.append(CodeChunk(file_path, current_start, total_lines, chunk_text, current_name))

        return chunks

    def index_files(self, files_dict: Dict[str, str]):
        """
        Indexes all files and generates embeddings for chunks.
        """
        new_chunks = []
        for path, content in files_dict.items():
            file_chunks = self.chunk_file(path, content)
            new_chunks.extend(file_chunks)

        self.chunks = new_chunks

        # Embed chunks in batch or sequential with fallback
        if not self.client or not self.chunks:
            return

        for chunk in self.chunks:
            try:
                # Create concise embedding text with file path and symbol
                text_to_embed = f"File: {chunk.file_path} Symbol: {chunk.symbol_name}\n{chunk.content}"
                res = self.client.models.embed_content(
                    model="gemini-embedding-001",
                    contents=text_to_embed[:1500]
                )
                if res and res.embeddings:
                    chunk.embedding = res.embeddings[0].values
            except Exception as e:
                # Rate limit or quota warning
                print(f"[RAG WARNING] Failed to embed chunk in {chunk.file_path}: {e}")
                break

    def semantic_search(self, query: str, top_k: int = 4) -> List[Dict[str, Any]]:
        """
        Performs semantic vector search against indexed code chunks.
        Falls back to keyword scoring if embeddings are missing.
        """
        if not self.chunks:
            return []

        query_embedding = None
        if self.client:
            try:
                res = self.client.models.embed_content(
                    model="gemini-embedding-001",
                    contents=query
                )
                if res and res.embeddings:
                    query_embedding = res.embeddings[0].values
            except Exception as e:
                print(f"[RAG] Semantic search fallback to keyword search: {e}")

        results = []
        query_terms = [q.lower() for q in query.split() if len(q) > 2]

        for chunk in self.chunks:
            score = 0.0
            if query_embedding and chunk.embedding:
                score = cosine_similarity(query_embedding, chunk.embedding)
            else:
                # Keyword match fallback
                content_lower = chunk.content.lower()
                matches = sum(1 for term in query_terms if term in content_lower)
                if matches > 0:
                    score = matches / max(1, len(query_terms))

            if score > 0.15:
                results.append((score, chunk))

        results.sort(key=lambda x: x[0], reverse=True)
        top_matches = results[:top_k]

        return [
            {
                "score": round(score, 3),
                "file_path": chunk.file_path,
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
                "symbol_name": chunk.symbol_name,
                "snippet": "\n".join(chunk.content.splitlines()[:15]) # first 15 lines
            }
            for score, chunk in top_matches
        ]
