import os
import time
import json
import base64
from dotenv import load_dotenv
from github import Github, Auth
from google import genai

load_dotenv()

GITHUB_TOKEN = os.getenv('GITHUB_TOKEN')
GITHUB_REPO = os.getenv('GITHUB_REPO')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

if not all([GITHUB_TOKEN, GITHUB_REPO, GEMINI_API_KEY]):
    print('Error: Missing environment variables in .env file.')
    exit(1)

gh = Github(auth=Auth.Token(GITHUB_TOKEN))
repo = gh.get_repo(GITHUB_REPO)
client = genai.Client(api_key=GEMINI_API_KEY)

def get_repo_code_context():
    '''Fetch relevant code files from the repository.'''
    files_context = {}
    try:
        contents = repo.get_contents('')
        while contents:
            file_content = contents.pop(0)
            if file_content.type == 'dir':
                contents.extend(repo.get_contents(file_content.path))
            elif file_content.path.endswith(('.py', '.js', '.ts', '.html', '.css', '.json', '.md')):
                if file_content.size < 50000: # only reasonably sized files
                    decoded = base64.b64decode(file_content.content).decode('utf-8', errors='ignore')
                    files_context[file_content.path] = decoded
    except Exception as e:
        print(f'Warning while fetching repo files: {e}')
    return files_context

def analyze_and_fix_bug(issue_title, issue_body, code_files):
    '''Prompt Gemini to analyze the bug and return fixed file content.'''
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

def process_issue(issue):
    print(f'\n[AGENT] New Issue Found: #{issue.number} - \"{issue.title}\"')
    print(f'[AGENT] Description: {issue.body}')
    
    # Notify on issue that agent is working on it
    issue.create_comment('🤖 **AI QA Agent Activated!**\n\nMain is issue ko analyze kar raha hoon aur fix prepare kar raha hoon...')
    
    # 1. Fetch repo code
    print('[AGENT] Fetching repository code files...')
    code_files = get_repo_code_context()
    
    # 2. Ask Gemini to solve
    print('[AGENT] Asking Gemini to analyze and fix the bug...')
    fix_data = analyze_and_fix_bug(issue.title, issue.body, code_files)
    
    target_file = fix_data['file_path']
    explanation = fix_data['explanation']
    fixed_content = fix_data['fixed_content']
    
    print(f'[AGENT] Bug fixed in {target_file}!')
    print(f'[AGENT] Fix explanation: {explanation}')
    
    # 3. Create a new branch for the fix
    base_branch = repo.get_branch('main')
    new_branch_name = f'fix-issue-{issue.number}-{int(time.time())}'
    repo.create_git_ref(ref=f'refs/heads/{new_branch_name}', sha=base_branch.commit.sha)
    print(f'[AGENT] Created new branch: {new_branch_name}')
    
    # 4. Commit changes to new branch
    file_obj = repo.get_contents(target_file, ref=new_branch_name)
    repo.update_file(
        path=target_file,
        message=f'Fix #{issue.number}: {issue.title}',
        content=fixed_content,
        sha=file_obj.sha,
        branch=new_branch_name
    )
    print(f'[AGENT] Committed changes to {new_branch_name}')
    
    # 5. Create Pull Request
    pr = repo.create_pull(
        title=f'Fix: {issue.title} (Issue #{issue.number})',
        body=f'''### 🤖 Autonomous AI Agent Fix

This PR was automatically generated to resolve Issue #{issue.number}.

**Explanation of Fix:**
{explanation}

Closes #{issue.number}
''',
        head=new_branch_name,
        base='main'
    )
    print(f'[AGENT] Created Pull Request: {pr.html_url}')
    
    # 6. Comment back on the Issue to inform QA
    comment_msg = f'''✅ **Issue Resolved by AI Agent!**

Hey QA team! 👋 Maine code fix kar diya hai.
* **Explanation:** {explanation}
* **Pull Request:** [{pr.title}]({pr.html_url})

Please PR aur code check kar lein! 🚀
'''
    issue.create_comment(comment_msg)
    print(f'[AGENT] Replied to QA on Issue #{issue.number} successfully!\n')

def run_agent_once():
    print(f'Checking {repo.full_name} for open issues...')
    open_issues = repo.get_issues(state='open')
    
    found = False
    for issue in open_issues:
        # Check if already processed
        comments = list(issue.get_comments())
        agent_already_replied = any('AI QA Agent' in c.body for c in comments)
        
        if not agent_already_replied and not issue.pull_request:
            found = True
            process_issue(issue)
            
    if not found:
        print('No new unprocessed QA issues found right now.')

if __name__ == '__main__':
    run_agent_once()
