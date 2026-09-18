import os
import time
from typing import Optional, Callable, Dict, Any
from google import genai
from google.genai import types
from google.genai.errors import ClientError
from agent_tools import RepoEnvironment

def execute_with_retry(fn, max_retries: int = 4, initial_delay: float = 4.0):
    """
    Executes a Gemini call with exponential backoff on 429 rate limit or transient network errors.
    """
    delay = initial_delay
    for attempt in range(1, max_retries + 1):
        try:
            return fn()
        except ClientError as e:
            if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                if attempt == max_retries:
                    raise
                print(f"[RATE LIMIT] Gemini 429 encountered. Retrying in {delay:.1f}s (Attempt {attempt}/{max_retries})...")
                time.sleep(delay)
                delay *= 2
            else:
                raise
        except Exception as e:
            if attempt == max_retries:
                raise
            print(f"[RETRY] Error encountered: {e}. Retrying in {delay:.1f}s...")
            time.sleep(delay)
            delay *= 1.5

def run_autonomous_agent(
    repo,
    issue_number: int,
    issue_title: str,
    issue_body: str,
    gemini_api_key: Optional[str] = None,
    on_step: Optional[Callable[[str], None]] = None
) -> Dict[str, Any]:
    """
    Runs an autonomous agent loop with tool-calling capabilities to investigate,
    read, fix, commit, and create a PR for a GitHub issue.
    """
    api_key = gemini_api_key or os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set.")

    client = genai.Client(api_key=api_key)
    env = RepoEnvironment(repo, on_step=on_step)

    tools = [
        env.list_directory,
        env.search_code,
        env.read_file,
        env.edit_file,
        env.finish_task
    ]

    system_instruction = """You are an expert Autonomous Software Engineer AI Agent.
A QA engineer filed an issue on GitHub. Your job is to autonomously explore the codebase, understand the problem, fix the bug, and complete the task.

WORKFLOW:
1. INVESTIGATE: Use `search_code` to search for relevant keywords, function names, or error messages from the issue, or `list_directory` to explore directory structures.
2. READ: Use `read_file` to examine the exact code and context where the bug originates.
3. FIX: Use `edit_file` to stage the complete updated code with a clear explanation. You can edit multiple files if the bug spans across files.
4. COMPLETE: When all necessary fixes are staged, you MUST call `finish_task` with a concise summary and technical explanation.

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

    def call_gemini():
        chat = client.chats.create(model="gemini-2.5-flash", config=config)
        return chat.send_message(prompt)

    try:
        response = execute_with_retry(call_gemini)
    except Exception as e:
        print(f"[AGENT ERROR] Agent loop failed: {e}")
        return {
            "status": "error",
            "error": str(e),
            "step_history": env.step_history
        }

    # If the model didn't call finish_task explicitly but staged files, mark as finished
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

    # Staged changes exist -> Create branch, commit files, and open Pull Request
    print(f"[AGENT COMMITTING] Staged {len(env.staged_files)} file(s). Creating branch & PR...")
    if on_step:
        on_step(f"📦 Staged **{len(env.staged_files)}** file(s). Creating branch & Pull Request...")

    base_branch = repo.get_branch(repo.default_branch)
    branch_name = f"auto-fix-issue-{issue_number}-{int(time.time())}"
    repo.create_git_ref(ref=f"refs/heads/{branch_name}", sha=base_branch.commit.sha)

    committed_files = []
    for file_path, data in env.staged_files.items():
        content = data["content"]
        explanation = data.get("explanation", "Fix bug")
        try:
            # Check if file exists
            file_obj = repo.get_contents(file_path, ref=branch_name)
            repo.update_file(
                path=file_path,
                message=f"Fix #{issue_number}: {explanation[:50]}",
                content=content,
                sha=file_obj.sha,
                branch=branch_name
            )
        except Exception:
            # If new file, create it
            repo.create_file(
                path=file_path,
                message=f"Add #{issue_number}: {file_path}",
                content=content,
                branch=branch_name
            )
        committed_files.append(file_path)

    # Build PR description
    files_list_md = "\n".join([f"- `{path}`: {data.get('explanation', 'Updated')}" for path, data in env.staged_files.items()])
    steps_md = "\n".join([f"- `{step['tool']}`: {step['summary']}" for step in env.step_history])

    pr_body = f"""### 🤖 Autonomous AI Agent Resolution

This Pull Request was autonomously created by the AI Software Engineer for **Issue #{issue_number}**.

#### 📋 Summary of Changes
{env.finish_summary or issue_title}

#### 🔍 Technical Details
{env.finish_details or 'The agent analyzed the problem, identified the faulty code path, and applied the fix.'}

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

    print(f"[AGENT FINISHED] Successfully created PR #{pr.number} -> {pr.html_url}")
    return {
        "status": "success",
        "pr_number": pr.number,
        "pr_url": pr.html_url,
        "pr_title": pr.title,
        "branch": branch_name,
        "summary": env.finish_summary,
        "details": env.finish_details,
        "committed_files": committed_files,
        "step_history": env.step_history
    }
