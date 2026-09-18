import os
import time
from dotenv import load_dotenv
from github import Github, Auth
from fastapi import FastAPI, Request, BackgroundTasks
import uvicorn
from agent_brain import run_autonomous_agent

load_dotenv()

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

app = FastAPI(
    title="Autonomous Bug-Fixing AI Agent",
    description="Agentic Tool-Calling AI Software Engineer for automated GitHub issue resolution",
    version="2.0.0"
)

def get_github_client():
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        raise ValueError("GITHUB_TOKEN is missing from environment.")
    return Github(auth=Auth.Token(token))

def process_issue_task(repo_name: str, issue_number: int, issue_title: str, issue_body: str):
    print(f"\n=======================================================")
    print(f"[WEBHOOK EVENT] Issue #{issue_number} in '{repo_name}': {issue_title}")
    print(f"=======================================================\n")
    
    try:
        gh = get_github_client()
        repo = gh.get_repo(repo_name)
        issue = repo.get_issue(number=issue_number)
    except Exception as e:
        print(f"[ERROR] Failed to fetch repo or issue from GitHub: {e}")
        return

    # 1. Post initial activation notice on the issue
    try:
        issue.create_comment(
            "🤖 **Autonomous AI Software Engineer Activated!**\n\n"
            "Main is repository ka codebase interactively explore kar raha hoon:\n"
            "- 🔍 Code search & directory inspection\n"
            "- 📖 Reading relevant source files\n"
            "- 🛠️ Applying targeted fixes\n"
            "- 🚀 Creating branch & Pull Request\n\n"
            "*Working autonomously in the background...*"
        )
    except Exception as e:
        print(f"[WARNING] Could not post initial comment: {e}")

    # 2. Run the Autonomous Agentic Loop with Tool Calling
    result = run_autonomous_agent(
        repo=repo,
        issue_number=issue_number,
        issue_title=issue_title,
        issue_body=issue_body or ""
    )

    # 3. Post resolution or status back to the issue
    if result.get("status") == "success":
        pr_url = result.get("pr_url")
        pr_title = result.get("pr_title")
        summary = result.get("summary")
        details = result.get("details")
        committed_files = result.get("committed_files", [])

        files_bullets = "\n".join([f"- `{f}`" for f in committed_files])
        steps_count = len(result.get("step_history", []))

        comment_msg = f"""✅ **Issue Resolved by Autonomous AI Agent!**

Hey QA team! 👋 Maine codebase analyze karke bug solve kar diya hai.

* **Summary:** {summary}
* **Pull Request:** [{pr_title}]({pr_url})
* **Modified Files:**
{files_bullets}
* **Autonomous Tool Calls:** `{steps_count}` steps executed.

**Technical Details:**
{details}

Please Pull Request ko review aur merge kar lein! 🚀
"""
        try:
            issue.create_comment(comment_msg)
        except Exception as e:
            print(f"[WARNING] Failed to post final resolution comment: {e}")

    elif result.get("status") == "no_changes":
        comment_msg = f"""ℹ️ **AI Agent Investigation Finished**

Agent ne codebase search kiya lekin koi code modification stage nahi hui.
**Reason:** {result.get('message', 'No code files modified.')}

Aap mazeed context ya specific file path issue description mein provide kar sakte hain.
"""
        try:
            issue.create_comment(comment_msg)
        except Exception as e:
            print(f"[WARNING] Failed to post no-changes comment: {e}")

    else:
        error_msg = result.get("error", "Unknown error")
        comment_msg = f"""⚠️ **AI Agent Encountered an Issue**

Agent analysis ke doran error aya:
`{error_msg}`

Please logs check karein.
"""
        try:
            issue.create_comment(comment_msg)
        except Exception as e:
            print(f"[WARNING] Failed to post error comment: {e}")

@app.get("/")
def home():
    return {
        "status": "online",
        "mode": "Agentic Loop with Tool Calling (v2.0)",
        "capabilities": [
            "Interactive code search (search_code)",
            "Dynamic directory navigation (list_directory)",
            "Context-aware file reading (read_file)",
            "Multi-file staging & patching (edit_file)",
            "Automated Branching & Pull Request (finish_task)"
        ]
    }

@app.post("/webhook")
async def handle_github_webhook(request: Request, background_tasks: BackgroundTasks):
    event = request.headers.get("X-GitHub-Event", "")
    payload = await request.json()

    # Trigger when a new issue is opened
    if event == "issues" and payload.get("action") == "opened":
        issue_data = payload.get("issue", {})
        repo_data = payload.get("repository", {})

        repo_name = repo_data.get("full_name")
        issue_number = issue_data.get("number")
        issue_title = issue_data.get("title")
        issue_body = issue_data.get("body")

        # Process in background task so webhook responds immediately with 200 OK
        background_tasks.add_task(
            process_issue_task,
            repo_name,
            issue_number,
            issue_title,
            issue_body
        )
        return {"status": "processing_in_background", "issue": issue_number, "repo": repo_name}

    return {"status": "ignored", "event": event, "action": payload.get("action")}

if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("agent:app", host="0.0.0.0", port=port, reload=False)
