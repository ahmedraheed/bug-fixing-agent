import os
import sys
from github import Github, Auth
from dotenv import load_dotenv
from agent_brain import run_autonomous_agent

load_dotenv()

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
TARGET_REPO = os.getenv("TARGET_REPO")
ISSUE_NUMBER = int(os.getenv("ISSUE_NUMBER", "0"))
ISSUE_TITLE = os.getenv("ISSUE_TITLE", "")
ISSUE_BODY = os.getenv("ISSUE_BODY", "")

if not GITHUB_TOKEN or not GEMINI_API_KEY or not TARGET_REPO or ISSUE_NUMBER == 0:
    print("Error: Missing required environment variables.")
    print(f"GITHUB_TOKEN: {'set' if GITHUB_TOKEN else 'missing'}")
    print(f"GEMINI_API_KEY: {'set' if GEMINI_API_KEY else 'missing'}")
    print(f"TARGET_REPO: {TARGET_REPO}")
    print(f"ISSUE_NUMBER: {ISSUE_NUMBER}")
    sys.exit(1)

print(f"Triggered by GitHub Action for Issue #{ISSUE_NUMBER} in {TARGET_REPO}: {ISSUE_TITLE}")

gh = Github(auth=Auth.Token(GITHUB_TOKEN))
repo = gh.get_repo(TARGET_REPO)
issue = repo.get_issue(number=ISSUE_NUMBER)

# 1. Notify QA on issue
issue.create_comment(
    "🤖 **Autonomous AI Software Engineer Activated via GitHub Actions!**\n\n"
    "Main repository ko autonomously inspect kar raha hoon aur multi-step tool calling ke zariye bug fix kar raha hoon..."
)

# 2. Run Autonomous Agentic Engine
result = run_autonomous_agent(
    repo=repo,
    issue_number=ISSUE_NUMBER,
    issue_title=ISSUE_TITLE,
    issue_body=ISSUE_BODY,
    gemini_api_key=GEMINI_API_KEY
)

# 3. Post Resolution
if result.get("status") == "success":
    pr_url = result.get("pr_url")
    pr_title = result.get("pr_title")
    summary = result.get("summary")
    details = result.get("details")
    committed_files = result.get("committed_files", [])
    files_bullets = "\n".join([f"- `{f}`" for f in committed_files])

    comment_msg = f"""✅ **Issue Resolved by Autonomous AI Agent (GitHub Actions)!**

Hey QA team! 👋 Maine code autonomously fix kar diya hai:
* **Summary:** {summary}
* **Pull Request:** [{pr_title}]({pr_url})
* **Modified Files:**
{files_bullets}

**Technical Explanation:**
{details}

Please PR check kar lein! 🚀
"""
    issue.create_comment(comment_msg)
    print("Agent completed successfully and created PR.")
else:
    error_msg = result.get("error") or result.get("message", "Could not complete fix")
    issue.create_comment(f"⚠️ **AI Agent Notice:**\n\n{error_msg}")
    print(f"Agent finished with status: {result.get('status')} - {error_msg}")