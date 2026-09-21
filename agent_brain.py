import os
import time
import difflib
from typing import Optional, Callable, Dict, Any, List
from google import genai
from google.genai import types
from google.genai.errors import ClientError
from agent_tools import RepoEnvironment

import re

def execute_with_retry(fn, max_retries: int = 4, initial_delay: float = 8.0):
    """
    Executes a Gemini call with intelligent retry and backoff on 429 rate limit.
    """
    delay = initial_delay
    for attempt in range(1, max_retries + 1):
        try:
            return fn()
        except ClientError as e:
            err_str = str(e)
            if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                if attempt == max_retries:
                    raise
                # Parse exact retryDelay from API if provided
                match = re.search(r"retry in (\d+(?:\.\d+)?)s", err_str)
                if match:
                    delay = float(match.group(1)) + 2.0
                elif "retryDelay" in err_str:
                    match_delay = re.search(r"'retryDelay':\s*'(\d+)s'", err_str)
                    if match_delay:
                        delay = float(match_delay.group(1)) + 2.0
                print(f"[RATE LIMIT] Gemini 429 encountered. Waiting {delay:.1f}s before retry (Attempt {attempt}/{max_retries})...")
                time.sleep(delay)
                delay = max(delay * 1.5, 12.0)
            else:
                raise
        except Exception as e:
            if attempt == max_retries:
                raise
            print(f"[RETRY] Transient error: {e}. Retrying in {delay:.1f}s...")
            time.sleep(delay)
            delay *= 1.5

def generate_unified_diff(original_content: str, new_content: str, filename: str) -> str:
    """
    Generates a standard unified diff string between original and new file content.
    """
    orig_lines = original_content.splitlines(keepends=True)
    new_lines = new_content.splitlines(keepends=True)
    diff = difflib.unified_diff(
        orig_lines,
        new_lines,
        fromfile=f"a/{filename}",
        tofile=f"b/{filename}",
        lineterm=""
    )
    return "\n".join(diff)

def commit_and_create_pr(
    repo,
    issue_number: int,
    issue_title: str,
    staged_files: Dict[str, Dict[str, str]],
    finish_summary: str,
    finish_details: str,
    step_history: List[Dict]
) -> Dict[str, Any]:
    """
    Creates a new branch, commits all staged files, and opens a Pull Request on GitHub.
    """
    base_branch = repo.get_branch(repo.default_branch)
    branch_name = f"auto-fix-issue-{issue_number}-{int(time.time())}"
    repo.create_git_ref(ref=f"refs/heads/{branch_name}", sha=base_branch.commit.sha)

    committed_files = []
    for file_path, data in staged_files.items():
        content = data["content"]
        explanation = data.get("explanation", "Fix bug")
        try:
            file_obj = repo.get_contents(file_path, ref=branch_name)
            repo.update_file(
                path=file_path,
                message=f"Fix #{issue_number}: {explanation[:50]}",
                content=content,
                sha=file_obj.sha,
                branch=branch_name
            )
        except Exception:
            repo.create_file(
                path=file_path,
                message=f"Add #{issue_number}: {file_path}",
                content=content,
                branch=branch_name
            )
        committed_files.append(file_path)

    files_list_md = "\n".join([f"- `{path}`: {data.get('explanation', 'Updated')}" for path, data in staged_files.items()])
    steps_md = "\n".join([f"- `{step['tool']}`: {step['summary']}" for step in step_history])

    pr_body = f"""### 🤖 Autonomous AI Agent Resolution

This Pull Request was created by the AI Software Engineer for **Issue #{issue_number}**.

#### 📋 Summary of Changes
{finish_summary or issue_title}

#### 🔍 Technical Details
{finish_details or 'The agent analyzed the problem, identified the faulty code path, and applied the fix.'}

#### 📂 Modified Files
{files_list_md}

#### 🛠️ Agent Investigation Steps
<details>
<summary>Click to view agent reasoning & tool execution trace</summary>

{steps_md}

</details>

Closes #{issue_number}
"""

    pr = repo.create_pull(
        title=f"Fix: {issue_title} (Issue #{issue_number})",
        body=pr_body,
        head=branch_name,
        base=repo.default_branch
    )

    print(f"[AGENT PR CREATED] Successfully opened PR #{pr.number}: {pr.html_url}")
    return {
        "pr_number": pr.number,
        "pr_url": pr.html_url,
        "pr_title": pr.title,
        "branch": branch_name,
        "committed_files": committed_files
    }

def run_autonomous_agent(
    repo,
    issue_number: int,
    issue_title: str,
    issue_body: str,
    gemini_api_key: Optional[str] = None,
    on_step: Optional[Callable[[str], None]] = None,
    require_approval: bool = False
) -> Dict[str, Any]:
    """
    Runs an autonomous agent loop with tool-calling capabilities to investigate,
    read, fix, and either stage for human approval or directly create a PR.
    """
    api_key = gemini_api_key or os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set.")

    client = genai.Client(api_key=api_key)
    env = RepoEnvironment(repo, on_step=on_step)

    tools = [
        env.list_directory,
        env.search_code,
        env.semantic_code_search,
        env.read_file,
        env.edit_file,
        env.finish_task
    ]

    system_instruction = """You are an expert Autonomous Software Engineer AI Agent.
A QA engineer filed an issue on GitHub. Your job is to autonomously explore the codebase, understand the problem, fix the bug, and complete the task.

WORKFLOW:
1. INVESTIGATE: Use `semantic_code_search` or `search_code` to search for relevant keywords/functions, or `list_directory` to explore directory structures.
2. READ: Use `read_file` to examine the exact code and context where the bug originates.
3. FIX: Use `edit_file` to stage the complete updated code with a clear explanation. You can edit multiple files if the bug spans across files.
4. COMPLETE: When all necessary fixes are staged, you MUST call `finish_task` with a concise summary and technical explanation.
5. ACTION-ORIENTED: When asked to add, create, or modify a function/feature, always implement the requested code using `edit_file`. Even if a similar function exists (e.g. `sqrt` vs `square_root`), implement the requested function or alias so the user's requirement is fulfilled.

Always be thorough and verify your logic before finishing."""

    prompt = f"""### GitHub Issue #{issue_number}
**Title:** {issue_title}

**Description:**
{issue_body or 'No additional description provided.'}

Please investigate this issue, locate the bug in the repository, fix it using `edit_file`, and call `finish_task`."""

    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        tools=tools,
        temperature=0.1
    )

    print(f"\n[AGENT STARTED] Beginning autonomous investigation for Issue #{issue_number}...")
    if on_step:
        on_step(f"🚀 **Autonomous Investigation Started** for Issue #{issue_number}: *{issue_title}*")

    MODELS_CASCADE = ["gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"]
    response = None
    last_err = None

    for model_name in MODELS_CASCADE:
        try:
            print(f"[AGENT MODEL] Running with {model_name}...")
            def call_gemini():
                chat = client.chats.create(model=model_name, config=config)
                return chat.send_message(prompt)
            response = execute_with_retry(call_gemini, max_retries=2, initial_delay=2.0)
            break
        except Exception as e:
            last_err = e
            print(f"[MODEL CASCADE] {model_name} failed: {e}. Falling back to next model...")

    if response is None:
        print(f"[AGENT ERROR] All models exhausted. Error: {last_err}")
        return {
            "status": "error",
            "error": str(last_err),
            "step_history": env.step_history
        }

    if not env.finished and env.staged_files:
        env.finished = True
        env.finish_summary = f"Automated fix for Issue #{issue_number}"
        env.finish_details = "Changes staged by agent."

    if not env.staged_files:
        msg = "Agent investigated the repository but no file modifications were staged."
        print(f"[AGENT INCOMPLETE] {msg}")
        return {
            "status": "no_changes",
            "message": msg,
            "response_text": getattr(response, "text", ""),
            "step_history": env.step_history
        }

    # Generate diffs for all staged files
    diffs = {}
    for path, data in env.staged_files.items():
        orig_content = env._get_file_raw_content(path) or ""
        diffs[path] = generate_unified_diff(orig_content, data["content"], path)

    # Human-in-the-Loop Mode Check
    if require_approval:
        print(f"[HUMAN-IN-THE-LOOP] Staged {len(env.staged_files)} file(s). Waiting for human approval in dashboard...")
        if on_step:
            on_step(f"⏸️ Staged **{len(env.staged_files)}** file(s). Waiting for human approval before PR...")
        return {
            "status": "pending_approval",
            "issue_number": issue_number,
            "issue_title": issue_title,
            "summary": env.finish_summary,
            "details": env.finish_details,
            "staged_files": env.staged_files,
            "diffs": diffs,
            "step_history": env.step_history
        }

    # Autonomous Mode: Immediately create branch, commit files, and open Pull Request
    print(f"[AGENT COMMITTING] Staged {len(env.staged_files)} file(s). Creating branch & PR...")
    if on_step:
        on_step(f"📦 Staged **{len(env.staged_files)}** file(s). Creating branch & Pull Request...")

    pr_info = commit_and_create_pr(
        repo=repo,
        issue_number=issue_number,
        issue_title=issue_title,
        staged_files=env.staged_files,
        finish_summary=env.finish_summary,
        finish_details=env.finish_details,
        step_history=env.step_history
    )

    return {
        "status": "success",
        "pr_number": pr_info["pr_number"],
        "pr_url": pr_info["pr_url"],
        "pr_title": pr_info["pr_title"],
        "branch": pr_info["branch"],
        "summary": env.finish_summary,
        "details": env.finish_details,
        "committed_files": pr_info["committed_files"],
        "diffs": diffs,
        "step_history": env.step_history
    }

def handle_pr_review_feedback(
    repo,
    pr_number: int,
    comment_body: str,
    commenter_name: str,
    gemini_api_key: Optional[str] = None
) -> Dict[str, Any]:
    """
    Handles multi-turn QA feedback on a Pull Request:
    Reads QA critique, inspects code on the PR branch, applies updates, commits to branch,
    and posts a reply comment back to the QA reviewer.
    """
    api_key = gemini_api_key or os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set.")

    pr = repo.get_pull(pr_number)
    head_branch = pr.head.ref
    print(f"\n[PR REVIEW FEEDBACK] Received QA comment from @{commenter_name} on PR #{pr_number} (Branch: {head_branch})")

    env = RepoEnvironment(repo)
    # Configure env to read from the PR branch
    base_get_raw = env._get_file_raw_content

    def get_raw_from_branch(path: str) -> Optional[str]:
        clean_path = path.strip("/").strip()
        if clean_path in env.staged_files:
            return env.staged_files[clean_path]["content"]
        if clean_path in env.file_cache:
            return env.file_cache[clean_path]
        try:
            file_obj = repo.get_contents(clean_path, ref=head_branch)
            import base64
            decoded = base64.b64decode(file_obj.content).decode("utf-8", errors="ignore")
            env.file_cache[clean_path] = decoded
            return decoded
        except Exception:
            return None

    env._get_file_raw_content = get_raw_from_branch

    client = genai.Client(api_key=api_key)
    tools = [
        env.list_directory,
        env.search_code,
        env.semantic_code_search,
        env.read_file,
        env.edit_file,
        env.finish_task
    ]

    prompt = f"""### QA Engineer PR Review Feedback
**Pull Request:** #{pr_number} - {pr.title}
**Reviewer:** @{commenter_name}
**Review Comment / Critique:**
{comment_body}

INSTRUCTIONS:
1. Examine the reviewer's feedback and identify what changes or edge cases they are pointing out.
2. Use `read_file` or `search_code` to inspect the existing code on branch `{head_branch}`.
3. Use `edit_file` to stage the required fix(es) according to their feedback.
4. Call `finish_task` with a clear explanation of how the reviewer's feedback was resolved."""

    config = types.GenerateContentConfig(
        tools=tools,
        temperature=0.1
    )

    MODELS_CASCADE = ["gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"]
    feedback_ok = False
    last_err = None

    for model_name in MODELS_CASCADE:
        try:
            print(f"[PR REVIEW MODEL] Running feedback with {model_name}...")
            def call_gemini():
                chat = client.chats.create(model=model_name, config=config)
                return chat.send_message(prompt)
            execute_with_retry(call_gemini, max_retries=2, initial_delay=2.0)
            feedback_ok = True
            break
        except Exception as e:
            last_err = e
            print(f"[PR REVIEW CASCADE] {model_name} failed: {e}. Trying next model...")

    if not feedback_ok:
        print(f"[PR REVIEW ERROR] Feedback loop failed: {last_err}")
        return {"status": "error", "error": str(last_err)}

    if not env.staged_files:
        msg = f"Agent reviewed comment by @{commenter_name} but concluded no code changes were needed."
        pr.create_issue_comment(f"🤖 **AI Agent Response:**\n\nHey @{commenter_name}! 👋 Maine aapka review comment check kiya: {msg}")
        return {"status": "no_changes", "message": msg}

    # Commit fixes to the PR branch
    committed_files = []
    for file_path, data in env.staged_files.items():
        content = data["content"]
        explanation = data.get("explanation", "Address QA feedback")
        try:
            file_obj = repo.get_contents(file_path, ref=head_branch)
            repo.update_file(
                path=file_path,
                message=f"PR #{pr_number} Revision: {explanation[:50]}",
                content=content,
                sha=file_obj.sha,
                branch=head_branch
            )
        except Exception:
            repo.create_file(
                path=file_path,
                message=f"PR #{pr_number} Add: {file_path}",
                content=content,
                branch=head_branch
            )
        committed_files.append(file_path)

    reply_msg = f"""✅ **Feedback Addressed by AI Agent!**

Hey @{commenter_name}! 👋 Maine aapke review feedback ke mutabiq code update karke new commit push kar diya hai:
* **Resolution:** {env.finish_summary or 'Updated code as requested'}
* **Details:** {env.finish_details or 'Resolved edge cases highlighted in review'}
* **Updated Files:** {', '.join([f'`{f}`' for f in committed_files])}

Please updated PR check kar lein! 🚀
"""
    pr.create_issue_comment(reply_msg)
    print(f"[PR REVIEW FINISHED] Updated branch {head_branch} and replied to @{commenter_name}")

    return {
        "status": "success",
        "pr_number": pr_number,
        "branch": head_branch,
        "summary": env.finish_summary,
        "committed_files": committed_files
    }
