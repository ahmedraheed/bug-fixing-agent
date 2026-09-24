# Autonomous Bug Fixing AI Agent - Project Memory & Context

## 1. Project Overview
- **Name:** Autonomous QA Bug-Fixing AI Agent (v2.4 - Discord Bot, Voice Mission Control & CI/CD)
- **Local Path:** D:\bug-fixing-agent
- **GitHub Repository (Agent Brain):** https://github.com/ahmedraheed/bug-fixing-agent
- **Test Repository (Target Codebase):** https://github.com/ahmedraheed/ai-qa-agent-test
- **Production Cloud URL:** `https://web-production-9d849.up.railway.app`
- **Dashboard Web UI:** `https://web-production-9d849.up.railway.app/dashboard` (Local: `http://localhost:8000/dashboard`)
- **Live Cloud Webhook:** `https://web-production-9d849.up.railway.app/webhook`
- **Discord Bot:** Active on server "My AI Dev Team" (Bot Commands: `!fix`, `!repos`, `!ping`)

## 2. Tech Stack & Architecture
- **Language & Runtime:** Python 3.11 / 3.14 (FastAPI + Uvicorn)
- **AI Models:** 
  - Reasoning & Bug Fixing: Google Gemini (`gemini-3.6-flash`, `gemini-3.5-flash-lite`, `gemini-2.5-flash` with dynamic fallback cascade)
  - Code Vector Embeddings: `gemini-embedding-001` via `google-genai` SDK
- **Architecture Pattern:** Autonomous Multi-turn Agentic Loop with Dynamic Tool Calling & RAG (ReAct / Devin Style)
- **Security Guardrails:** HMAC-SHA256 Signature Verification (`X-Hub-Signature-256`) + Pre-commit Secret Sanitizer
- **Human-in-the-Loop:** Interactive Web Dashboard with live side-by-side diffs and manual PR approval gate
- **GitHub Integration:** PyGithub (Personal Access Token) + Webhooks
- **CI/CD Integration:** GitHub Actions Automated Test Suite (`.github/workflows/ci.yml` in target repos) + Railway Cloud Continuous Deployment

## 3. Features & Modules
1. **Interactive Tools Toolkit (`agent_tools.py`)**:
   - `list_directory(path)`: Dynamically explores folders without loading whole repos into context.
   - `search_code(query)`: Exact keyword/symbol search across codebase.
   - `semantic_code_search(query)`: Vector similarity search over chunked functions using `gemini-embedding-001`.
   - `read_file(path, start, end)`: Reads exact code ranges with line numbers.
   - `edit_file(path, content, explanation)`: Stages multi-file fixes with automatic secret masking.
   - `finish_task(summary, resolution_details)`: Concludes agent reasoning.

2. **RAG & Semantic Code Search (`rag_engine.py`)**:
   - Function & class AST-based code chunker.
   - High-dimensional cosine similarity search for finding code from natural language bug reports.

3. **Multi-Turn PR Review Loop (`agent_brain.py` & `agent.py`)**:
   - Listens to QA comments on Pull Requests.
   - Ignores bot comments to avoid feedback loops.
   - Reads QA critique, checks out the PR branch, applies revisions, and replies directly to QA.

4. **Security & Guardrails (`security.py`)**:
   - `verify_github_signature`: Validates `X-Hub-Signature-256` HMAC-SHA256.
   - `scan_and_mask_secrets`: Scans for GitHub tokens, Google API keys, AWS keys, and passwords before staging/committing.

5. **Voice-Activated Mission Control (`templates/dashboard.html` & `agent.py`)**:
   - Glowing animated Neon Microphone button with pulsing audio visualizer waves.
   - Real-time in-browser speech recognition supporting Urdu, Roman Urdu, and English.
   - Gemini parses raw spoken voice instructions into formal software engineering issues.
   - Creates GitHub Issue automatically with `[Voice Directive]` tag, analyzes repository, and opens Pull Request!
   - Built-in Text-to-Speech (TTS) voice announcer that speaks when tasks finish.

6. **24/7 Discord Bot (`discord_bot.py`)**:
   - Directives via `!fix <instruction>` in Discord channels.
   - Automatically creates isolated Discord threads per task for streaming progress.
   - `!repos` command to list connected GitHub repositories.
   - Embeds Pull Request cards with links and summaries upon completion.

7. **CI/CD Quality Assurance (`.github/workflows/ci.yml`)**:
   - Runs unit tests on target repositories across Python versions upon PR submission.
   - Automatically validates that agent fixes are non-breaking and functional.

## 4. Daily Startup Commands
Terminal 1:
```bash
cd D:\bug-fixing-agent
python -m uvicorn agent:app --host 0.0.0.0 --port 8000
```
Open Dashboard in Browser:
`http://localhost:8000/dashboard`

Terminal 2:
```bash
ngrok http 8000
```
Update GitHub Webhook URL with new ngrok link: `https://<id>.ngrok-free.app/webhook`
*(Cloud deployment runs 24/7 on Railway without needing local terminals)*