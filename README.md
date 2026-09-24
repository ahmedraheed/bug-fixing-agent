<div align="center">

# 🤖 Autonomous AI Software Engineer
### *Enterprise-Grade, Agentic Bug-Fixing & Feature Engineering System*

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com/)
[![Google Gemini](https://img.shields.io/badge/Google%20Gemini-8E75C2?style=for-the-badge&logo=google&logoColor=white)](https://ai.google.dev/)
[![Discord Bot](https://img.shields.io/badge/Discord-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://discord.com/)
[![GitHub Actions CI](https://img.shields.io/badge/CI%2FCD-GitHub%20Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white)](https://github.com/features/actions)
[![Railway Cloud](https://img.shields.io/badge/Deploy-Railway-0B0D0E?style=for-the-badge&logo=railway&logoColor=white)](https://railway.app/)

<p align="center">
  <b>An autonomous AI software engineer capable of exploring repositories, understanding complex issues, executing multi-step tool loops, writing unit tests, sanitizing secrets, and opening production-verified Pull Requests from Voice, Discord, or GitHub Webhooks.</b>
</p>

[Live Cloud Dashboard](https://web-production-9d849.up.railway.app/dashboard) • [Target Test Repo](https://github.com/ahmedraheed/ai-qa-agent-test) • [Verified Pull Request Demo](https://github.com/ahmedraheed/ai-qa-agent-test/pull/14)

---

</div>

## 📌 Executive Summary

Modern AI coding assistants (like Copilot or single-shot ChatGPT prompts) require heavy human babysitting: copying code, navigating directories, running tests, and manually opening git branches.

**This project builds an autonomous AI Software Engineer (Devin-style architecture).** Instead of just writing code snippets, it operates as a full-fledged junior-to-mid developer inside your engineering organization:
1. It listens to **GitHub Issues**, **Voice Directives**, or **Discord Chat Commands** (`!fix ...`).
2. It autonomously explores file trees, searches codebases using **Semantic Vector RAG**, and reads relevant source files.
3. It writes clean code, adds comprehensive **unit tests**, and runs pre-commit **security guardrails**.
4. It creates isolated git branches, pushes code, and opens **GitHub Pull Requests**.
5. It integrates with **GitHub Actions CI/CD** to ensure all tests pass green before human review.
6. It listens to **QA Review comments** on the PR and self-corrects code iteratively.

---

## 🏛️ System Architecture

```
                                  USER INTERFACES
                     ┌───────────────────┬───────────────────┐
                     │                   │                   │
             🎙️ Voice Dashboard   💬 Discord Bot       🐙 GitHub Webhook
             (Web Speech API)       (!fix command)     (issues: opened)
                     │                   │                   │
                     └───────────────────┼───────────────────┘
                                         ▼
                     ┌───────────────────────────────────────┐
                     │    FASTAPI CENTRAL ORCHESTRATOR      │
                     │  (Deduplication, Security, Queuing)   │
                     └───────────────────┬───────────────────┘
                                         ▼
                     ┌───────────────────────────────────────┐
                     │         AI AGENTIC CORE (LLM)         │
                     │    Gemini 3.6 / 3.5 / 2.5 Cascade     │
                     └───────────────────┬───────────────────┘
                                         │  ReAct Loop (Tools)
       ┌─────────────────┬───────────────┴───────────────┬─────────────────┐
       ▼                 ▼                               ▼                 ▼
📁 list_dir       🔍 search_code                  🧠 RAG Vector     ✏️ edit_file
(Explore Tree)   (Grep Exact)                   (Code Embeddings)  (Stage Fixes)
       │                 │                               │                 │
       └─────────────────┴───────────────┬───────────────┴─────────────────┘
                                         ▼
                     ┌───────────────────────────────────────┐
                     │      SECURITY & QUALITY SHIELD        │
                     │ • HMAC-SHA256 Webhook Verification    │
                     │ • Pre-Commit Regex Secret Sanitizer   │
                     │ • Human-in-the-Loop Review Toggle     │
                     └───────────────────┬───────────────────┘
                                         ▼
                     ┌───────────────────────────────────────┐
                     │         TARGET GITHUB REPO            │
                     │ • Feature Branch Created              │
                     │ • Production Pull Request Opened      │
                     └───────────────────┬───────────────────┘
                                         ▼
                     ┌───────────────────────────────────────┐
                     │         GITHUB ACTIONS CI/CD          │
                     │ • Python 3.10 / 3.11 / 3.12 Matrix    │
                     │ • Automated Unit Tests Execution      │
                     │ • Green Checkmark Passed (✅)         │
                     └───────────────────┬───────────────────┘
                                         ▼
                     ┌───────────────────────────────────────┐
                     │      REAL-TIME NOTIFICATIONS          │
                     │ • Discord Live Thread Updates         │
                     │ • Mission Control Unified Diff UI     │
                     │ • GitHub PR Comment with Details      │
                     └───────────────────────────────────────┘
```

---

## 🚀 Key Engineering Pillars

### 1. 🤖 Autonomous Multi-Tool Agentic Loop (`agent_brain.py` & `agent_tools.py`)
Traditional LLMs hallucinate because they try to solve problems in a single shot without seeing the codebase. Our agent runs an autonomous **ReAct (Reasoning + Acting) loop** equipped with deterministic tools:
* `list_directory`: Recursively navigates project directory structures.
* `search_code`: Fast grep search for classes, functions, or error strings.
* `read_file`: Reads specific line ranges with line numbering for pinpoint precision.
* `edit_file`: Performs surgical, multi-file code replacements without corrupting existing code.
* `finish_task`: Generates structured technical explanation and concludes reasoning.

### 2. 🧠 Codebase-Scale Semantic RAG (`rag_engine.py`)
For repositories with thousands of files, passing entire codebases into LLM context windows is expensive and noisy.
* **AST-Based Chunking:** Parses Python files into syntax trees, extracting discrete functions and classes with their docstrings and signatures.
* **Dense Vector Embeddings:** Uses Google's `gemini-embedding-001` model to generate high-dimensional embeddings.
* **Cosine Similarity Search:** Allows the agent to find code using natural language queries (e.g., querying *"handling zero division"* locates `def divide(a, b)` immediately).

### 3. 🛡️ Enterprise Security & Guardrails (`security.py`)
Engineered with zero-trust production security principles:
* **HMAC-SHA256 Webhook Verification:** Verifies the cryptographic `X-Hub-Signature-256` payload header from GitHub to prevent spoofing.
* **Pre-Commit Secret Leak Sanitizer:** An automated regex scanning layer checks all staged diffs for accidental leaks of GitHub PAT tokens, Google API keys, AWS credentials, or hardcoded passwords before git commits are created.

### 4. 🔄 Multi-Turn QA Feedback & Self-Correction Loop
If a human reviewer or QA engineer leaves a critique on a Pull Request (e.g., *"Please handle negative numbers for cube root"*):
* The agent detects `issue_comment` or `pull_request_review_comment` webhooks.
* Ignores bot comments to prevent infinite feedback loops.
* Checks out the PR branch, reads the critique, re-runs investigation tools, updates the code, and replies directly to the QA engineer on GitHub.

### 5. 🎙️ Voice-Activated Mission Control (`templates/dashboard.html`)
* **Real-time Web Speech Recognition:** Enables developers to speak bug reports in Urdu, Roman Urdu, or English.
* **Gemini Directive Parsing:** Transforms spoken commands into formal engineering titles, problem statements, and requirements.
* **Human-in-the-Loop Gate:** Includes an approval toggle allowing humans to inspect unified side-by-side git diffs before PR creation.
* **Audio Feedback:** Real-time visual waveforms with text-to-speech (TTS) voice announcements when tasks succeed.

### 6. 💬 24/7 Discord Bot Integration (`discord_bot.py`)
* Deployed 24/7 on Railway Cloud.
* **Commands:**
  * `!fix <instruction>`: Dictate fixes directly in Discord chat.
  * `!repos`: Live list of all accessible GitHub repositories.
  * `!ping`: Health and latency check.
* **Threaded Isolation:** Automatically creates a dedicated Discord thread for each task, streaming real-time investigation steps and embedding Pull Request cards upon completion.

### 7. ⚙️ End-to-End CI/CD Pipeline
* **Target Repo CI:** Configured GitHub Actions workflow (`.github/workflows/ci.yml`) running test matrices across Python 3.10, 3.11, and 3.12. Every PR generated by the AI agent is instantly validated.
* **Central Repo CD:** Continuous Deployment via Railway Cloud with zero downtime on every push to `main`.

### 8. ⚡ Adaptive Model Cascade & 429 Resilience
* Employs an intelligent fallback cascade: `["gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"]`.
* Detects rate limits (`429 RESOURCE_EXHAUSTED`), extracts retry delays using regex, applies exponential backoff, and seamlessly cascades to the next available model without failing the user's task.

---

## 📊 Comparison: Naive LLM vs. Our Autonomous Agent

| Feature | Naive LLM (ChatGPT / Copilot) | Our Autonomous Agent |
| :--- | :--- | :--- |
| **Execution** | Single-shot prompt; copy-paste needed | Fully autonomous multi-turn ReAct loop |
| **Context** | Limited to pasted snippet | Semantic RAG across entire multi-file repo |
| **Git Operations** | None (manual) | Creates branch, commits, opens PR |
| **Testing** | Untested code snippets | Writes unit tests + triggers GitHub Actions CI |
| **Security** | Might output leaked keys in code | Pre-commit secret sanitizer & HMAC verification |
| **QA Feedback** | Re-prompt manually | Reads PR comments & self-heals code |
| **Interfaces** | Web chat only | Discord Bot + Voice UI + Webhook automation |

---

## 📁 Repository Structure

```
bug-fixing-agent/
│
├── agent.py                 # FastAPI server, webhook handler, voice API, task queue
├── agent_brain.py           # Autonomous ReAct agent runner, model cascade, PR generator
├── agent_tools.py           # Tool definitions (list_dir, search, read, edit, finish)
├── rag_engine.py            # AST-based code chunking & vector embedding search
├── security.py              # HMAC-SHA256 validation & secret leak sanitizer
├── discord_bot.py           # 24/7 Discord bot worker (!fix, !repos, live threads)
│
├── templates/
│   └── dashboard.html       # Mission Control UI (Voice mic, diff viewer, approval toggle)
│
├── .github/
│   └── workflows/
│       └── agent.yml        # CI test workflow
│
├── requirements.txt         # Production dependencies
├── Procfile                 # Cloud web dyno definition for Railway
├── PROJECT_MEMORY.md        # Technical architecture memory & history
└── README.md                # Comprehensive documentation
```

---

## 🛠️ Tech Stack

* **Core Runtime:** Python 3.11+ / 3.14
* **Web Framework:** FastAPI, Uvicorn, Jinja2
* **AI & Embeddings:** Google GenAI SDK (`gemini-3.6-flash`, `gemini-3.5-flash-lite`, `gemini-embedding-001`)
* **GitHub Integration:** PyGithub, GitHub REST API, Webhooks
* **Bot Engine:** Discord.py
* **Cloud & DevOps:** Railway Cloud, GitHub Actions CI/CD, Git
* **Frontend:** HTML5, Vanilla CSS, Web Speech Recognition API, AudioContext API

---

## 🧪 Proven Case Study

### Directive:
A developer typed in Discord:
```text
!fix calculator mein cube aur cube_root ka function add kardo
```

### Autonomous Actions Taken:
1. **Gemini Parsing:** Converted natural language into Issue #13: *"Add cube and cube root functions to the calculator"*.
2. **Investigation:** Agent called `search_code` and `read_file` to inspect `calculator.py` and `test_calculator.py`.
3. **Edge Case Handling:** Implemented `cube(x)` ($x^3$) and `cube_root(x)$ with negative number real root support:
   ```python
   def cube(x):
       return x ** 3

   def cube_root(x):
       if x < 0:
           return -((-x) ** (1/3))
       return x ** (1/3)
   ```
4. **Unit Tests:** Added 7 test assertions covering positive, negative, and zero values in `test_calculator.py`.
5. **Security Scan:** Pre-commit sanitizer verified 0 leaked keys.
6. **PR Creation:** Opened **[Pull Request #14](https://github.com/ahmedraheed/ai-qa-agent-test/pull/14)**.
7. **CI Validation:** GitHub Actions CI triggered automatically and **Passed with Green Checkmark ✅**.
8. **Discord Notification:** Streamed resolution summary back into the Discord thread.

---

## 🚦 Quick Start Guide

### 1. Clone & Install
```bash
git clone https://github.com/ahmedraheed/bug-fixing-agent.git
cd bug-fixing-agent
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment (`.env`)
Create a `.env` file in the root directory:
```env
GITHUB_TOKEN=ghp_your_personal_access_token
GEMINI_API_KEY=your_gemini_api_key
DISCORD_BOT_TOKEN=your_discord_bot_token
GITHUB_REPO=ahmedraheed/ai-qa-agent-test
GITHUB_WEBHOOK_SECRET=your_optional_webhook_secret
PORT=8000
```

### 3. Run Locally
```bash
python agent.py
```
* **Mission Control Web Dashboard:** `http://localhost:8000/dashboard`
* **API Documentation:** `http://localhost:8000/docs`

---

## 💼 Why Recruiters & Engineering Leaders Care

* **Demonstrates Systems-Level AI Engineering:** Moves beyond basic prompt engineering into deterministic tool calling, AST parsing, and stateful agentic loops.
* **Production Reliability Focus:** Implements fallback cascades, exponential backoff for rate limits, and cryptographic webhook verification.
* **Cross-Platform Integration:** Combines WebSockets, Web APIs, Discord bots, and GitHub APIs into a cohesive ecosystem.
* **Full-Cycle CI/CD Mastery:** Shows deep understanding of modern DevOps workflows, automated testing, and developer experience (DevEx).

---

<div align="center">
  <b>Built with ❤️ by Ahmed Rasheed</b><br>
  <i>Empowering engineering teams with Autonomous AI Teammates.</i>
</div>
