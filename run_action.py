import os
import time
import json
import base64
from github import Github, Auth
from google import genai

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
TARGET_REPO = os.getenv("TARGET_REPO")
ISSUE_NUMBER = int(os.getenv("ISSUE_NUMBER", "0"))
ISSUE_TITLE = os.getenv("ISSUE_TITLE", "")
ISSUE_BODY = os.getenv("ISSUE_BODY", "")

if not GITHUB_TOKEN or not GEMINI_API_KEY or not TARGET_REPO or ISSUE_NUMBER == 0:
    print("Missing required environment variables.")
    exit(1)

gh = Github(auth=Auth.Token(GITHUB_TOKEN))
repo = gh.get_repo(TARGET_REPO)
issue = repo.get_issue(number=ISSUE_NUMBER)
client = genai.Client(api_key=GEMINI_API_KEY)

print(f"Triggered by GitHub Action for Issue #{ISSUE_NUMBER}: {ISSUE_TITLE}")

# 1. Notify QA on issue
issue.create_comment("🤖 **AI QA Agent Activated via GitHub Actions!**\n\nMain is issue ko automatically analyze kar raha hoon...")

# 2. Get files context
files_context = {}
contents = repo.get_contents("")
while contents:
    file_content = contents.pop(0)
    if file_content.type == "dir":
        contents.extend(repo.get_contents(file_content.path))
    elif file_content.path.endswith((".py", ".js", ".ts", ".html", ".css", ".json", ".md")):
        if file_content.size < 50000 and not file_content.path.startswith(".github"):
            decoded = base64.b64decode(file_content.content).decode("utf-8", errors="ignore")
            files_context[file_content.path] = decoded

files_formatted = "\n\n".join([f"--- File: {path} ---\n{content}" for path, content in files_context.items()])

prompt = f"""You are an expert autonomous software engineer AI Agent.
A QA engineer raised an issue on GitHub. Your job is to fix the bug in the code.

GitHub Issue Title: {ISSUE_TITLE}
GitHub Issue Description: {ISSUE_BODY}

Repository Code Files:
{files_formatted}

INSTRUCTIONS:
1. Identify which file contains the bug and why.
2. Provide the fix for that file.
3. You must output your response in EXACT JSON format with these keys:
{{
  "file_path": "exact/path/to/file.py",
  "explanation": "Brief explanation of what the bug was and how you fixed it",
  "fixed_content": "Full updated content of the file"
}}

Output ONLY the raw JSON object. Do not include markdown code block backticks (like ```json), just raw JSON.
"""

response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=prompt
)

text = response.text.strip()
if text.startswith("```json"):
    text = text[7:]
if text.startswith("```"):
    text = text[3:]
if text.endswith("```"):
    text = text[:-3]
fix_data = json.loads(text.strip())

target_file = fix_data["file_path"]
explanation = fix_data["explanation"]
fixed_content = fix_data["fixed_content"]

# 3. Create branch and commit fix
base_branch = repo.get_branch(repo.default_branch)
new_branch = f"auto-fix-{ISSUE_NUMBER}-{int(time.time())}"
repo.create_git_ref(ref=f"refs/heads/{new_branch}", sha=base_branch.commit.sha)

file_obj = repo.get_contents(target_file, ref=new_branch)
repo.update_file(
    path=target_file,
    message=f"Fix #{ISSUE_NUMBER}: {ISSUE_TITLE}",
    content=fixed_content,
    sha=file_obj.sha,
    branch=new_branch
)

# 4. Create Pull Request
pr = repo.create_pull(
    title=f"Fix: {ISSUE_TITLE} (Issue #{ISSUE_NUMBER})",
    body=f"### 🤖 Autonomous AI Agent Fix\n\nResolved Issue #{ISSUE_NUMBER}.\n\n**Explanation:**\n{explanation}\n\nCloses #{ISSUE_NUMBER}",
    head=new_branch,
    base=repo.default_branch
)

# 5. Comment on Issue
issue.create_comment(f"✅ **Issue Resolved Automatically!**\n\nHey QA team! 👋 Maine bug fix kar diya hai.\n* **Explanation:** {explanation}\n* **Pull Request:** [{pr.title}]({pr.html_url})\n\nPlease check kar lein! 🚀")
print("All done successfully!")