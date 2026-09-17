import os
import time
import json
import base64
import asyncio
from dotenv import load_dotenv
from github import Github, Auth
from google import genai
from fastapi import FastAPI, Request, BackgroundTasks
import uvicorn

load_dotenv()

GITHUB_TOKEN = os.getenv('GITHUB_TOKEN')
GITHUB_REPO = os.getenv('GITHUB_REPO')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

app = FastAPI(title="Autonomous Bug Fixing Agent")

def get_clients():
    gh = Github(auth=Auth.Token(os.getenv('GITHUB_TOKEN')))
    client = genai.Client(api_key=os.getenv('GEMINI_API_KEY'))
    return gh, client

def get_repo_code_context(repo):
    files_context = {}
    try:
        contents = repo.get_contents('')
        while contents:
            file_content = contents.pop(0)
            if file_content.type == 'dir':
                contents.extend(repo.get_contents(file_content.path))
            elif file_content.path.endswith(('.py', '.js', '.ts', '.html', '.css', '.json', '.md')):
                if file_content.size < 50000:
                    decoded = base64.b64decode(file_content.content).decode('utf-8', errors='ignore')
                    files_context[file_content.path] = decoded
    except Exception as e:
        print(f'Warning while fetching repo files: {e}')
    return files_context

def analyze_and_fix_bug(client, issue_title, issue_body, code_files):
    files_formatted = '\n\n'.join([f'--- File: {path} ---\n{content}' for path, content in code_files.items()])
    
    prompt = f'''You are an expert autonomous software engineer AI Agent.
A QA engineer raised an issue on GitHub. Your job is to fix the bug in the code.

GitHub Issue Title: {issue_title}
GitHub Issue Description: {issue_body}

Repository Code Files:
{files_formatted}

INSTRUCTIONS:
1. Identify which file contains the bug and why.
2. Provide the fix for that file.
3. You must output your response in EXACT JSON format with these keys:
{{
  \"file_path\": \"exact/path/to/file.py\",
  \"explanation\": \"Brief explanation of what the bug was and how you fixed it\",
  \"fixed_content\": \"Full updated content of the file\"
}}

Output ONLY the raw JSON object. Do not include markdown code block backticks (like `json), just raw JSON.
'''

    response = client.models.generate_content(
        model='gemini-2.5-flash',
        contents=prompt
    )
    
    text = response.text.strip()
    if text.startswith('`json'):
        text = text[7:]
    if text.startswith('`'):
        text = text[3:]
    if text.endswith('`'):
        text = text[:-3]
    return json.loads(text.strip())

def process_issue_task(repo_name, issue_number, issue_title, issue_body):
    print(f'\n[WEBHOOK TRIGGERED] Issue #{issue_number} in {repo_name}: {issue_title}')
    gh, client = get_clients()
    repo = gh.get_repo(repo_name)
    issue = repo.get_issue(number=issue_number)
    
    # 1. Comment on issue
    issue.create_comment('🤖 **AI QA Agent Activated!**\n\nMain is issue ko automatically analyze kar raha hoon aur fix prepare kar raha hoon...')
    
    # 2. Get code
    code_files = get_repo_code_context(repo)
    
    # 3. Analyze bug with Gemini
    fix_data = analyze_and_fix_bug(client, issue_title, issue_body or '', code_files)
    target_file = fix_data['file_path']
    explanation = fix_data['explanation']
    fixed_content = fix_data['fixed_content']
    
    # 4. Create branch
    base_branch = repo.get_branch('main')
    new_branch_name = f'fix-issue-{issue_number}-{int(time.time())}'
    repo.create_git_ref(ref=f'refs/heads/{new_branch_name}', sha=base_branch.commit.sha)
    
    # 5. Commit fix
    file_obj = repo.get_contents(target_file, ref=new_branch_name)
    repo.update_file(
        path=target_file,
        message=f'Fix #{issue_number}: {issue_title}',
        content=fixed_content,
        sha=file_obj.sha,
        branch=new_branch_name
    )
    
    # 6. Open PR
    pr = repo.create_pull(
        title=f'Fix: {issue_title} (Issue #{issue_number})',
        body=f'''### 🤖 Autonomous AI Agent Fix

This PR was automatically generated via Webhook for Issue #{issue_number}.

**Explanation of Fix:**
{explanation}

Closes #{issue_number}
''',
        head=new_branch_name,
        base='main'
    )
    
    # 7. Inform QA
    comment_msg = f'''✅ **Issue Resolved by AI Agent!**

Hey QA team! 👋 Maine code automatically fix kar diya hai.
* **Explanation:** {explanation}
* **Pull Request:** [{pr.title}]({pr.html_url})

Please PR aur code check kar lein! 🚀
'''
    issue.create_comment(comment_msg)
    print(f'[WEBHOOK FINISHED] Resolved Issue #{issue_number} -> PR #{pr.number}')

@app.get('/')
def home():
    return {'status': 'active', 'message': 'AI QA Bug-Fixing Agent Webhook Server is running!'}

@app.post('/webhook')
async def handle_github_webhook(request: Request, background_tasks: BackgroundTasks):
    event = request.headers.get('X-GitHub-Event', '')
    payload = await request.json()
    
    # When a new issue is opened
    if event == 'issues' and payload.get('action') == 'opened':
        issue_data = payload.get('issue', {})
        repo_data = payload.get('repository', {})
        
        repo_name = repo_data.get('full_name')
        issue_number = issue_data.get('number')
        issue_title = issue_data.get('title')
        issue_body = issue_data.get('body')
        
        # Run in background so GitHub webhook gets fast 200 OK
        background_tasks.add_task(
            process_issue_task,
            repo_name,
            issue_number,
            issue_title,
            issue_body
        )
        return {'status': 'processing_in_background', 'issue': issue_number}
        
    return {'status': 'ignored', 'event': event, 'action': payload.get('action')}

if __name__ == '__main__':
    port = int(os.getenv('PORT', 8000))
    uvicorn.run('agent:app', host='0.0.0.0', port=port)
