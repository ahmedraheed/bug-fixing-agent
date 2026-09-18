# Autonomous Bug Fixing AI Agent - Project Memory & Context

## 1. Project Overview
- **Name:** Autonomous QA Bug-Fixing AI Agent (v2.0 - Agentic Loop)
- **Local Path:** D:\bug-fixing-agent
- **GitHub Repository (Agent Brain):** https://github.com/ahmedraheed/bug-fixing-agent
- **Test Repository (Target Codebase):** https://github.com/ahmedraheed/ai-qa-agent-test

## 2. Tech Stack & Architecture
- **Language & Runtime:** Python 3.14 (FastAPI + Uvicorn)
- **AI Model:** Google Gemini 2.5 Flash via `google-genai` (2.24.0+) SDK
- **Architecture Pattern:** Autonomous Multi-turn Agentic Loop with Dynamic Tool Calling
- **GitHub Integration:** PyGithub (authenticating via Personal Access Token)
- **Networking:** ngrok / Webhooks / GitHub Actions runner

## 3. How the Agentic Loop Works (v2.0)
1. GitHub issue opened -> Webhook triggers FastAPI `/webhook` or GitHub Action triggers `run_action.py`.
2. Agent posts an activation notice on the issue.
3. Interactive `RepoEnvironment` initializes with autonomous tools:
   - `list_directory(path)`: Dynamically navigates repo folders.
   - `search_code(query)`: Searches across all code files for keywords/functions.
   - `read_file(path, start_line, end_line)`: Reads exact code lines with line numbering.
   - `edit_file(path, content, explanation)`: Stages modifications across single or multiple files.
   - `finish_task(summary, resolution_details)`: Marks resolution complete.
4. Gemini explores the repo step-by-step like a human engineer, reads source files, diagnoses the bug, stages the fix, and concludes with `finish_task`.
5. Automatic rate-limit handling (`429 RESOURCE_EXHAUSTED` backoff and retry).
6. Agent creates a new branch (`auto-fix-issue-<num>-<timestamp>`).
7. Agent commits all staged files to the branch.
8. Agent opens a Pull Request with an explanation, list of modified files, and full execution trace.
9. Agent comments on the GitHub Issue informing the QA team with the PR link.

## 4. Key Files
- `agent_tools.py`: `RepoEnvironment` containing interactive tools for repo navigation, search, reading, and staging.
- `agent_brain.py`: Core agentic runner, retry handling, branch/PR creation, and trace reporting.
- `agent.py`: FastAPI server for webhook reception and background task scheduling.
- `run_action.py`: Standalone CLI runner for GitHub Actions execution.
- `.github/workflows/agent.yml`: GitHub Action workflow definition.
- `requirements.txt`: Python dependencies.

## 5. Daily Startup Commands
Terminal 1:
```bash
cd D:\bug-fixing-agent
python -m uvicorn agent:app --host 0.0.0.0 --port 8000
```

Terminal 2:
```bash
ngrok http 8000
```
Update GitHub Webhook URL with new ngrok link: `https://<id>.ngrok-free.app/webhook`