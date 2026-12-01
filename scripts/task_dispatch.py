#!/usr/bin/env python3
"""
task_dispatch.py — Headless dispatcher for PM-OS task management.

Reads the agent queue, finds actionable tasks, and invokes Claude Code
in headless mode (`claude -p`) for each one.

Usage:
    python3 scripts/task_dispatch.py                  # process all actionable tasks
    python3 scripts/task_dispatch.py --task TASK-0001  # process a single task
    python3 scripts/task_dispatch.py --dry-run         # show what would be dispatched
"""

import json
import re
import signal
import subprocess
import os
import sys
import argparse
import time
import uuid
import glob as globmod
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import platform_lib
import task_lib
import packs_lib
import profile_lib
import harness_lib
import adaptations_lib
import html_artifact_lib

# ─── Constants ────────────────────────────────────────────────────────────────

PM_OS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ─── Load LangFuse env vars if not already set ───────────────────────────────
# .env.langfuse lives at the repo root and exports LANGFUSE_PUBLIC_KEY,
# LANGFUSE_SECRET_KEY, and LANGFUSE_HOST.  When dispatch is invoked from cron
# or a subprocess that didn't source the file, traces silently fail.
_env_langfuse = os.path.join(PM_OS_DIR, ".env.langfuse")
if not os.environ.get("LANGFUSE_SECRET_KEY") and os.path.isfile(_env_langfuse):
    with open(_env_langfuse) as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _line = _line.removeprefix("export ")
                _key, _, _val = _line.partition("=")
                os.environ[_key.strip()] = _val.strip()
TASK_CLI = os.path.join(PM_OS_DIR, "scripts", "task_cli.py")
LOCK_FILE = os.path.join(PM_OS_DIR, "datasets", "tasks", "_dispatch.lock")
LOG_DIR = os.path.join(PM_OS_DIR, "logs")
LOG_FILE = os.path.join(LOG_DIR, "dispatch.log")

PRIORITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


# ─── Logging ──────────────────────────────────────────────────────────────────

def _ensure_log_dir():
    """Create log directory if it does not exist."""
    os.makedirs(LOG_DIR, exist_ok=True)


def log(message, task_id=None):
    """Append a timestamped log entry to dispatch.log and print to stderr."""
    _ensure_log_dir()
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    prefix = f"[{ts}]"
    if task_id:
        prefix += f" [{task_id}]"
    line = f"{prefix} {message}"
    print(line, file=sys.stderr)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError as e:
        print(f"[{ts}] WARNING: Could not write to log file: {e}", file=sys.stderr)


def respawn(task_id, rerun=True):
    """Re-dispatch a single task in a fresh detached process (the shared re-run path
    used by the board's Rerun button and the judge's revision loop).

    OS-aware: builds the child env via platform_lib.headless_claude_env() (strips
    Claude/CMUX env so the child isn't seen as a nested session, and prepends the
    POSIX bin dirs only on non-Windows). Detaches via
    platform_lib.process_group_kwargs(). Returns the Popen on success or None on
    failure (callers decide how to surface it)."""
    script = os.path.abspath(__file__)
    env = platform_lib.headless_claude_env()
    cmd = [sys.executable, script, "--task", task_id] + (["--rerun"] if rerun else [])
    try:
        return subprocess.Popen(
            cmd, cwd=PM_OS_DIR, env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            **platform_lib.process_group_kwargs(),
        )
    except Exception as e:
        log(f"respawn failed for {task_id}: {e}", task_id=task_id)
        return None


# ─── Lockfile ─────────────────────────────────────────────────────────────────

def acquire_lock():
    """Acquire an exclusive lock on the dispatch lockfile.

    Returns the open file descriptor on success, or None if another
    dispatcher is already running.
    """
    os.makedirs(os.path.dirname(LOCK_FILE), exist_ok=True)
    try:
        fd = open(LOCK_FILE, "w")
    except (OSError, IOError):
        return None
    # non-blocking exclusive lock: another dispatcher holding it → None
    if not platform_lib.lock(fd, blocking=False):
        fd.close()
        return None
    fd.write(str(os.getpid()))
    fd.flush()
    return fd


def release_lock(fd):
    """Release the dispatch lock."""
    if fd:
        platform_lib.unlock(fd)
        try:
            fd.close()
        except (OSError, IOError):
            pass


HUMAN_INTERACTIVE_CARDS = {"program-setup", "receipt", "confirm", "graduation", "recommendation"}

# ─── Queue Reading ────────────────────────────────────────────────────────────

def get_actionable_tasks():
    """Fetch the agent queue and return tasks that are ready to dispatch.

    Actionable tasks are:
    - status: "open" (new, unstarted tasks)
    - status: "blocked" AND agent_status: "queued" (human answered, agent resumes)

    Returns a list of task dicts sorted by priority descending (critical first),
    then by created ascending (oldest first).
    """
    tasks = []
    for queue in ("agent", "collab"):
        try:
            result = subprocess.run(
                [sys.executable, TASK_CLI, "list", "--queue", queue, "--json"],
                capture_output=True,
                text=True,
                cwd=PM_OS_DIR,
                timeout=30,
            )
        except subprocess.TimeoutExpired:
            log(f"ERROR: task_cli.py list --queue {queue} timed out")
            continue
        except FileNotFoundError:
            log(f"ERROR: task_cli.py not found at {TASK_CLI}")
            return []

        if result.returncode != 0:
            log(f"ERROR: task_cli.py list --queue {queue} failed (rc={result.returncode}): {result.stderr.strip()}")
            continue

        try:
            queue_tasks = json.loads(result.stdout)
            tasks.extend(queue_tasks)
        except json.JSONDecodeError as e:
            log(f"ERROR: Failed to parse {queue} queue JSON: {e}")
            continue

    # Filter to actionable tasks
    actionable = []
    for t in tasks:
        status = t.get("status", "")
        agent_status = t.get("agent_status")

        if t.get("card_type") in HUMAN_INTERACTIVE_CARDS:
            continue

        if status == "open":
            actionable.append(t)
        elif status == "blocked" and agent_status == "queued":
            actionable.append(t)

    # Sort: priority descending (critical=0 first), then created ascending (oldest first)
    actionable.sort(key=lambda t: (
        PRIORITY_ORDER.get(t.get("priority", "medium"), 99),
        t.get("created", ""),
    ))

    return actionable


# ─── Skills Catalog ───────────────────────────────────────────────────────────

def parse_skill_frontmatter(path):
    """Read YAML frontmatter from a SKILL.md and extract name + description."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read(2000)  # frontmatter is near the top
    except OSError:
        return None, None

    # Match YAML frontmatter between --- delimiters
    match = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
    if not match:
        return None, None

    frontmatter = match.group(1)
    name = None
    desc = None
    for line in frontmatter.splitlines():
        if line.startswith("name:"):
            name = line.split(":", 1)[1].strip().strip('"').strip("'")
        elif line.startswith("description:"):
            desc = line.split(":", 1)[1].strip().strip('"').strip("'")
    return name, desc


def build_skills_catalog(root=None):
    """Walk .claude/skills/ and return a concise catalog of available skills,
    gated to the operator's active skill packs (packs_lib). Skills in no pack
    stay visible; a missing/empty manifest disables gating (all skills shown)."""
    root = root or PM_OS_DIR
    catalog_lines = []
    skills_dir = os.path.join(root, ".claude", "skills")
    if not os.path.isdir(skills_dir):
        return "(no skills directory found)"
    active_packs = profile_lib.config(root).get("active_skill_packs") or []
    visible = packs_lib.active_skill_folders(active_packs, root=root)
    for dirpath, dirs, files in os.walk(skills_dir):
        if "SKILL.md" in files:
            folder = os.path.basename(dirpath)
            if folder not in visible:
                continue
            name, desc = parse_skill_frontmatter(os.path.join(dirpath, "SKILL.md"))
            if name and desc:
                catalog_lines.append(f"- **{name}**: {desc}")
    return "\n".join(catalog_lines) if catalog_lines else "(no skills found)"


# ─── Worker System ───────────────────────────────────────────────────────────

WORKERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "workers")

# Minimal body for the synthetic fallback worker (no worker files on disk) and
# for any worker whose body and LangFuse prompt are both empty. Same
# placeholders as a worker file, so there is one prompt path.
_FALLBACK_PROMPT_BODY = """You are a Magnolia background worker. The operator queued this task on their board and will review the result there; nobody is watching while you work.

Skills in this repo package multi-step workflows. Use one when the task calls for that workflow:

{skills_catalog}

{house_style}

{assignment}"""

# Synthetic default worker used when no worker files exist
_FALLBACK_DEFAULT_WORKER = {
    "name": "default",
    "description": "Fallback default worker",
    "priority": 0,
    "match": {"task_type": [], "domains": [], "title_patterns": [], "description_patterns": []},
    "allowed_tools": ["Bash(*)", "Read(*)", "Write(*)", "Edit(*)", "WebFetch(*)", "WebSearch(*)", "Agent(*)", "mcp__*"],
    "skills": [],
    "langfuse_prompt": "worker-default",
    "timeout": 600,
    "max_turns": 30,
    "prompt_body": _FALLBACK_PROMPT_BODY,
}


def _parse_worker_frontmatter(path):
    """Parse YAML frontmatter from a worker .md file. Returns (frontmatter_dict, body_str)."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
    except OSError:
        return None, None

    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)", content, re.DOTALL)
    if not match:
        return None, None

    fm_text = match.group(1)
    body = match.group(2).strip()

    # Parse YAML frontmatter using ruamel.yaml (already a project dependency)
    from ruamel.yaml import YAML
    from io import StringIO
    yaml = YAML()
    yaml.preserve_quotes = True
    try:
        fm = yaml.load(StringIO(fm_text))
        if not isinstance(fm, dict):
            return None, None
        # Convert ruamel types to plain Python types
        fm = json.loads(json.dumps(fm, default=str))
    except Exception:
        return None, None

    # Coerce types
    try:
        fm["priority"] = int(fm.get("priority", 0))
    except (ValueError, TypeError):
        fm["priority"] = 0
    try:
        fm["timeout"] = int(fm.get("timeout", 600))
    except (ValueError, TypeError):
        fm["timeout"] = 600
    try:
        fm["max_turns"] = int(fm.get("max_turns", 30))
    except (ValueError, TypeError):
        fm["max_turns"] = 30

    # Ensure match is a dict with expected keys
    if not isinstance(fm.get("match"), dict):
        fm["match"] = {"task_type": [], "domains": [], "title_patterns": [], "description_patterns": []}
    for k in ("task_type", "domains", "title_patterns", "description_patterns"):
        if k not in fm["match"]:
            fm["match"][k] = []
        if not isinstance(fm["match"][k], list):
            fm["match"][k] = []

    # Ensure skills and allowed_tools are lists
    for k in ("skills", "allowed_tools"):
        if not isinstance(fm.get(k), list):
            fm[k] = []

    fm["prompt_body"] = body
    return fm, body


def load_workers():
    """Load all worker definitions from scripts/workers/. Returns list sorted by priority desc."""
    workers = []
    if not os.path.isdir(WORKERS_DIR):
        log("WARNING: Workers directory not found, using fallback default worker")
        return [_FALLBACK_DEFAULT_WORKER]

    for path in sorted(globmod.glob(os.path.join(WORKERS_DIR, "*.md"))):
        fm, body = _parse_worker_frontmatter(path)
        if fm and fm.get("name"):
            # Adaptation liveness gate: a worker tagged with an adaptation only
            # dispatches when that adaptation is live. Untagged workers carry no
            # `adaptation` field (and never appear in any manifest), so they cost
            # nothing here and are always included. The manifest stores a
            # worker's ref as its repo-relative path.
            if fm.get("adaptation"):
                ref = os.path.relpath(path, PM_OS_DIR)
                if not adaptations_lib.is_live("worker", ref):
                    log(f"DEBUG: skipping worker {fm['name']} - adaptation "
                        f"{fm['adaptation']} not live")
                    continue
            workers.append(fm)
        else:
            log(f"WARNING: Could not parse worker file: {os.path.basename(path)}")

    if not workers:
        log("WARNING: No valid worker files found, using fallback default worker")
        return [_FALLBACK_DEFAULT_WORKER]

    # Sort by priority descending (higher priority checked first)
    workers.sort(key=lambda w: w.get("priority", 0), reverse=True)
    return workers


_WORKER_MATCH_PROMPT = """You are a task router for a PM automation system. Given a task and a list of available workers, select the single best worker to handle it.

## Available Workers

{worker_list}

## Task to Route

Title: {title}
Queue: {queue}
Domain: {domain}
Task Type: {task_type}
Description: {description}

## Instructions

Pick the ONE worker best suited for this task based on its description, domain, and intent.
Consider what tools and skills the worker needs — e.g., meeting scheduling needs M365,
data analysis needs Pendo/Databricks, document creation needs writing workflows.

Routing rules:
- "Talk to [person]", "chat with", "meet with", "sync with", "connect with", "catch up with" → ALWAYS route to scheduler. These mean "schedule a meeting."
- Tasks in the collab queue that involve a person by name are almost always meetings → scheduler.
- Software bugs, defects, feature requests, QA items → ALWAYS route to ticket-creator. The ticket-creator drafts a Jira ticket.
- "verify [something] bug", "fix [something]", "file ticket", "[something] display bug", "[something] retention policy" → ticket-creator, NOT researcher.
- If the title contains "bug", "defect", "error", "broken", "fix", or describes a software problem → ticket-creator.
- Metrics work → product-analyst: defining success metrics, setting a goal, target or Rock, explaining why a metric dropped, spiked or went off track, deciding what to do with mixed results from a rollout or experiment, or designing a health dashboard. It has the metrics workflows; a metric drop is a diagnosis, not a software bug, unless the task says something is broken.

Return ONLY valid JSON with these fields:
{{
  "worker": "worker-name",
  "reason": "One sentence explaining why this worker is the best match"
}}

No markdown, no code fences, no explanation outside the JSON."""


def _match_worker_llm(task, workers):
    """Use Claude Haiku to match a task to the best worker. Returns (worker, reason) or (None, None)."""
    try:
        from parse_task_input import call_claude, extract_json, PARSER_MODEL
    except ImportError:
        return None, None

    # Build worker list for the prompt
    worker_descs = []
    for w in workers:
        name = w.get("name", "unknown")
        desc = w.get("description", "")
        domains = ", ".join(w.get("match", {}).get("domains", []))
        task_types = ", ".join(w.get("match", {}).get("task_type", []))
        tools_summary = ", ".join(w.get("allowed_tools", []))
        worker_descs.append(
            f"- **{name}**: {desc}"
            + (f" | Domains: {domains}" if domains else "")
            + (f" | Task types: {task_types}" if task_types else "")
        )
    worker_list = "\n".join(worker_descs)

    # Get task description if available
    description = ""
    task_id = task.get("id", "")
    if task_id:
        try:
            task_data = task_lib.read_task(task_id)
            description = (task_data.get("body", "") or "")[:500]  # cap to avoid huge prompts
        except Exception:
            pass

    # Try LangFuse prompt first, fall back to hardcoded
    prompt_template = _WORKER_MATCH_PROMPT
    try:
        from langfuse_client import fetch_prompt
        lf_prompt = fetch_prompt("worker-router", label="production")
        if lf_prompt is not None:
            prompt_template = lf_prompt.prompt
    except Exception:
        pass

    prompt = prompt_template.format(
        worker_list=worker_list,
        title=task.get("title", ""),
        queue=task.get("queue", ""),
        domain=task.get("domain", ""),
        task_type=task.get("task_type", ""),
        description=description or "(no description)",
    )

    try:
        raw = call_claude(prompt, "Route this task to the best worker.", model=PARSER_MODEL)
        result = extract_json(raw)
        worker_name = result.get("worker", "")
        reason = result.get("reason", "")
        return worker_name, reason
    except Exception as e:
        log(f"LLM worker match failed: {e}")
        return None, None


def match_worker(task, workers):
    """Match a task to the best worker using LLM, with regex fallback."""
    title = task.get("title", "")
    task_type = task.get("task_type") or ""
    domain = task.get("domain") or ""

    # Try LLM-based matching first
    llm_name, llm_reason = _match_worker_llm(task, workers)
    if llm_name:
        for w in workers:
            if w.get("name") == llm_name:
                log(f"LLM matched worker: {llm_name} — {llm_reason}")
                return w, 100, [f"llm: {llm_reason}"]
        log(f"LLM returned unknown worker '{llm_name}', falling back to regex")

    # Regex fallback (claude CLI unavailable, unknown worker name, etc.)
    log("Using regex fallback for worker matching")
    best_worker = None
    best_score = -999
    match_reasons = []

    for worker in workers:
        score = 0
        reasons = []
        m = worker.get("match", {})

        # 1. Exact task_type match (+100)
        type_list = m.get("task_type", [])
        if type_list and task_type in type_list:
            score += 100
            reasons.append(f"task_type={task_type} +100")

        # 2. Domain match (+20 or -50)
        domain_list = m.get("domains", [])
        if domain_list:
            if domain in domain_list:
                score += 20
                reasons.append(f"domain={domain} +20")
            elif domain:
                score -= 50
                reasons.append(f"domain={domain} not in {domain_list} -50")

        # 3. Title pattern match (+30 per hit, max 60)
        title_hits = 0
        for pattern in m.get("title_patterns", []):
            try:
                if re.search(pattern, title):
                    title_hits += 1
                    reasons.append(f"title~/{pattern}/ +30")
                    if title_hits >= 2:
                        break
            except re.error:
                pass
        score += title_hits * 30

        if score > best_score:
            best_score = score
            best_worker = worker
            match_reasons = reasons

    # Fall back to default if nothing scored positively
    if best_score <= 0 or best_worker is None:
        for w in workers:
            if w.get("name") == "default":
                return w, 0, ["fallback to default"]
        return _FALLBACK_DEFAULT_WORKER, 0, ["no workers matched, using fallback"]

    return best_worker, best_score, match_reasons


def build_skills_catalog_filtered(skill_paths, task_id=None):
    """Build the catalog for a worker's declared skills, and only those.

    A worker's skill list is an explicit allowlist, so this is NOT pack-gated
    and never widens: an empty list means no catalog (""), and a name that does
    not resolve to a skill folder is logged and skipped. A list whose names all
    fail to resolve therefore also yields "" (with warnings), rather than
    silently showing the worker every active skill."""
    if not skill_paths:
        return ""

    catalog_lines = []
    unresolved = []
    skills_dir = os.path.join(PM_OS_DIR, ".claude", "skills")
    for rel_path in skill_paths:
        entry = None
        # Try both SKILL.md and skill.md
        for filename in ("SKILL.md", "skill.md"):
            full_path = os.path.join(skills_dir, rel_path, filename)
            if os.path.isfile(full_path):
                name, desc = parse_skill_frontmatter(full_path)
                if name and desc:
                    entry = f"- **{name}**: {desc}"
                break
        if entry:
            catalog_lines.append(entry)
        else:
            unresolved.append(rel_path)

    if unresolved:
        log("WARN: worker skills not found or missing name/description, left out "
            f"of the catalog: {', '.join(unresolved)}", task_id=task_id)
    return "\n".join(catalog_lines)


# The lead-in a worker body puts before {skills_catalog}: a "## ... Skills"
# heading or a one-line sentence ending in ":", separated by a blank line.
_SKILLS_SECTION_RE = re.compile(
    r"(?:^(?:#{1,6}[^\n]*\bskills?\b[^\n]*|[^\n]*:)[ \t]*\n[ \t]*\n)?"
    r"^[ \t]*\{skills_catalog\}[ \t]*(?:\n[ \t]*)*(?:\n|\Z)",
    re.MULTILINE | re.IGNORECASE)


def drop_skills_section(template):
    """Remove {skills_catalog} and its lead-in line from a worker template, for
    a worker with no skills, so the prompt doesn't announce a list and then
    show nothing. A placeholder that isn't on its own line is just blanked."""
    out = _SKILLS_SECTION_RE.sub("", template)
    return out.replace("{skills_catalog}", "")


# ─── Prompt assembly ──────────────────────────────────────────────────────────
#
# A worker body is a template. Placeholders dispatch fills in:
#   {task_id}        the task id
#   {skills_catalog} the worker's skills (name: description lines)
#   {house_style}    scripts/prompts/house-style.md, the shared output standard
#   {assignment}     everything code already knows about this run: the task
#                    (frontmatter, description, activity log), the resolved source
#                    transcript, rerun feedback and prior output, where output
#                    goes, the lifecycle commands, and conditional shared notes
#   {rerun_block}    the rerun section on its own, for worker bodies that do not
#                    use {assignment} (empty on a first run)

HOUSE_STYLE_PATH = os.path.join(PM_OS_DIR, "scripts", "prompts", "house-style.md")
AGENT_OUTPUT_DIR = "datasets/product/agent-output"

# Frontmatter worth showing the worker. Everything else (session ids, judge
# scores, timestamps, agent bookkeeping) is noise for the work itself.
_TASK_FIELDS = ("task_type", "output_format", "tags", "created", "creator",
                "source_epic", "program_id", "card_type", "attachments")
_TASK_FIELD_PREFIXES = ("meeting_", "message_")
# Activity-log entries that carry no information for the worker.
_LOG_BOILERPLATE = ("Created task.", "Agent starting work on this task.")
_LOG_MAX_ENTRIES = 12
_LOG_ENTRY_CAP = 800
_BODY_CAP = 8000
_FEEDBACK_CAP = 4000

_CADENCE_RE = re.compile(r"PROG-\d+|datasets/programs|\bcadence\b|\bprograms?\b", re.IGNORECASE)
_OUTPUT_IN_LOG_RE = re.compile(r"Agent work complete\. Output: (.+?)(?: Awaiting human review\.)?\s*$")


def load_house_style(root=None):
    """The shared output standard (scripts/prompts/house-style.md). Empty string
    if the file is missing, so a broken checkout degrades instead of failing."""
    path = os.path.join(root, "scripts", "prompts", "house-style.md") if root else HOUSE_STYLE_PATH
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        log(f"WARN: house style not found at {path}")
        return ""


def _cap(text, limit):
    text = (text or "").strip()
    return text if len(text) <= limit else text[:limit].rstrip() + "\n…(truncated)"


def _rel(path):
    """Repo-relative path for display (absolute paths outside the repo pass through)."""
    try:
        rel = os.path.relpath(path, PM_OS_DIR)
    except ValueError:  # different drive on Windows
        return path
    return path if rel.startswith("..") else rel.replace(os.sep, "/")


def resolve_source_meeting(value, root=None):
    """Resolve a task's source_meeting to a transcript on disk.

    The field holds a repo-relative path, a path relative to the transcript
    target, or (after the classifier moved the file) only a stale path whose
    basename still matches. Returns the repo-relative path, or None."""
    if not value:
        return None
    root = root or PM_OS_DIR
    value = str(value).strip()
    target = profile_lib.transcript_config(root).get("target") or "datasets/meetings/"
    target_abs = target if os.path.isabs(target) else os.path.join(root, target)
    candidates = [value if os.path.isabs(value) else os.path.join(root, value),
                  os.path.join(target_abs, value)]
    for c in candidates:
        if os.path.isfile(c):
            return _rel(c)
    name = os.path.basename(value)
    if name:
        hits = globmod.glob(os.path.join(globmod.escape(target_abs), "**", globmod.escape(name)),
                            recursive=True)
        if hits:
            return _rel(sorted(hits)[0])
    return None


def _split_body(body):
    """Split a task body into (card contents, activity-log text)."""
    body = body or ""
    idx = body.find("\n## Activity Log")
    if idx == -1:
        return body.strip(), ""
    return body[:idx].strip(), body[idx:]


def _previous_output(fm, entries):
    """The output file the last run produced. A rerun resets agent_output, so
    fall back to the most recent 'Agent work complete. Output: <path>' entry."""
    out = str(fm.get("agent_output") or "").strip()
    if out:
        return out
    for e in reversed(entries):
        if e["actor"] == "agent":
            m = _OUTPUT_IN_LOG_RE.search(e["content"])
            if m:
                return m.group(1).strip()
    return None


def _is_human_feedback(e):
    c = e["content"]
    return (e["actor"] == "human" and bool(c) and c not in _LOG_BOILERPLATE
            and c != "Task reset for agent rerun." and e.get("type") != "status-change")


def _rerun_feedback(fm, entries):
    """Feedback on the previous attempt, as (human_comments, judge_fixes).

    Human comments: those logged since the last agent completion or failure,
    else the latest human comment anywhere. Judge fixes: the judge's
    `judge_fixes` list when it asked for a revision, else the text of the latest
    `[revision]` comment. The judge's `judge_why` note is deliberately not used:
    it is written for the operator and mixes praise with polish suggestions."""
    last_end = -1
    for i, e in enumerate(entries):
        c = e["content"]
        if e["actor"] == "agent" and (c.startswith("Agent work complete") or c.startswith("Agent failed")):
            last_end = i
    humans = [e for e in entries[last_end + 1:] if _is_human_feedback(e)]
    if not humans:
        humans = [e for e in entries if _is_human_feedback(e)][-1:]

    fixes = fm.get("judge_fixes")
    if isinstance(fixes, (list, tuple)) and fixes:
        fixes_text = "\n".join(f"{i}. {str(f).strip()}" for i, f in enumerate(fixes, 1))
    else:
        revisions = [e for e in entries if e["actor"] == "judge"
                     and e["content"].startswith("[revision]")
                     and "Re-dispatch failed" not in e["content"]]
        fixes_text = (revisions[-1]["content"].removeprefix("[revision]").strip()
                      if revisions else "")
    return humans, fixes_text


def build_rerun_block(fm, entries, previous_output, *, deliverable="file"):
    """The rerun section: the feedback itself, inline, plus the file to revise.
    One copy, used by both {assignment} and the standalone {rerun_block}."""
    lines = ["### This is a rerun",
             "A previous attempt at this task was sent back. Fix what the feedback "
             "below asks for, and don't repeat an approach it rejects. Where the "
             "operator's comment and the original description or the judge's fixes "
             "disagree, the operator's comment wins."]
    humans, fixes_text = _rerun_feedback(fm or {}, entries)
    for e in humans:
        lines += ["", f"**Operator's comment** ({e['timestamp']}):", _cap(e["content"], _FEEDBACK_CAP)]
    if fixes_text:
        lines += ["", "**Fixes the reviewing judge asked for:**", _cap(fixes_text, _FEEDBACK_CAP)]
    if not humans and not fixes_text:
        lines += ["", "No feedback was logged with the rerun; review the previous "
                      "output against the task and improve it."]
    if deliverable == "file" and previous_output:
        exists = os.path.isfile(os.path.join(PM_OS_DIR, previous_output))
        lines += ["", f"Previous output: `{previous_output}`"
                  + ("" if exists else " (not found on disk)") + ". "
                  "Revise that file in place and complete with the same `--output` "
                  "path; the card only opens the file it already points at, so a new "
                  "or re-dated copy would leave it stale."]
    elif deliverable == "card":
        lines += ["", "The previous draft is still in the task (its message fields or "
                      "task file); revise it there."]
    return "\n".join(lines)


def _log_line_content(e):
    """Activity-log text as shown to the worker. A judge score line keeps only
    the score: the note after it is written for the operator, not the worker."""
    c = e["content"]
    if e["actor"] == "judge":
        if c.startswith("Judge scored:"):
            return c.split(" — ", 1)[0].split(" - ", 1)[0]
        if c.startswith("[revision]"):
            return "Sent back for revision (fixes are in the rerun section)."
    return c


def _task_block(task_id, fm, card_contents, entries, task_path):
    """The task as data: core fields (shared with the chat runner), the extra
    frontmatter a worker uses, the card contents and the recent activity log."""
    from chat_runner import _task_context_block  # lazy: chat_runner imports this module
    core = _task_context_block({**fm, "id": task_id}, include_description=False,
                               heading="### Task")
    extra = []
    for k, v in fm.items():
        if v in (None, "", [], {}):
            continue
        if k in _TASK_FIELDS or k.startswith(_TASK_FIELD_PREFIXES):
            extra.append(f"- {k}: {v}")
    parts = [core + ("\n" + "\n".join(extra) if extra else ""),
             f"Task file: `{_rel(task_path)}`" if task_path else ""]
    contents = re.sub(r"^## Description\s*\n", "", card_contents or "").strip()
    parts.append("### Description and card contents\n"
                 + (_cap(contents, _BODY_CAP) or "(empty)"))
    shown = [e for e in entries if e["content"] not in _LOG_BOILERPLATE]
    if shown:
        omitted = len(shown) - _LOG_MAX_ENTRIES
        shown = shown[-_LOG_MAX_ENTRIES:]
        log_lines = ["### Activity log (oldest first)"]
        if omitted > 0:
            log_lines.append(f"({omitted} earlier entries omitted; the task file has them.)")
        for e in shown:
            tag = f" [{e['type']}]" if e.get("type") else ""
            log_lines.append(f"- {e['timestamp']} {e['actor']}{tag}: "
                             f"{_cap(_log_line_content(e), _LOG_ENTRY_CAP)}")
        parts.append("\n".join(log_lines))
    return "\n\n".join(p for p in parts if p)


def _output_section(task_id, fm, worker, previous_output, rerun):
    if (worker or {}).get("deliverable") == "card":
        return ""
    ext = ".html" if _resolved_format(fm, worker) == "html" else ".md"
    if rerun and previous_output:
        return ("### Where the output goes\n"
                f"Revise `{previous_output}` in place (see above).")
    if fm.get("agent_output"):
        return ("### Where the output goes\n"
                f"This task already has an output, `{fm['agent_output']}`. Continue "
                "in that file and complete with the same `--output` path; the card "
                "only opens the file it already points at.")
    today = datetime.now().strftime("%Y-%m-%d")
    return ("### Where the output goes\n"
            f"Unless the task or the workflow you use names another location, write "
            f"the deliverable to `{AGENT_OUTPUT_DIR}/{today}_<slug>{ext}`: date first, "
            f"an underscore, then a short lowercase kebab-case slug. The operator finds "
            f"work by its date-sorted name, so a differently named file gets lost.")


def _lifecycle_section(task_id, worker):
    card = (worker or {}).get("deliverable") == "card"
    complete = (f"`./scripts/task.sh agent:complete {task_id}` (no `--output`: the "
                f"deliverable lives on the card)" if card else
                f"`./scripts/task.sh agent:complete {task_id} --output \"<path>\"`")
    return "\n".join([
        "### Finishing",
        "The task is already marked running. End the run with exactly one of:",
        f"- Done: {complete}. Completing hands the work to the operator for review.",
        f"- Blocked: `./scripts/task.sh agent:ask {task_id} \"<one specific question>\"`, "
        "then stop. The card moves to the operator, and the task is dispatched "
        "again once they answer.",
        f"- Can't be done: `./scripts/task.sh agent:fail {task_id} --error \"<what went wrong>\"`.",
        f"For notes the operator should see but the deliverable shouldn't carry "
        f"(sources, assumptions, open items), add a card comment before completing: "
        f"`./scripts/task.sh update {task_id} --actor agent --comment \"...\"`.",
    ])


def _shared_notes(task_id, fm, card_contents, worker):
    """Conditional notes that used to be pasted into several workers."""
    notes = []
    text = " ".join([str(fm.get("title") or ""), card_contents or "",
                     str(fm.get("program_id") or ""), str(fm.get("tags") or "")])
    if _CADENCE_RE.search(text):
        notes.append(
            "Cadence program files (`datasets/programs/PROG-*.md`) carry frontmatter "
            "the Cadence tab and reconciler parse, so a hand-written one breaks them. "
            "Create a program only with `./scripts/task.sh program:create \"Title\" "
            "--type <type> --owner-role <role> --intent-file <file>`; to change one, "
            "edit only its `## Intent` section.")
    if (worker or {}).get("deliverable") != "card":
        notes.append(
            "If the task turns out to want a message or email drafted rather than a "
            "document, it was misrouted. Draft it the way the message worker does: "
            "follow `profile/voice/teams.md` or `profile/voice/email.md`, write it with "
            f"`./scripts/task.sh update {task_id} --actor agent --message-channel "
            "\"Teams\"|\"Email\" --message-to \"<name>\" [--message-subject \"...\"] "
            "--message-body \"...\"`, set the task type so the board shows the message "
            "card (`python3 -c \"import sys;sys.path.insert(0,'scripts');import task_lib;"
            f"task_lib.update_task('{task_id}',changes={{'task_type':'send-message'}})\"`), "
            "and complete without `--output`. Never send it.")
    if not notes:
        return ""
    return "### Notes\n" + "\n\n".join(notes)


def build_assignment(task_id, worker, rerun=False, task_data=None):
    """Render the {assignment} block: the task and everything code knows about
    this run, so the worker starts working instead of looking things up."""
    worker = worker or {}
    if task_data is None:
        try:
            task_data = task_lib.read_task(task_id)
        except Exception as e:
            log(f"WARN: could not read task for prompt ({e})", task_id=task_id)
            task_data = {}
    fm = dict(task_data.get("frontmatter") or {})
    card_contents, log_text = _split_body(task_data.get("body"))
    entries = task_lib.parse_activity_log(log_text)
    previous_output = _previous_output(fm, entries)
    deliverable = worker.get("deliverable") or "file"

    sections = [f"## Your assignment: {task_id}",
                "The task is below in full; there's no need to run `task.sh show`.",
                _task_block(task_id, fm, card_contents, entries, task_data.get("filepath"))]

    sm = fm.get("source_meeting")
    if sm:
        resolved = resolve_source_meeting(sm)
        if resolved:
            sections.append("### Source meeting\n"
                            f"`{resolved}`: the meeting this task came from. Read it "
                            "before starting; it holds the context the description leaves out.")
        else:
            sections.append("### Source meeting\n"
                            f"The task names `{sm}`, but no transcript by that name was "
                            "found under the meetings folder. Search for it (qmd or by "
                            "date and title) before treating it as missing.")

    if fm.get("agent_status") == "queued":
        sections.append("### Resuming\nYou asked the operator a question on an earlier "
                        "run and they answered; the exchange is at the end of the "
                        "activity log. Continue from there.")
    if rerun:
        sections.append(build_rerun_block(fm, entries, previous_output, deliverable=deliverable))
    sections.append(_output_section(task_id, fm, worker, previous_output, rerun))
    sections.append(_lifecycle_section(task_id, worker))
    sections.append(_shared_notes(task_id, fm, card_contents, worker))
    return "\n\n".join(s for s in sections if s)


def build_prompt_for_worker(task_id, worker, rerun=False):
    """Build the dispatch prompt from a worker definition.

    The template text comes from LangFuse when configured, else the worker's
    inline body, else the minimal fallback body; the placeholders documented
    above are then filled from the task on disk.
    """
    skills_catalog = build_skills_catalog_filtered(worker.get("skills", []), task_id=task_id)
    try:
        task_data = task_lib.read_task(task_id)
    except Exception as e:
        log(f"WARN: could not read task for prompt ({e})", task_id=task_id)
        task_data = {}
    entries = task_lib.parse_activity_log(_split_body(task_data.get("body"))[1])
    fm = task_data.get("frontmatter") or {}
    rerun_block = (build_rerun_block(fm, entries, _previous_output(fm, entries),
                                     deliverable=worker.get("deliverable") or "file") + "\n\n"
                   if rerun else "")

    # Try LangFuse prompt management (get latest version text)
    prompt_text = None
    try:
        from langfuse_client import fetch_prompt
        lf_prompt = fetch_prompt(worker.get("langfuse_prompt", ""), label="production")
        if lf_prompt is not None:
            prompt_text = lf_prompt.prompt
            if not isinstance(prompt_text, str):
                prompt_text = str(prompt_text) if prompt_text else None
    except Exception:
        pass

    # Use LangFuse text if available, otherwise worker's inline body
    if prompt_text is None:
        prompt_text = worker.get("prompt_body") or ""

    if not prompt_text:
        prompt_text = _FALLBACK_PROMPT_BODY

    if not skills_catalog:
        prompt_text = drop_skills_section(prompt_text)

    # Template placeholders first, then the data-bearing blocks, so text inside
    # a task (which may contain braces) is never itself substituted.
    prompt = prompt_text.replace("{task_id}", task_id) \
                        .replace("{skills_catalog}", skills_catalog)
    if "{house_style}" in prompt:
        prompt = prompt.replace("{house_style}", load_house_style())
    prompt = prompt.replace("{rerun_block}", rerun_block)
    if "{assignment}" in prompt:
        prompt = prompt.replace("{assignment}",
                                build_assignment(task_id, worker, rerun=rerun, task_data=task_data))
    return prompt


# ─── Task Dispatch ────────────────────────────────────────────────────────────

def _kill_process_group(proc):
    """Terminate the child's process group, escalate if it doesn't exit.

    The first (graceful) signal goes through the cross-platform seam
    (SIGTERM on POSIX, terminate() on Windows). On POSIX we keep the
    reap + SIGKILL escalation exactly as before so macOS behavior does
    not regress; on Windows there is no group-SIGKILL equivalent, so a
    second seam call (terminate) is the best-effort escalation.
    """
    platform_lib.kill_process_group(proc)
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        if platform_lib.os_kind() == "windows":
            platform_lib.kill_process_group(proc)
        else:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except OSError:
                pass
        proc.wait()


def _resolve_task_model(task, worker):
    """Resolve the --model for a dispatch from the worker's tier + posture, with
    a per-task override (task frontmatter 'model' wins over 'tier')."""
    override = task.get("model") or task.get("tier")
    tier = (worker or {}).get("tier")
    return profile_lib.resolve_model(tier, task_override=override)


def build_claude_cmd(prompt, model, tools_str, max_turns, session_id=None):
    """Build the `claude` argv + the session id it will use.

    The prompt MUST stay the first positional arg: --allowedTools is variadic
    and would otherwise swallow a trailing prompt (verified in the CLI spike).
    """
    cmd, sid, _h = harness_lib.build_background_cmd(
        prompt, model, tools_str, max_turns, session_id
    )
    return cmd, sid


def _persist_session_id(task_id, claude_session_id):
    """Best-effort: record the resumable session id on the task frontmatter.

    Persisting the session id is a nice-to-have for a future chat panel. It must
    NEVER destabilize dispatch — task_lib.update_task can raise FileNotFoundError
    or other I/O errors, so swallow everything and just log a warning.
    """
    try:
        task_lib.update_task(task_id, {
            "claude_session_id": claude_session_id,
            "session_origin": "background_agent",
        })
    except Exception:
        log(f"WARN: could not persist session id for {task_id}", task_id=task_id)


# agent_status values that mean "not started yet": never run (None), reset for a
# rerun or revision (""), or resumed after the operator answered ("queued").
_STARTABLE_AGENT_STATUSES = (None, "", "queued")


def _mark_running(task_id):
    """Best-effort: mark the task started once the worker has launched.

    This is what `agent:start` does (status in-progress, agent_status running,
    agent_started, the "Agent starting work" log line), done by dispatch so the
    worker prompt doesn't spend a turn on it. Without it the dispatch-sweep
    (empty agent_status after 90s) and the queue scan (status open, or blocked +
    queued) re-dispatch a slow worker. Only touches a not-yet-started status, so
    a terminal or already-running task is left alone. Never raises (same
    contract as _persist_session_id).
    """
    try:
        fm = task_lib.read_task(task_id)["frontmatter"]
        if fm.get("agent_status") in _STARTABLE_AGENT_STATUSES:
            task_lib.update_task(task_id, {
                "status": "in-progress",
                "agent_status": "running",
                "agent_started": task_lib._now_iso(),
            }, comment="Agent starting work on this task.", actor="agent")
    except Exception:
        log(f"WARN: could not mark {task_id} running", task_id=task_id)


def _minutes(seconds):
    m = round(seconds / 60)
    return f"{m} minute" if m == 1 else f"{m} minutes"


def _resolved_format(task_fm, worker):
    """The task's output format ('html' or 'md').

    A task with no declared format whose existing output is already an .html
    page (e.g. a rerun) is treated as html, ahead of any worker default."""
    task_fm = task_fm if isinstance(task_fm, dict) else {}
    if (not task_fm.get("output_format")
            and html_artifact_lib.is_html_path(task_fm.get("agent_output"))):
        task_fm = {**task_fm, "output_format": "html"}
    return html_artifact_lib.resolve_output_format(task_fm, worker)


def apply_output_format(prompt, task_fm, worker):
    """Append the HTML contract pointer when the task resolves to html."""
    if _resolved_format(task_fm, worker) == "html":
        return prompt + html_artifact_lib.dispatch_block()
    return prompt


def _task_frontmatter(task):
    """Full on-disk frontmatter for a task; the dispatch dict is only a projection."""
    try:
        fm = task_lib.read_task(task.get("id"))["frontmatter"]
        if isinstance(fm, dict):
            return {**task, **fm}
    except Exception as e:
        log(f"WARN: could not read frontmatter for output_format ({e}); using dispatch dict",
            task_id=task.get("id"))
    return task


def dispatch_task(task, dry_run=False, rerun=False, workers=None):
    """Invoke claude in interactive mode for a single task.

    Uses interactive mode (not -p) to get full cloud MCP access (Pendo, Jira,
    Microsoft 365, etc.). Wraps in `script` to provide a pseudo-TTY since
    interactive mode requires a terminal.

    Returns a dict with keys: task_id, success, output, error.
    """
    task_id = task.get("id", "UNKNOWN")
    title = task.get("title", "(no title)")
    priority = task.get("priority", "medium")

    # ─── Worker matching ─────────────────────────────────────────────
    worker = None
    if workers:
        worker, score, reasons = match_worker(task, workers)
        log(f"Matched worker: {worker['name']} (score={score}, reasons={reasons})", task_id=task_id)

    model = _resolve_task_model(task, worker)

    if dry_run:
        worker_name = worker["name"] if worker else "default"
        log(f"DRY-RUN: Would dispatch {task_id} [{priority}] — {title} [worker={worker_name} model={model}]", task_id=task_id)
        return {"task_id": task_id, "success": True, "output": "(dry run)", "error": None}

    log(f"Dispatching{' (rerun)' if rerun else ''}: {task_id} [{priority}] — {title}", task_id=task_id)

    # ─── LangFuse tracing: worker-match ──────────────────────────────
    match_trace = None
    exec_trace = None
    rerun_label = " (rerun)" if rerun else ""
    try:
        from langfuse_client import create_trace, end_trace, flush as lf_flush
        if worker:
            match_trace = create_trace(
                name=f"worker-match{rerun_label}",
                session_id=task_id,
                metadata={
                    "task_title": title,
                    "task_domain": task.get("domain"),
                    "task_type": task.get("task_type"),
                    "allowed_tools": worker.get("allowed_tools", []),
                },
                tags=[f"worker:{worker['name']}", f"domain:{task.get('domain', 'none')}"],
                input_data={"title": title, "domain": task.get("domain"), "task_type": task.get("task_type")},
                output_data={"worker": worker["name"], "score": score, "reasons": reasons},
            )
    except Exception:
        pass

    # ─── Build prompt and tool list from worker ──────────────────────
    # One prompt path: no matched worker means the synthetic default worker.
    prompt_worker = worker or _FALLBACK_DEFAULT_WORKER
    prompt = apply_output_format(
        build_prompt_for_worker(task_id, prompt_worker, rerun=rerun),
        _task_frontmatter(task), worker)
    tools_str = ",".join(prompt_worker.get("allowed_tools", []))
    max_turns = str(prompt_worker.get("max_turns", 30))

    log(f"Model: {model}", task_id=task_id)

    output_file = os.path.join(LOG_DIR, f"dispatch-{task_id}.log")

    # ─── LangFuse tracing: worker-execution (start) ─────────────────
    try:
        from langfuse_client import create_trace
        worker_name = worker["name"] if worker else "default"
        exec_trace = create_trace(
            name=f"worker-execution ({worker_name}){rerun_label}",
            session_id=task_id,
            metadata={"worker": worker_name, "rerun": rerun, "priority": priority, "model": model},
            tags=[f"worker:{worker_name}", f"priority:{priority}"],
            input_data={"worker": worker_name, "tools": tools_str, "max_turns": max_turns, "prompt_length": len(prompt), "model": model},
        )
    except Exception:
        pass

    # Interactive mode (no -p) gets cloud MCPs (Pendo, Jira, M365, etc.)
    # Use `script` to provide a pseudo-TTY for the interactive TUI
    claude_cmd, claude_session_id = build_claude_cmd(prompt, model, tools_str, max_turns)
    harness_name = profile_lib.harness()
    claude_cmd[0] = platform_lib.resolve_harness_binary(harness_name)

    if harness_name == "codex" or platform_lib.os_kind() == "windows":
        # Codex uses non-interactive exec (no pty needed); Windows lacks `script`.
        # In both cases run directly and tee stdout to the output file.
        cmd = claude_cmd
        stdout_target = open(output_file, "wb")
    else:
        cmd = ["script", "-q", output_file] + claude_cmd
        stdout_target = subprocess.DEVNULL

    env = platform_lib.headless_harness_env(harness_name)

    try:
        proc = subprocess.Popen(
            cmd,
            # Never inherit stdin: when the dispatcher is started from a process
            # whose stdin is a socket (a judge-triggered rerun launched from a
            # worker's shell), `script` fails at once with "tcgetattr/ioctl:
            # Operation not supported on socket" and the task is marked failed.
            stdin=subprocess.DEVNULL,
            stdout=stdout_target,
            stderr=subprocess.DEVNULL,
            cwd=PM_OS_DIR,
            env=env,
            **platform_lib.process_group_kwargs(),
        )
    except FileNotFoundError:
        log("ERROR: 'claude' (or 'script' on POSIX) not found in PATH", task_id=task_id)
        return {"task_id": task_id, "success": False, "output": None, "error": "claude not found"}

    # best-effort: persist resumable session id; never let this break dispatch.
    # The worker is already running (Popen succeeded) — a persistence failure
    # must not orphan the live process or crash the dispatch loop.
    _persist_session_id(task_id, claude_session_id)
    # Mark running now so the dispatch-sweep can't re-dispatch a slow worker.
    _mark_running(task_id)

    # Poll: wait for process exit OR agent to report completion via task file.
    # The claude interactive process often hangs after the agent finishes, so we
    # detect completion by reading the task's agent_status and kill the process.
    TIMEOUT = worker.get("timeout", 600) if worker else 600
    POLL_INTERVAL = 5    # check task file every 5s
    POLL_DELAY = 30      # give agent time to start before polling
    TERMINAL_STATUSES = ("complete", "failed", "needs-human")

    start = time.monotonic()
    agent_done = False
    retcode = None

    while True:
        retcode = proc.poll()
        if retcode is not None:
            break  # process exited naturally

        elapsed = time.monotonic() - start

        # Hard timeout
        if elapsed >= TIMEOUT:
            log(f"TIMEOUT: Task exceeded {_minutes(TIMEOUT)} limit", task_id=task_id)
            _kill_process_group(proc)
            break

        # Poll task file after initial delay
        if elapsed >= POLL_DELAY:
            try:
                task_data = task_lib.read_task(task_id)
                agent_status = task_data["frontmatter"].get("agent_status")
                if agent_status in TERMINAL_STATUSES:
                    log(f"Agent reported '{agent_status}' — terminating process",
                        task_id=task_id)
                    agent_done = True
                    _kill_process_group(proc)
                    break
            except Exception:
                pass

        time.sleep(POLL_INTERVAL)

    # Windows: close our inherited write handle now that the process is done, so
    # the read-back below sees a complete, flushed file. (POSIX used the `script`
    # pty + DEVNULL — there's no handle of ours to close.)
    if stdout_target is not subprocess.DEVNULL:
        try:
            stdout_target.close()
        except OSError:
            pass

    # Read output from the script log file
    task_output = None
    try:
        with open(output_file, "r", encoding="utf-8", errors="replace") as f:
            task_output = f.read()[-2000:]
    except OSError:
        pass

    elapsed = time.monotonic() - start

    # Helper: end the execution trace with result
    def _finish_exec_trace(success, error=None):
        if exec_trace is None:
            return
        try:
            from langfuse_client import end_trace, flush as lf_flush
            end_trace(exec_trace,
                output={"success": success, "error": error, "duration_seconds": round(elapsed, 1)},
                level="ERROR" if not success else "DEFAULT",
            )
            lf_flush()
        except Exception:
            pass

    # Determine result
    if agent_done:
        log("Completed (agent self-reported)", task_id=task_id)
        _finish_exec_trace(True)
        return {"task_id": task_id, "success": True, "output": task_output, "error": None}

    if retcode is not None and retcode == 0:
        log("Completed successfully", task_id=task_id)
        _finish_exec_trace(True)
        return {"task_id": task_id, "success": True, "output": task_output, "error": None}

    # Timeout or non-zero exit — check if agent already completed before marking failed
    try:
        task_data = task_lib.read_task(task_id)
        current_status = task_data["frontmatter"].get("agent_status")
        if current_status in ("complete", "needs-human"):
            log(f"Agent already '{current_status}' — not marking failed", task_id=task_id)
            _finish_exec_trace(True)
            return {"task_id": task_id, "success": True, "output": task_output, "error": None}
    except Exception:
        pass

    # Genuinely failed or timed-out
    error_msg = (
        f"Dispatch timeout: exceeded {_minutes(TIMEOUT)} limit"
        if retcode is None
        else f"exit code {retcode}"
    )
    try:
        subprocess.run(
            [sys.executable, TASK_CLI, "agent:fail", task_id, "--error", error_msg],
            cwd=PM_OS_DIR,
            timeout=10,
        )
    except Exception:
        pass
    log(f"Failed: {error_msg}", task_id=task_id)
    _finish_exec_trace(False, error=error_msg)
    return {"task_id": task_id, "success": False, "output": task_output, "error": error_msg}


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        prog="task_dispatch",
        description="PM-OS headless task dispatcher — invokes Claude Code for agent queue tasks.",
    )
    parser.add_argument(
        "--task",
        metavar="TASK-NNNN",
        default=None,
        help="Process only this specific task (skip queue scan)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be dispatched without invoking Claude Code",
    )
    parser.add_argument(
        "--rerun",
        action="store_true",
        help="Indicate this is a rerun — agent will prioritize activity log feedback",
    )
    args = parser.parse_args()

    if args.task:
        # Single-task mode: no lock needed — each dispatch is independent
        # and runs its own claude process.
        log("Dispatcher started (single-task)" + (" (dry-run)" if args.dry_run else ""))
        workers = load_workers()
        log(f"Loaded {len(workers)} worker(s): {', '.join(w['name'] for w in workers)}")

        task_id = args.task.upper()
        log(f"Single-task mode: {task_id}", task_id=task_id)
        try:
            task_data = task_lib.read_task(task_id)
            fm = task_data.get("frontmatter", {})
            if fm.get("card_type") in HUMAN_INTERACTIVE_CARDS:
                log(f"Skipping {task_id}: card_type '{fm.get('card_type')}' is human-interactive", task_id=task_id)
                sys.exit(0)
            task = {
                "id": task_id,
                "title": fm.get("title", "(single dispatch)"),
                "priority": fm.get("priority", "medium"),
                "domain": fm.get("domain"),
                "task_type": fm.get("task_type"),
                "model": fm.get("model"),
                "tier": fm.get("tier"),
            }
        except Exception:
            task = {"id": task_id, "title": "(single dispatch)", "priority": "medium"}
        result = dispatch_task(task, dry_run=args.dry_run, rerun=args.rerun, workers=workers)
        log(f"Dispatcher finished: {'succeeded' if result['success'] else 'failed'}")
    else:
        # Queue-scan mode: lock prevents two scanners from double-dispatching.
        lock_fd = acquire_lock()
        if lock_fd is None:
            log("Another dispatcher is already running. Exiting.")
            sys.exit(0)

        try:
            log("Dispatcher started (queue-scan)" + (" (dry-run)" if args.dry_run else ""))
            workers = load_workers()
            log(f"Loaded {len(workers)} worker(s): {', '.join(w['name'] for w in workers)}")

            tasks = get_actionable_tasks()
            if not tasks:
                log("No actionable tasks found in agent queue.")
                return

            log(f"Found {len(tasks)} actionable task(s)")

            results = []
            for task in tasks:
                result = dispatch_task(task, dry_run=args.dry_run, workers=workers)
                results.append(result)

            succeeded = sum(1 for r in results if r["success"])
            failed = sum(1 for r in results if not r["success"])
            log(f"Dispatcher finished: {succeeded} succeeded, {failed} failed, {len(results)} total")

        finally:
            release_lock(lock_fd)


if __name__ == "__main__":
    main()
