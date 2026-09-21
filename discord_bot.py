import os
import asyncio
import discord
from discord.ext import commands
from typing import Optional

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

@bot.event
async def on_ready():
    print(f"[DISCORD BOT] Logged in successfully as {bot.user} (ID: {bot.user.id})")
    try:
        activity = discord.Activity(type=discord.ActivityType.watching, name="GitHub Repos for Bugs | !fix")
        await bot.change_presence(status=discord.Status.online, activity=activity)
    except Exception as e:
        print(f"[DISCORD WARNING] Failed to set presence: {e}")

@bot.command(name="ping")
async def ping_cmd(ctx):
    await ctx.send(f"🏓 Pong! AI Bug-Fixing Agent is active. Latency: `{round(bot.latency * 1000)}ms`")

@bot.command(name="repos")
async def repos_cmd(ctx):
    from agent import get_github_client
    try:
        gh = get_github_client()
        user = gh.get_user()
        repos = [r.full_name for r in user.get_repos(sort="updated")[:10]]
        embed = discord.Embed(
            title="📂 Connected GitHub Repositories",
            description="\n".join([f"• `{r}`" for r in repos]),
            color=0x06b6d4
        )
        embed.set_footer(text="Use !fix <repo> <instruction> or !fix <instruction>")
        await ctx.send(embed=embed)
    except Exception as e:
        await ctx.send(f"⚠️ Error fetching repos: `{e}`")

@bot.command(name="fix")
async def fix_cmd(ctx, *, prompt: str):
    """
    Directly initiates an autonomous bug fixing or feature development task from Discord.
    Usage: !fix [repo_name] [instruction] or !fix [instruction]
    """
    from agent import parse_voice_command, process_issue_task, TASKS, get_github_client
    import time
    import uuid

    default_repo = os.getenv("GITHUB_REPO", "ahmedraheed/ai-qa-agent-test")
    repo_name = default_repo

    # Check if user specified repo in prompt (e.g. !fix ahmedraheed/ai-qa-agent-test add power)
    words = prompt.split()
    instruction = prompt
    if len(words) > 1 and "/" in words[0]:
        repo_name = words[0]
        instruction = " ".join(words[1:])

    # Initial acknowledgement
    embed = discord.Embed(
        title="🤖 AI Software Engineer Activated!",
        description=f"Received directive for **`{repo_name}`**:\n\n> *\"{instruction}\"*",
        color=0x8b5cf6
    )
    embed.add_field(name="Status", value="🧠 Parsing instruction with Gemini...", inline=False)
    msg = await ctx.send(embed=embed)

    # Create thread for live progress updates
    thread = None
    try:
        thread = await msg.create_thread(name=f"Fix: {instruction[:45]}", auto_archive_duration=60)
        await thread.send(f"👋 Hey {ctx.author.mention}! Main is task par autonomously kaam shuru kar raha hoon.")
    except Exception as e:
        print(f"[DISCORD NOTICE] Could not create thread: {e}")

    # Parse command
    parsed = parse_voice_command(instruction)
    title = parsed.get("title", f"Discord Directive: {instruction[:50]}")
    body = parsed.get("body", instruction)

    # Create GitHub Issue
    issue_number = int(time.time()) % 10000
    try:
        gh = get_github_client()
        repo = gh.get_repo(repo_name)
        issue = repo.create_issue(
            title=f"[Discord Directive] {title}",
            body=f"{body}\n\n---\n*🎮 Triggered via Discord by @{ctx.author.name}: \"{instruction}\"*"
        )
        issue_number = issue.number
        if thread:
            await thread.send(f"📝 **GitHub Issue Created:** #{issue.number} - [{issue.title}]({issue.html_url})")
    except Exception as e:
        if thread:
            await thread.send(f"⚠️ Issue creation warning: `{e}`")

    task_id = str(uuid.uuid4())[:8]
    TASKS[task_id] = {
        "task_id": task_id,
        "created_at": time.time(),
        "repo_name": repo_name,
        "issue_number": issue_number,
        "issue_title": title,
        "status": "queued",
        "summary": f"Discord Directive: {instruction[:60]}",
        "diffs": {},
        "source": "discord",
        "discord_author": str(ctx.author)
    }

    # Step callback to post live updates to Discord thread
    async def post_thread_update(text):
        if thread:
            try:
                await thread.send(text)
            except Exception:
                pass

    # Run in background loop
    loop = asyncio.get_running_loop()

    def run_sync_task():
        process_issue_task(
            task_id=task_id,
            repo_name=repo_name,
            issue_number=issue_number,
            issue_title=title,
            issue_body=body
        )

    if thread:
        await thread.send("🔍 **Autonomous Investigation Started:** Repo explore ki ja rahi hai...")

    # Run agent task in thread executor
    await loop.run_in_executor(None, run_sync_task)

    # Check result
    result_task = TASKS.get(task_id, {})
    status = result_task.get("status")

    if status == "success":
        pr_url = result_task.get("pr_url")
        pr_title = result_task.get("pr_title")
        summary = result_task.get("summary")
        committed_files = result_task.get("committed_files", [])

        res_embed = discord.Embed(
            title="✅ Issue Resolved & PR Created!",
            description=f"Hey {ctx.author.mention}! Code autonomously fix kar diya gaya hai.",
            color=0x10b981
        )
        res_embed.add_field(name="Pull Request", value=f"[{pr_title}]({pr_url})", inline=False)
        res_embed.add_field(name="Summary", value=summary or "Updated code", inline=False)
        res_embed.add_field(name="Modified Files", value=", ".join([f"`{f}`" for f in committed_files]) or "None", inline=False)
        res_embed.add_field(name="Dashboard", value="[Mission Control](https://web-production-9d849.up.railway.app/dashboard)", inline=False)

        await ctx.send(embed=res_embed)
        if thread:
            await thread.send("🎉 **All done!** PR ready for merge.")

    elif status == "pending_approval":
        res_embed = discord.Embed(
            title="⏸️ Fix Staged - Approval Required",
            description=f"Fix stage ho gaya hai lekin **Human Approval** zaroori hai.\n\n[Dashboard par Review Karein](https://web-production-9d849.up.railway.app/dashboard)",
            color=0xf59e0b
        )
        await ctx.send(embed=res_embed)

    elif status == "no_changes":
        note = result_task.get("message") or "Codebase is already up to date or feature already exists."
        res_embed = discord.Embed(
            title="ℹ️ Codebase Up-To-Date (No Changes Needed)",
            description=f"Hey {ctx.author.mention}! Agent ne repository inspect ki aur dekha ke requested function ya logic already exist karti hai:\n\n> *\"{note}\"*",
            color=0x06b6d4
        )
        res_embed.add_field(name="Dashboard", value="[Mission Control](https://web-production-9d849.up.railway.app/dashboard)", inline=False)
        await ctx.send(embed=res_embed)
        if thread:
            await thread.send(f"ℹ️ **No Changes Needed:** Feature already present in repo.")

    else:
        err = result_task.get("error", "Failed to fix issue")
        res_embed = discord.Embed(
            title="⚠️ Task Failed",
            description=f"Agent ko fix karne mein masla aya:\n`{err}`",
            color=0xef4444
        )
        await ctx.send(embed=res_embed)

@bot.command(name="helpme")
async def help_cmd(ctx):
    embed = discord.Embed(
        title="🤖 AI Bug-Fixing Agent - Commands",
        description="Autonomous Software Engineer Bot for GitHub Codebases",
        color=0x06b6d4
    )
    embed.add_field(name="!fix <instruction>", value="Dictate a bug fix or feature (e.g. `!fix calculator mein square root add karo`)", inline=False)
    embed.add_field(name="!repos", value="List accessible GitHub repositories", inline=False)
    embed.add_field(name="!ping", value="Check bot connection latency", inline=False)
    embed.add_field(name="Dashboard", value="[Open Mission Control](https://web-production-9d849.up.railway.app/dashboard)", inline=False)
    await ctx.send(embed=embed)

async def start_discord_bot(token: str):
    """Starts the Discord bot in the background."""
    print("[DISCORD BOT] Starting bot background worker...")
    try:
        await bot.start(token)
    except Exception as e:
        print(f"[DISCORD BOT ERROR] Could not start bot: {e}")
