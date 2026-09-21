import os
import time
import uuid
from typing import Dict, Any, List
from dotenv import load_dotenv
from github import Github, Auth
from fastapi import FastAPI, Request, BackgroundTasks, HTTPException
from fastapi.responses import HTMLResponse
import uvicorn

import json
from google import genai
from agent_brain import run_autonomous_agent, commit_and_create_pr, handle_pr_review_feedback
from security import verify_github_signature

load_dotenv()

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GITHUB_WEBHOOK_SECRET = os.getenv("GITHUB_WEBHOOK_SECRET", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

app = FastAPI(
    title="Autonomous Bug-Fixing AI Agent",
    description="Agentic Tool-Calling AI Software Engineer with RAG, Human-in-the-Loop, and Security Guardrails",
    version="2.1.0"
)

# In-Memory Mission Control State
REQUIRE_APPROVAL: bool = False
TASKS: Dict[str, Dict[str, Any]] = {}

@app.on_event("startup")
async def startup_event():
    discord_token = os.getenv("DISCORD_BOT_TOKEN")
    if discord_token:
        print("[STARTUP] Launching Discord Bot background worker...")
        import asyncio
        from discord_bot import start_discord_bot
        asyncio.create_task(start_discord_bot(discord_token))
    else:
        print("[STARTUP] DISCORD_BOT_TOKEN not set, skipping Discord bot.")

def get_github_client():
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        raise ValueError("GITHUB_TOKEN is missing from environment.")
    return Github(auth=Auth.Token(token))

def process_issue_task(task_id: str, repo_name: str, issue_number: int, issue_title: str, issue_body: str):
    print(f"\n=======================================================")
    print(f"[WEBHOOK EVENT] Issue #{issue_number} in '{repo_name}': {issue_title}")
    print(f"=======================================================\n")
    
    TASKS[task_id]["status"] = "investigating"

    try:
        gh = get_github_client()
        repo = gh.get_repo(repo_name)
        issue = repo.get_issue(number=issue_number)
    except Exception as e:
        print(f"[ERROR] Failed to fetch repo or issue from GitHub: {e}")
        TASKS[task_id]["status"] = "error"
        TASKS[task_id]["error"] = str(e)
        return

    # 1. Post initial activation notice on the issue
    try:
        issue.create_comment(
            "🤖 **Autonomous AI Software Engineer Activated!**\n\n"
            "Main is repository ka codebase explore kar raha hoon:\n"
            "- 🧠 Semantic RAG & Vector Code Search\n"
            "- 🔍 Code search & directory inspection\n"
            "- 📖 Reading relevant source files\n"
            "- 🛡️ Secret sanitization & security checks\n"
            "- 🛠️ Applying targeted multi-file fixes\n\n"
            "*Working autonomously in the background...*"
        )
    except Exception as e:
        print(f"[WARNING] Could not post initial comment: {e}")

    # 2. Run the Autonomous Agentic Loop
    result = run_autonomous_agent(
        repo=repo,
        issue_number=issue_number,
        issue_title=issue_title,
        issue_body=issue_body or "",
        require_approval=REQUIRE_APPROVAL
    )

    TASKS[task_id].update(result)

    # 3. Handle Results
    if result.get("status") == "success":
        pr_url = result.get("pr_url")
        pr_title = result.get("pr_title")
        summary = result.get("summary")
        details = result.get("details")
        committed_files = result.get("committed_files", [])

        files_bullets = "\n".join([f"- `{f}`" for f in committed_files])
        steps_count = len(result.get("step_history", []))

        comment_msg = f"""✅ **Issue Resolved by Autonomous AI Agent!**

Hey QA team! 👋 Maine codebase analyze karke bug solve kar diya hai:

* **Summary:** {summary}
* **Pull Request:** [{pr_title}]({pr_url})
* **Modified Files:**
{files_bullets}
* **Autonomous Steps Executed:** `{steps_count}`

**Technical Explanation:**
{details}

Please Pull Request check aur merge kar lein! 🚀
"""
        try:
            issue.create_comment(comment_msg)
        except Exception as e:
            print(f"[WARNING] Failed to post final comment: {e}")

    elif result.get("status") == "pending_approval":
        try:
            issue.create_comment(
                f"⏸️ **AI Agent Fix Staged for Human Review!**\n\n"
                f"Maine bug analyze karke fix stage kar diya hai:\n"
                f"* **Summary:** {result.get('summary')}\n"
                f"* **Files Modified:** {len(result.get('staged_files', {}))}\n\n"
                f"Human Reviewer is waqt dashboard par code diff review kar rahe hain. Approval ke foran baad PR create ho jayegi!"
            )
        except Exception as e:
            print(f"[WARNING] Failed to post pending approval comment: {e}")

    elif result.get("status") == "no_changes":
        comment_msg = f"ℹ️ **AI Agent Notice:** Codebase analyze kiya lekin koi code change stage nahi hui: {result.get('message')}"
        try:
            issue.create_comment(comment_msg)
        except Exception as e:
            print(f"[WARNING] Failed to post comment: {e}")
    else:
        error_msg = result.get("error", "Unknown error")
        try:
            issue.create_comment(f"⚠️ **AI Agent Encountered an Issue:**\n`{error_msg}`")
        except Exception as e:
            print(f"[WARNING] Failed to post error comment: {e}")

def process_pr_comment_task(repo_name: str, pr_number: int, comment_body: str, commenter_name: str):
    print(f"\n[PR REVIEW FEEDBACK] Handling comment on PR #{pr_number} from @{commenter_name} in {repo_name}")
    try:
        gh = get_github_client()
        repo = gh.get_repo(repo_name)
        handle_pr_review_feedback(
            repo=repo,
            pr_number=pr_number,
            comment_body=comment_body,
            commenter_name=commenter_name
        )
    except Exception as e:
        print(f"[ERROR] Failed to handle PR review feedback: {e}")

# ==================== WEB & API ROUTES ====================

@app.get("/", response_class=HTMLResponse)
@app.get("/dashboard", response_class=HTMLResponse)
def dashboard_view():
    """Serves the Mission Control & Human-in-the-Loop Web Dashboard."""
    template_path = os.path.join(os.path.dirname(__file__), "templates", "dashboard.html")
    if os.path.exists(template_path):
        with open(template_path, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>Dashboard template not found.</h1>"

@app.get("/api/tasks")
def get_tasks_api():
    tasks_list = list(TASKS.values())
    tasks_list.sort(key=lambda x: x.get("created_at", 0), reverse=True)

    stats = {
        "total": len(tasks_list),
        "pending": sum(1 for t in tasks_list if t.get("status") == "pending_approval"),
        "resolved": sum(1 for t in tasks_list if t.get("status") == "success")
    }

    return {
        "require_approval": REQUIRE_APPROVAL,
        "stats": stats,
        "tasks": tasks_list
    }

@app.post("/api/settings/mode")
async def toggle_mode_api(request: Request):
    global REQUIRE_APPROVAL
    data = await request.json()
    REQUIRE_APPROVAL = bool(data.get("require_approval", False))
    print(f"[SETTING CHANGED] Require Approval mode set to: {REQUIRE_APPROVAL}")
    return {"require_approval": REQUIRE_APPROVAL}

@app.post("/api/tasks/{task_id}/approve")
def approve_task_api(task_id: str):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.get("status") != "pending_approval":
        raise HTTPException(status_code=400, detail="Task is not pending approval")

    try:
        gh = get_github_client()
        repo = gh.get_repo(task["repo_name"])

        pr_info = commit_and_create_pr(
            repo=repo,
            issue_number=task["issue_number"],
            issue_title=task["issue_title"],
            staged_files=task["staged_files"],
            finish_summary=task.get("summary", ""),
            finish_details=task.get("details", ""),
            step_history=task.get("step_history", [])
        )

        task["status"] = "success"
        task.update(pr_info)

        # Notify on GitHub issue
        issue = repo.get_issue(number=task["issue_number"])
        issue.create_comment(
            f"✅ **Human Review Approved! Pull Request Created!**\n\n"
            f"* **Pull Request:** [{pr_info['pr_title']}]({pr_info['pr_url']})\n"
            f"* **Summary:** {task.get('summary')}\n\n"
            f"PR is ready for merge! 🚀"
        )
        return {"status": "success", "pr_url": pr_info["pr_url"]}
    except Exception as e:
        task["status"] = "error"
        task["error"] = str(e)
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/tasks/{task_id}/reject")
def reject_task_api(task_id: str):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    task["status"] = "rejected"
    return {"status": "rejected"}

def parse_voice_command(speech_text: str) -> Dict[str, str]:
    """
    Parses spoken voice instructions (in Urdu, English, or Roman Urdu)
    into a structured task title and detailed issue description.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    client = genai.Client(api_key=api_key)
    prompt = f"""You are an expert AI Software Architect.
A developer gave the following voice command or spoken instruction for a coding task. The voice command may be in Urdu, English, or Roman Urdu.

User Voice Directive: "{speech_text}"

Convert this voice command into a professional, clear GitHub Issue.
Respond ONLY with a valid JSON object with these two keys:
{{
  "title": "Concise imperative title in English (e.g. Add square root calculation to calculator)",
  "body": "Detailed task description and requirements in clear English markdown"
}}
"""
    for model_name in ["gemini-3.6-flash", "gemini-3.5-flash-lite"]:
        try:
            res = client.models.generate_content(model=model_name, contents=prompt)
            raw = res.text.strip()
            if raw.startswith("```json"): raw = raw[7:]
            if raw.startswith("```"): raw = raw[3:]
            if raw.endswith("```"): raw = raw[:-3]
            data = json.loads(raw.strip())
            if "title" in data and "body" in data:
                return data
        except Exception:
            continue

    return {
        "title": f"Voice Task: {speech_text[:50]}",
        "body": f"### Voice Directive\n\n{speech_text}"
    }

@app.get("/api/repos")
def get_user_repos():
    default_repo = os.getenv("GITHUB_REPO", "ahmedraheed/ai-qa-agent-test")
    try:
        gh = get_github_client()
        user = gh.get_user()
        repos = [r.full_name for r in user.get_repos(sort="updated")[:15]]
        if default_repo not in repos:
            repos.insert(0, default_repo)
        return {"repos": repos, "default": default_repo}
    except Exception as e:
        return {"repos": [default_repo], "default": default_repo}

@app.post("/api/voice/command")
async def voice_command_api(request: Request, background_tasks: BackgroundTasks):
    data = await request.json()
    speech_text = (data.get("speech_text") or "").strip()
    repo_name = (data.get("repo_name") or os.getenv("GITHUB_REPO", "ahmedraheed/ai-qa-agent-test")).strip()

    if not speech_text:
        raise HTTPException(status_code=400, detail="Voice speech text cannot be empty")

    parsed = parse_voice_command(speech_text)
    task_id = str(uuid.uuid4())[:8]

    # Create real GitHub Issue on the target repository
    issue_number = int(time.time()) % 10000
    try:
        gh = get_github_client()
        repo = gh.get_repo(repo_name)
        issue_body = f"{parsed['body']}\n\n---\n*🎙️ Created via Voice Command Directive: \"{speech_text}\"*"
        issue = repo.create_issue(
            title=f"[Voice Directive] {parsed['title']}",
            body=issue_body
        )
        issue_number = issue.number
    except Exception as e:
        print(f"[ERROR] Failed to create GitHub issue for voice command: {e}")

    TASKS[task_id] = {
        "task_id": task_id,
        "created_at": time.time(),
        "repo_name": repo_name,
        "issue_number": issue_number,
        "issue_title": parsed["title"],
        "status": "queued",
        "summary": f"Voice Directive: {speech_text[:60]}",
        "diffs": {},
        "source": "voice",
        "voice_prompt": speech_text
    }

    background_tasks.add_task(
        process_issue_task,
        task_id,
        repo_name,
        issue_number,
        parsed["title"],
        parsed["body"]
    )

    return {
        "status": "queued",
        "task_id": task_id,
        "issue_number": issue_number,
        "title": parsed["title"],
        "repo_name": repo_name
    }

@app.post("/webhook")
async def handle_github_webhook(request: Request, background_tasks: BackgroundTasks):
    raw_body = await request.body()
    sig_header = request.headers.get("X-Hub-Signature-256")

    # 1. Security Check: Webhook Signature Verification
    if not verify_github_signature(raw_body, sig_header, GITHUB_WEBHOOK_SECRET):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    event = request.headers.get("X-GitHub-Event", "")
    payload = await request.json()

    # Event 1: New Issue Opened
    if event == "issues" and payload.get("action") == "opened":
        issue_data = payload.get("issue", {})
        repo_data = payload.get("repository", {})

        repo_name = repo_data.get("full_name")
        issue_number = issue_data.get("number")
        issue_title = issue_data.get("title")
        issue_body = issue_data.get("body")

        # Deduplication: prevent duplicate run if Voice Command already queued this issue
        for t in TASKS.values():
            if t.get("issue_number") == issue_number and t.get("repo_name") == repo_name and t.get("status") in ("queued", "investigating", "pending_approval", "success"):
                print(f"[DEDUP] Issue #{issue_number} already active in Task {t.get('task_id')}. Ignoring duplicate webhook.")
                return {"status": "already_active", "issue": issue_number, "task_id": t.get("task_id")}

        task_id = str(uuid.uuid4())[:8]
        TASKS[task_id] = {
            "task_id": task_id,
            "created_at": time.time(),
            "repo_name": repo_name,
            "issue_number": issue_number,
            "issue_title": issue_title,
            "status": "queued",
            "summary": "Queued for investigation",
            "diffs": {}
        }

        background_tasks.add_task(
            process_issue_task,
            task_id,
            repo_name,
            issue_number,
            issue_title,
            issue_body
        )
        return {"status": "queued", "task_id": task_id, "issue": issue_number}

    # Event 2: Multi-turn PR Review Feedback (Comments on PRs)
    if event in ("issue_comment", "pull_request_review_comment") and payload.get("action") == "created":
        comment = payload.get("comment", {})
        sender = payload.get("sender", {})
        user_type = sender.get("type", "")
        username = sender.get("login", "")

        # Skip comments from bots to prevent feedback loops
        if user_type == "Bot" or "[bot]" in username.lower():
            return {"status": "ignored", "reason": "bot_comment"}

        repo_data = payload.get("repository", {})
        repo_name = repo_data.get("full_name")

        # Determine PR number
        pr_number = None
        if event == "pull_request_review_comment":
            pr_number = payload.get("pull_request", {}).get("number")
        elif "pull_request" in payload.get("issue", {}):
            pr_number = payload.get("issue", {}).get("number")

        if pr_number:
            comment_body = comment.get("body", "")
            background_tasks.add_task(
                process_pr_comment_task,
                repo_name,
                pr_number,
                comment_body,
                username
            )
            return {"status": "processing_feedback", "pr": pr_number}

    return {"status": "ignored", "event": event, "action": payload.get("action")}

if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("agent:app", host="0.0.0.0", port=port, reload=False)
