#!/usr/bin/env python3
"""
judge.py — PM-OS shadow judge v1 (observe-only).

Scores a completed agent task's output artifact and writes the verdict back to
the task plus a LangFuse score on the task's worker-execution trace. This is the
"shadow" phase from UX_VISION.md: the judge observes and records, it does NOT yet
route attention, reorder Review, or gate anything. It exists to build the
judge↔human agreement dataset before the system trusts it to triage.

The judge grades the output against the ASK: did the reader get what they asked
for, at the size they asked for. A wrong premise (a guessed-at input, a different
question answered, claims the sources do not support) dominates. The verdict is:

    score       1-10, the quality bar enforce_lib compares to revision_bar
    dimensions  per-kind breakdown (document: premise / accuracy / fit / clarity)
    outcome     "pass" | "revise" | "ask"  (None for a legacy rubric without it)
    fixes       short, specific fixes; the ONLY text sent back to the worker on a rerun
    question    for outcome "ask": what the operator must supply (park, never rerun)
    why         a short note for the operator (board hover, Quality tab, eval digest)

When scripts/prompts/house-style.md exists, it is included in the judging prompt
as the output standard the worker was given.

Model: Claude headless (Opus), like the rest of the dispatch system. No MCP — the
judge reads the task + artifact locally and emits structured JSON.

Usage:
    python3 scripts/judge.py --task TASK-NNNN

Spawned detached by task_cli.cmd_agent_complete after an agent reports done with
an --output artifact. Designed to be strictly additive: every failure path logs
and exits 0, never raising into the caller and never blocking completion.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PM_OS_DIR = os.path.dirname(SCRIPT_DIR)
LOG_DIR = os.path.join(PM_OS_DIR, "logs")
ENV_FILE = os.path.join(PM_OS_DIR, ".env.langfuse")
# voice now comes from profile/voice/* via profile_lib.voice_text()

sys.path.insert(0, SCRIPT_DIR)
import harness_lib  # noqa: E402
import html_artifact_lib  # noqa: E402
import platform_lib  # noqa: E402
import profile_lib  # noqa: E402
import task_lib  # noqa: E402

JUDGE_MODEL = profile_lib.model("judge", default="opus")
ARTIFACT_CHAR_LIMIT = 16000
LOG_TAIL_CHAR_LIMIT = 3000
CLAUDE_TIMEOUT = 240  # seconds

# ── Rubrics ─────────────────────────────────────────────────────────────────
# One rubric per deliverable FORM, so the judge grades the meat of the ask by the
# standard that fits it: a document by document standards, a message by message
# standards, a meeting by meeting standards. Each is the inline fallback for a
# LangFuse prompt of the matching name (registered in scripts/langfuse_setup.py);
# judge.py prefers the LangFuse version and falls back to these when it's down.
#
# Every rubric judges the output against the ASK (did the reader get what they
# asked for, at the size they asked for), treats a wrong premise as the thing
# that matters most, and ends with the same verdict contract (_VERDICT_CONTRACT):
# an outcome (pass / revise / ask), a short list of fixes for a rerun, a question
# for the operator when an input is missing, and a short note for the operator.
#
# Bump RUBRIC_VERSION whenever the inline rubric text changes, so scores from
# different rubric generations can be told apart (judge_rubric_version).

RUBRIC_VERSION = "v2"

_VERDICT_CONTRACT = """How to reach a verdict

Pick one outcome.

"pass" means the output gives the reader what they asked for. It can still have things you would \
polish; mention those in "why" for the operator, and leave "fixes" empty. Most competent work is a pass.

"revise" means something makes the output wrong or unfit for the ask, and another attempt by the \
agent with the same inputs would fix it: it answers a different question, states things the sources do \
not support, is the wrong size or shape for the request, or breaks the house style in a way the reader \
would notice. Put each fix in "fixes" as one short instruction that names the place in the output and \
what to change. One to three fixes is typical. The agent will act on every fix literally, so do not list \
praise, polish, or anything the request and house style do not call for.

"ask" means the real problem is an input only the operator can supply: the agent could not find \
something the request names, the request is ambiguous in a way that changes the answer, or there is a \
decision that belongs to the operator. A rerun would only guess again, so the work goes back to the \
operator instead. Put the one question you would ask them in "question", phrased so they can answer \
it in a line.

Then give an overall score from 1 to 10 for whether the operator can use this as-is for what they \
asked. It is a judgment, not an average of the dimensions. Calibration: 9-10 use as-is; 7-8 small edits \
the operator could make in a minute; 5-6 the right idea with a real problem; 3-4 a wrong premise or \
significant rework; 1-2 off target or empty. A pass normally scores 7 or above; revise and ask \
normally score below 7.

"why" is a note to the operator, two to four plain sentences: lead with the thing that most affects \
whether they can use it, then anything worth a glance. No praise for its own sake, no superlatives.

Return a single JSON object and nothing else, with no prose or markdown fences around it:
{"score": <1-10 int>, "dimensions": {%s}, "outcome": "pass" | "revise" | "ask", \
"fixes": [<short fix>, ...], "question": "<question for the operator, or empty>", "why": "<note>"}"""


def _contract(dims):
    return _VERDICT_CONTRACT % ", ".join(f'"{d}": <1-10>' for d in dims)


_HOUSE_STYLE_NOTE = """If a HOUSE STYLE section appears below, it is the output standard the agent was \
given. Hold the work to it, and do not ask for anything it rules out."""


DEFAULT_RUBRIC_DOCUMENT = """You are reviewing work a background agent did for the operator, a product \
manager. The operator gave the agent a request, often a sentence typed in passing; the agent gathered \
what it could from the operator's files, meeting transcripts and tools, wrote a document, and left a \
note on the task card. Before the operator spends time on it, you read the request, the card, and the \
document, and decide whether this is what they asked for.

Judge the document against the request, not against an ideal document. Start by working out what the \
operator wanted: the question they need answered or the thing they need to hold, who will read it, and \
how much of it they want. Words like "quick", "short", "summary", "tighten", or "so I can share it" \
mean a short output is the correct one, and extra sections, headings, methodology, or caveats are \
defects rather than diligence. A PRD or an analysis meant to drive a decision can earn more length, \
but only as much as the decision needs.

The most valuable thing you can catch is a wrong premise. The request names an input (a list, a doc, \
a meeting) that the agent could not find, and it substituted something else and carried on. Or it \
answered a neighbouring question instead of the one asked. Or the document states things the sources \
do not support. The agent's note on the card and the execution trace often reveal this. When the \
agent says it could not find something the request names and worked from a stand-in, treat that as a \
wrong premise unless the card or the sources show the stand-in is the same thing; a plausible guess is \
still a guess, and candour about it does not make the output right. The remedy is to ask the operator, \
not to polish the guess, so the outcome is ask. A well-made document built on a guess is not a good \
result, so a wrong premise keeps the score at 4 or below however clean the rest is.

On sources: the operator wants work that is accurate and can be traced, with a body that reads clean. \
A compact source list at the end of the document, or the agent's comment on the card, is enough \
traceability. Mark down claims that are unsupported, overstated, or invented. Do not mark a document \
down for lacking inline citations, quotes, or a methodology section, and never ask for them in the \
body. Provenance narration in the body ("per the transcript from last Tuesday", inline source tags, a \
how-I-made-this section nobody asked for) is clutter the reader has to skip, and counts against clarity.

Score four dimensions from 1 to 10:
- premise: it answers the question asked, from the inputs the request names, without guessed substitutes.
- accuracy: what it states holds up against the sources; nothing invented or overstated.
- fit: size, shape and depth match the request and the person who will read it.
- clarity: it leads with the answer and the body reads clean enough to use or share as-is.

""" + _HOUSE_STYLE_NOTE + "\n\n" + _contract(["premise", "accuracy", "fit", "clarity"])


DEFAULT_RUBRIC_MESSAGE = """You are reviewing a message a background agent drafted for the operator, a \
product manager, to send. The card holds one message for one channel (Teams, email, or Slack); that is \
the intended shape, so judge it against the channel it was written for and do not ask for a version in \
another channel. The question is whether the operator could send it with at most a glance.

A VOICE GUIDE appears below the task. It is the standard for how the operator sounds and how they \
write on each channel, so judge voice and format against it rather than against generic good writing. \
Teams messages are tight and low-ceremony; email has a subject, a greeting, a close, and short \
paragraphs. A message is not a document: it needs no citations, sources, or quotes.

The most valuable thing you can catch is a wrong premise: the wrong recipient, a request the task did \
not ask for, or facts in the message (dates, numbers, commitments, what someone said) that the task \
and its sources do not support. A smooth message that says something untrue is worse than a clumsy \
one that is right. If the agent had to guess at something only the operator knows, the outcome is ask.

Score four dimensions from 1 to 10:
- voice: sounds like the operator on this channel, per the voice guide.
- format: fits the channel's conventions, and the channel fits the ask (a quick internal nudge suits \
Teams; a formal record or an external recipient suits email).
- fulfils_ask: makes the request the task asked for, to the right person, with facts that hold up.
- clarity: self-contained and sendable, with the ask easy to find and no placeholders or loose ends.

""" + _HOUSE_STYLE_NOTE + "\n\n" + _contract(["voice", "format", "fulfils_ask", "clarity"])


DEFAULT_RUBRIC_MEETING = """You are reviewing a meeting a background agent proposed or booked for the \
operator, a product manager, acting as the chief of staff who decides whether it reaches the operator \
as-is. You get the meeting's details (attendees, title, description, duration, recurrence) and either \
proposed time slots the operator has not yet chosen from, or a confirmed booking. Judge the setup \
against the original request.

The most valuable thing you can catch is a wrong premise: the wrong people, the wrong purpose, or an \
attendee the agent could not identify and guessed at. If the request names someone the agent could \
not resolve, the outcome is ask, not a rerun.

Score four dimensions from 1 to 10:
- necessity: does this need a synchronous meeting, or would a message or shared doc do? If the \
request asks for a meeting, give full credit.
- invitees: the attendees match who the request names or clearly implies, with no one wrongly added \
or left out.
- details: the title, agenda, duration and recurrence reflect the purpose. An agenda should be specific \
enough to be useful and no longer than the meeting needs.
- timing: the proposed or chosen times suit this kind of meeting and respect the operator's stated \
calendar preferences noted in the slot annotations.

""" + _contract(["necessity", "invitees", "details", "timing"])


DEFAULT_RUBRIC_TICKET = """You are reviewing a ticket a background agent drafted for the operator, a \
product manager, to file in the team's issue tracker. Judge only the drafted ticket, against the request \
that produced it. The question is whether an engineer could pick it up and start without a follow-up \
question, and whether the operator could file it as-is.

Size the ticket to the issue. A small bug needs a summary, what happens, and what should happen; a \
feature needs enough description and acceptance criteria to build from. Padding a small ticket with \
background sections is a defect, not thoroughness. A ticket needs no citations or sources.

The most valuable thing you can catch is a wrong premise: the ticket describes a different problem \
from the one asked, bundles several issues together, or states behaviour, numbers or customer impact \
the request and its sources do not support. If the agent had to guess at something only the operator \
knows (which component, which customer, what the expected behaviour is), the outcome is ask.

Score four dimensions from 1 to 10:
- completeness: a clear summary and enough description to act on, with acceptance criteria or repro \
steps where the issue calls for them.
- clarity: unambiguous and scoped to one issue.
- actionability: an engineer could start without coming back with a question.
- format: the right issue type and fields for the tracker, with no placeholders or TBDs left in.

""" + _HOUSE_STYLE_NOTE + "\n\n" + _contract(["completeness", "clarity", "actionability", "format"])


# deliverable kind → (LangFuse prompt name, inline fallback)
RUBRICS = {
    "document": ("judge-rubric-document", DEFAULT_RUBRIC_DOCUMENT),
    "message": ("judge-rubric-message", DEFAULT_RUBRIC_MESSAGE),
    "meeting": ("judge-rubric-meeting", DEFAULT_RUBRIC_MEETING),
    "ticket": ("judge-rubric-ticket", DEFAULT_RUBRIC_TICKET),
}

DIMENSIONS_BY_KIND = {
    "document": ["premise", "accuracy", "fit", "clarity"],
    "message": ["voice", "format", "fulfils_ask", "clarity"],
    "meeting": ["necessity", "invitees", "details", "timing"],
    "ticket": ["completeness", "clarity", "actionability", "format"],
}

# The verdict outcomes enforce_lib routes on. A verdict with no outcome (an older
# LangFuse-overridden rubric that predates the contract) parses to outcome None.
OUTCOMES = ("pass", "revise", "ask")
_OUTCOME_ALIASES = {"ask_operator": "ask", "needs_input": "ask", "question": "ask",
                    "revision": "revise", "ok": "pass"}
MAX_FIXES = 5

# Engine-level output standard dispatch gives workers; the judge holds work to the
# same standard. Optional: absent file → the judge runs without it.
HOUSE_STYLE_PATH = os.path.join(SCRIPT_DIR, "prompts", "house-style.md")
HOUSE_STYLE_CHAR_LIMIT = 6000
# The meeting rubric judges structured fields, not prose, so it skips house style.
HOUSE_STYLE_KINDS = ("document", "message", "ticket")

# Back-compat alias (langfuse_setup imported DEFAULT_RUBRIC for the v1 prompt).
DEFAULT_RUBRIC = DEFAULT_RUBRIC_DOCUMENT

# Minimal inline fallback if the voice file and LangFuse are both unavailable.
DEFAULT_VOICE = (
    "Operator voice: direct, plain, warm but efficient. No em dashes. Lead with the ask. "
    "Teams = tight, low caps, minimal greeting/sign-off. Email = subject + greeting + close, "
    "1-3 sentence paragraphs, ask up front."
)


# ── Helpers ─────────────────────────────────────────────────────────────────

def log(msg):
    ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
    print(f"[judge {ts}] {msg}", file=sys.stderr, flush=True)


def load_env():
    """Load .env.langfuse into os.environ (export KEY=VALUE or KEY=VALUE)."""
    if not os.path.exists(ENV_FILE):
        return
    with open(ENV_FILE) as f:
        for line in f:
            line = line.strip()
            if line.startswith("#") or "=" not in line:
                continue
            line = line[len("export "):] if line.startswith("export ") else line
            key, _, val = line.partition("=")
            os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def read_artifact(output_path):
    """Read the output artifact relative to PM_OS_DIR. Returns (text, abspath)."""
    if not output_path:
        return None, None
    candidate = output_path if os.path.isabs(output_path) else os.path.join(PM_OS_DIR, output_path)
    if not os.path.isfile(candidate):
        return None, candidate
    try:
        with open(candidate, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return None, candidate
    if html_artifact_lib.is_html_path(candidate):
        # Pages are mostly CSS; judge the visible text, not the markup.
        text = html_artifact_lib.html_to_text(text)
    if len(text) > ARTIFACT_CHAR_LIMIT:
        text = text[:ARTIFACT_CHAR_LIMIT] + "\n…[truncated]"
    return text, candidate


def read_log_tail(task_id):
    """Read the tail of the dispatch log as the available execution 'trace'."""
    path = os.path.join(LOG_DIR, f"dispatch-{task_id}.log")
    if not os.path.isfile(path):
        return ""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()[-LOG_TAIL_CHAR_LIMIT:]
    except OSError:
        return ""


def fetch_rubric(kind):
    """Return (rubric_text, version_label) for a deliverable kind.

    Prefer the LangFuse prompt for that kind; for documents also try the legacy
    `judge-rubric` name; fall back to the inline default.
    """
    name, default = RUBRICS[kind]
    candidates = [name] + (["judge-rubric"] if kind == "document" else [])
    try:
        from langfuse_client import fetch_prompt
        for nm in candidates:
            p = fetch_prompt(nm)
            if p is not None:
                text = p.prompt if hasattr(p, "prompt") else None
                version = getattr(p, "version", None)
                if text:
                    return text, f"langfuse:{nm}:v{version}" if version else f"langfuse:{nm}"
    except Exception as e:
        log(f"rubric fetch from LangFuse failed ({e}); using inline default")
    return default, f"inline:{kind}:{RUBRIC_VERSION}"


def load_house_style(path=None):
    """Return the engine house-style text, or None when the file is absent/empty.

    It is the output standard dispatch gives workers; the judge holds work to the
    same standard so it never asks for something the worker was told not to do."""
    path = path or HOUSE_STYLE_PATH
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read().strip()
    except OSError:
        return None
    if not text:
        return None
    if len(text) > HOUSE_STYLE_CHAR_LIMIT:
        text = text[:HOUSE_STYLE_CHAR_LIMIT] + "\n…[truncated]"
    return text


def fetch_voice():
    """Return (voice_text, source_label) for the operator's voice guide.

    Prefer the LangFuse prompt (`judge-voice`); fall back to the on-disk voice
    cards resolved via profile_lib; final fallback is a minimal inline default.
    """
    try:
        from langfuse_client import fetch_prompt
        p = fetch_prompt("judge-voice")
        if p is not None:
            text = p.prompt if hasattr(p, "prompt") else None
            version = getattr(p, "version", None)
            if text:
                return text, f"langfuse:judge-voice:v{version}" if version else "langfuse:judge-voice"
    except Exception as e:
        log(f"voice fetch from LangFuse failed ({e}); falling back to file")
    voice = profile_lib.voice_text()
    if voice:
        return voice, "profile:voice"
    return DEFAULT_VOICE, "inline"


def detect_kind(fm):
    """Classify the deliverable form. Returns 'meeting' | 'message' | 'document' | 'ticket' | None.

    None means there is no single deliverable to grade (skip) — e.g. an action
    that left only a prose note with nothing concrete to evaluate.
    """
    task_type = fm.get("task_type")
    if task_type == "publish-ticket":
        return "ticket"
    if task_type == "schedule-meeting":
        if fm.get("meeting_attendees") or fm.get("meeting_title") or fm.get("meeting_selected_slot"):
            return "meeting"
        return None  # agent hasn't produced any proposal yet
    if task_type == "send-message":
        # A send-message card the scheduler worked (meeting fields, no drafted
        # body) is a meeting proposal; grading the task body as the "message"
        # scores the card itself.
        has_body = bool((fm.get("message_body") or "").strip())
        if not has_body and (fm.get("meeting_attendees") or fm.get("meeting_selected_slot")):
            return "meeting"
        return "message"
    # Default: a document deliverable iff agent_output points to a readable file.
    artifact, _ = read_artifact(fm.get("agent_output"))
    if artifact is not None:
        return "document"
    return None


def _as_list(value):
    """Frontmatter list fields sometimes arrive as one bare/comma-separated string;
    joining that directly would split it into single characters."""
    if isinstance(value, str):
        return [v.strip() for v in value.split(",") if v.strip()]
    return list(value or [])


def _meeting_activity_line(body):
    """Pull the 'Calendar event created...' line from the activity log, if present."""
    for line in body.splitlines():
        if "calendar event created" in line.lower():
            return line.strip()
    return ""


def _extract_proposed_slots(body):
    """Extract proposed time-slot descriptions from the task body."""
    slots = []
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("**Option"):
            slots.append(stripped)
    return "\n".join(slots) if slots else ""


def gather_evidence(kind, fm, body, task_id):
    """Return (evidence_text, log_note) for the deliverable, or (None, reason) to skip."""
    if kind == "document":
        artifact, abspath = read_artifact(fm.get("agent_output"))
        if artifact is None:
            return None, f"document not readable at {abspath}"
        return artifact, f"document {len(artifact)} chars"

    if kind == "message":
        msg = fm.get("message_body")
        if msg and msg.strip():
            return msg.strip(), f"message_body {len(msg.strip())} chars"
        artifact, _ = read_artifact(fm.get("agent_output"))
        if artifact:
            return artifact, f"message {len(artifact)} chars"
        if body.strip():
            return body.strip(), "message from task body"
        return None, "no message text found"

    if kind == "meeting":
        selected = fm.get("meeting_selected_slot")
        fields = [
            ("Title", fm.get("meeting_title") or fm.get("title")),
            ("Attendees", ", ".join(_as_list(fm.get("meeting_attendees"))) or "(none recorded)"),
            ("Duration (min)", fm.get("meeting_duration")),
            ("Recurrence", fm.get("meeting_recurrence_pattern") or ("recurring" if fm.get("meeting_recurring") else "one-time")),
            ("Description / agenda", (fm.get("meeting_description") or "").strip() or "(none)"),
        ]
        if selected:
            fields.insert(2, ("Chosen slot", selected))
            note = "booked meeting"
        else:
            proposed = _extract_proposed_slots(body)
            if proposed:
                fields.insert(2, ("Proposed time slots (human has NOT yet chosen)", "\n" + proposed))
            note = "meeting proposal"
        block = "\n".join(f"- {k}: {v}" for k, v in fields)
        act = _meeting_activity_line(body)
        if act:
            block += f"\n- Activity log: {act}"
        return block, note

    if kind == "ticket":
        # The drafted ticket lives as a JIRA_DRAFT block in the task body.
        # Defensive local import: jira_publish isn't imported at module top.
        import jira_publish
        draft = jira_publish.parse_jira_draft(body)
        if not draft:
            return None, "no JIRA_DRAFT block found"
        labels = ", ".join(draft.get("labels") or []) or "(none)"
        fields = [
            ("Type", draft.get("type") or "(none)"),
            ("Summary", draft.get("summary") or "(none)"),
            ("Description", (draft.get("description") or "").strip() or "(none)"),
            ("Priority", draft.get("priority") or "(default)"),
            ("Labels", labels),
            ("Parent", draft.get("parent") or "(none)"),
        ]
        block = "\n".join(f"- {k}: {v}" for k, v in fields)
        return block, "ticket draft fields"

    return None, "unknown kind"


KIND_EVIDENCE_LABEL = {
    "document": "OUTPUT DOCUMENT (score this)",
    "message": "DRAFTED MESSAGE (score this)",
    "meeting": "SCHEDULED MEETING (score this)",
    "ticket": "DRAFTED TICKET (score this)",
}


def build_prompt(kind, rubric, task_fm, body, evidence, log_tail, voice=None, house_style=None):
    title = task_fm.get("title", "")
    domain = task_fm.get("domain", "—")
    task_type = task_fm.get("task_type") or "—"
    parts = [
        rubric,
        "\n\n=== TASK (the request the worker was given) ===",
        f"Title: {title}\nDomain: {domain}\nType: {task_type}",
        "\nTask card (the request, then the activity log, including any notes the worker left "
        "and any earlier judge comments, which are context rather than the standard):\n"
        + (body.strip() or "(none)"),
    ]
    # House style is the output standard the worker was given; hold work to it.
    if house_style and kind in HOUSE_STYLE_KINDS:
        parts.append("\n=== HOUSE STYLE (the output standard the worker was given) ===\n" + house_style)
    # The voice guide is the standard for the message rubric's voice/format dims.
    if kind == "message" and voice:
        parts.append("\n=== VOICE GUIDE (the standard for voice & format) ===\n" + voice)
    # The execution-trace tail helps for documents (it shows what the worker
    # searched for and could not find); meetings/messages are judged on the
    # deliverable itself, so skip the noise there.
    if log_tail and kind == "document":
        parts.append("\n=== EXECUTION TRACE (dispatch log tail — context only) ===\n" + log_tail)
    label = KIND_EVIDENCE_LABEL.get(kind, "DELIVERABLE (score this)")
    parts.append(f"\n=== {label} ===\n" + (evidence or "(missing or empty)"))
    parts.append("\n\nReturn only the JSON verdict object now.")
    return "\n".join(parts)


def run_claude(prompt):
    """Call the headless LLM judge. Returns assistant text or None."""
    cmd, harness_name = harness_lib.build_oneshot_cmd(prompt, JUDGE_MODEL)
    env = platform_lib.headless_harness_env(harness_name)
    cmd, prompt_stdin = harness_lib.stdin_prompt(cmd)
    try:
        proc = subprocess.run(
            cmd, cwd=PM_OS_DIR, env=env, capture_output=True, input=prompt_stdin, **platform_lib.text_kwargs(), timeout=CLAUDE_TIMEOUT
        )
    except FileNotFoundError:
        log("CLI not found on PATH -- skipping (completion is unaffected)")
        return None
    except subprocess.TimeoutExpired:
        log(f"CLI timed out after {CLAUDE_TIMEOUT}s")
        return None
    if proc.returncode != 0:
        log(f"CLI exited {proc.returncode}: {proc.stderr.strip()[:300]}")
        return None
    return harness_lib.unwrap_oneshot_result(proc.stdout, harness_name)


def parse_verdict(text, kind):
    """Extract and validate the verdict JSON from the model's text.

    Dimension keys are kind-specific (DIMENSIONS_BY_KIND); meeting verdicts carry none.
    """
    if not text:
        return None
    obj = None
    # Strip markdown fences if present, then try direct then greedy-brace parse.
    cleaned = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    for candidate in (cleaned, text):
        try:
            obj = json.loads(candidate)
            break
        except (json.JSONDecodeError, ValueError):
            m = re.search(r"\{.*\}", candidate, re.DOTALL)
            if m:
                try:
                    obj = json.loads(m.group(0))
                    break
                except (json.JSONDecodeError, ValueError):
                    continue
    if not isinstance(obj, dict):
        return None

    def clamp(v):
        try:
            return max(1, min(10, int(round(float(v)))))
        except (TypeError, ValueError):
            return None

    score = clamp(obj.get("score"))
    if score is None:
        return None
    dims_in = obj.get("dimensions") or {}
    dimensions = {}
    for k in DIMENSIONS_BY_KIND.get(kind, []):
        cv = clamp(dims_in.get(k)) if isinstance(dims_in, dict) else None
        if cv is not None:
            dimensions[k] = cv
    why = str(obj.get("why") or "").strip()

    outcome = str(obj.get("outcome") or "").strip().lower().replace("-", "_").replace(" ", "_")
    outcome = _OUTCOME_ALIASES.get(outcome, outcome)
    if outcome not in OUTCOMES:
        outcome = None  # legacy rubric (no contract) or unrecognised → enforce decides by score
    raw_fixes = obj.get("fixes")
    if isinstance(raw_fixes, str):
        raw_fixes = [raw_fixes]
    fixes = [str(f).strip() for f in (raw_fixes if isinstance(raw_fixes, list) else [])
             if str(f or "").strip()][:MAX_FIXES]
    question = str(obj.get("question") or "").strip()
    if outcome != "revise":
        fixes = []  # fixes exist only to brief a rerun; a pass/ask never reruns
    if outcome != "ask":
        question = ""
    return {"score": score, "dimensions": dimensions, "why": why,
            "outcome": outcome, "fixes": fixes, "question": question}


def judge_comment(verdict):
    """The activity-log comment the operator reads. Fixes (if any) are listed so the
    operator sees exactly what a rerun was told; a question is called out so a
    parked card says what the operator needs to supply."""
    outcome = verdict.get("outcome")
    head = f"Judge scored: {verdict['score']}/10"
    if outcome:
        head += f" ({outcome})"
    lines = [f"{head} — {verdict.get('why', '')}".rstrip(" —")]
    if outcome == "ask" and verdict.get("question"):
        lines.append(f"Question for the operator: {verdict['question']}")
    if outcome == "revise" and verdict.get("fixes"):
        lines.append("Fixes: " + " ".join(f"({i}) {f}" for i, f in enumerate(verdict["fixes"], 1)))
    return "\n".join(lines)


def write_back(task_id, verdict, rubric_version, kind):
    """Write judge_* fields onto the task (archive-aware) + activity comment."""
    changes = {
        "judge_score": verdict["score"],
        "judge_why": verdict["why"],
        "judge_dimensions": verdict["dimensions"],
        "judge_outcome": verdict.get("outcome") or "",
        "judge_fixes": list(verdict.get("fixes") or []),
        "judge_question": verdict.get("question") or "",
        "judge_kind": kind,
        "judge_rubric_version": rubric_version,
        "judge_scored_at": task_lib._now_iso(),
    }
    comment = judge_comment(verdict)
    # task_lib.update_task is archive-aware: it falls back to walking ARCHIVE_DIR
    # and writing in place, raising FileNotFoundError only when the task exists
    # nowhere. Let it handle both the live and archived cases; never raise into
    # the caller (judge.py stays strictly additive and exits 0).
    try:
        task_lib.update_task(task_id, changes=changes, comment=comment, actor="judge")
        return True
    except Exception as e:
        log(f"write-back failed for {task_id}: {e}")
        return False


def _post_judge(task_id, verdict):
    import enforce_lib
    return enforce_lib.apply_post_judge(task_id, verdict)


def _finalize(task_id, verdict, rubric_version, kind):
    """Persist the verdict, then run trust-ladder enforcement. Strictly additive:
    enforcement runs only after a successful write-back, and any enforcement failure
    is logged but never breaks judging (judge exits 0)."""
    ok = write_back(task_id, verdict, rubric_version, kind)
    if ok:
        try:
            outcome = _post_judge(task_id, verdict)
            log(f"trust-ladder enforcement for {task_id}: {outcome}")
        except Exception as e:
            log(f"post-judge enforcement failed for {task_id} (non-fatal): {e}")
    return ok


def score_langfuse_trace(task_id, verdict, kind):
    """Write a judge-score onto the task's worker-execution trace + a judge trace."""
    try:
        from langfuse_client import get_langfuse, create_trace, score_trace, flush
    except Exception:
        return
    lf = get_langfuse()
    if lf is None:
        return
    # Visibility trace for the judge run itself.
    try:
        create_trace(
            name="judge",
            session_id=task_id,
            metadata={"model": JUDGE_MODEL, "kind": kind, "dimensions": verdict["dimensions"]},
            tags=["judge", "shadow", f"kind:{kind}"],
            input_data={"task_id": task_id, "kind": kind},
            output_data={"score": verdict["score"], "why": verdict["why"],
                         "outcome": verdict.get("outcome"), "fixes": verdict.get("fixes"),
                         "question": verdict.get("question")},
        )
    except Exception:
        pass
    # Score the worker-execution trace so it sits alongside human-feedback.
    try:
        result = lf.api.trace.list(session_id=task_id, order_by="timestamp.asc")
        traces = result.data if hasattr(result, "data") else []
        target = None
        for t in traces:
            if str(getattr(t, "name", "")).startswith("worker-execution"):
                target = getattr(t, "id", None)  # last match wins (most recent rerun)
        if target:
            score_trace(target, "judge-score", float(verdict["score"]),
                        comment=verdict["why"], data_type="NUMERIC")
        else:
            log("no worker-execution trace found to score")
    except Exception as e:
        log(f"trace scoring failed: {e}")
    try:
        flush()
    except Exception:
        pass


# ── Main ────────────────────────────────────────────────────────────────────

def judge_task(task_id):
    load_env()
    try:
        task = task_lib.read_task(task_id)  # archive-aware read
    except Exception as e:
        log(f"cannot read {task_id}: {e}")
        return 0
    fm = task["frontmatter"]
    body = task.get("body", "")

    kind = detect_kind(fm)
    if kind is None:
        log(f"{task_id} has no gradeable deliverable (document/message/meeting); skipping")
        return 0

    evidence, note = gather_evidence(kind, fm, body, task_id)
    if evidence is None:
        log(f"{task_id} [{kind}]: {note}; skipping")
        return 0

    rubric, rubric_version = fetch_rubric(kind)
    voice = voice_version = None
    if kind == "message":
        voice, voice_version = fetch_voice()
    house_style = load_house_style() if kind in HOUSE_STYLE_KINDS else None
    prompt = build_prompt(kind, rubric, fm, body, evidence, read_log_tail(task_id),
                          voice=voice, house_style=house_style)

    vlabel = f", voice {voice_version}" if voice_version else ""
    hlabel = ", house style" if house_style else ""
    log(f"scoring {task_id} [{kind}] ({note}, rubric {rubric_version}{vlabel}{hlabel})")
    text = run_claude(prompt)
    verdict = parse_verdict(text, kind)
    if verdict is None:
        log(f"could not parse a verdict for {task_id}; leaving unscored")
        return 0

    wrote = _finalize(task_id, verdict, rubric_version, kind)
    score_langfuse_trace(task_id, verdict, kind)
    log(f"done: {task_id} [{kind}] → {verdict['score']}/10 {verdict.get('outcome')} "
        f"{verdict['dimensions']} (written={wrote})")
    return 0


def main():
    ap = argparse.ArgumentParser(description="PM-OS shadow judge — score a completed agent artifact")
    ap.add_argument("--task", required=True, metavar="TASK-NNNN", help="task to judge")
    args = ap.parse_args()
    try:
        return judge_task(args.task)
    except Exception as e:  # never raise into the caller / spawner
        log(f"unexpected error: {e}")
        return 0


if __name__ == "__main__":
    sys.exit(main())
