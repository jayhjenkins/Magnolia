#!/usr/bin/env python3
"""launch_monitor_lib - data files behind the launch-monitor HTML pages.

Two kinds of monitor, each a JSON data file that is the single source of truth
for one rendered page (scripts/launch_monitor_render.py):

  rollout   rollout-monitor_<slug>.json     do-no-harm monitor, refreshed by /loop
  adoption  adoption-scorecard_<slug>.json  adoption/outcome scorecard, refreshed
                                            by a Schedules (cron) job

CLI (ASCII-only output):
  validate --data PATH
  period   --cadence weekly|monthly [--on YYYY-MM-DD]
  record   --data PATH --values FILE [--period YYYY-MM-DD] [--accept-drift]
  render   --data PATH [--out PATH]
  schedule --data PATH [--hour 9]
  stop     --data PATH       turn the scorecard's schedule off (idempotent)
  link-program --data PATH [--program PROG-NNNN] [--no-propose]
                             link the scorecard to its did-it-work program, or
                             propose one (a program-setup card) when none exists
  sync-program --data PATH   write the scorecard's evidence onto its program

An adoption scorecard is the measured evidence for its feature's Cadence
"Did it work?" program. `record` and `stop` sync the linked program
deterministically (see sync_program); with no linked program they change nothing.
"""
import argparse
import copy
import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

PM_OS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

KINDS = ("rollout", "adoption")
ROLLOUT_ROLES = ("goal", "dnh", "context")
ROLLOUT_STATUSES = ("Tracking", "Hit target", "Breached", "Normal", "Short of target", "Needs recompute")
TAG_VERDICTS = ("Verified", "Corrected", "Replaced", "New only", "Wrong scope", "Broken")
TONES = ("green", "amber", "red", "blue", "muted", "")
LOG_FLAGS = ("normal", "elevated", "escalate")
BOTTOM_LINES = ("Proceed", "Hold, gather more data",
                "Short of target - investigate", "Revert / investigate")
ADOPTION_TYPES = ("primary", "outcome")
ADOPTION_STATUSES = ("Hit target", "On track", "Behind", "Below target", "Baseline", "Not yet measurable")
ADOPTION_VERDICTS = ("Hit target", "Partly hit", "Missed target")
BASELINE_METHODS = ("pre-launch", "first-period", "none")
CADENCES = ("weekly", "monthly")
FORMATS = ("pct", "int", "k", "ratio1", "ratio2")
DRIFT_HIGH, DRIFT_LOW = 2.0, 0.5
DEFAULT_HORIZON_DAYS = 90
WORKER_TASK_TYPE = "adoption-scorecard-refresh"
PROGRAM_TYPE = "did-it-work"
PROGRAM_ID_RE = re.compile(r"^PROG-\d{4,}$")
# Programs root for the Cadence link (None = this repo's datasets/). Tests repoint it.
PROGRAMS_ROOT = None


# --- I/O -------------------------------------------------------------------

def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(path, data):
    # Stored statuses are derived - recompute so the file never disagrees with the page
    if data.get("kind") == "adoption" and data.get("metrics") and data.get("launched"):
        refresh_statuses(data)
    data["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=True)
        f.write("\n")
    os.replace(tmp, path)


def html_path(data_path):
    return os.path.splitext(data_path)[0] + ".html"


def rel(path):
    """Repo-relative path with forward slashes (what task cards store)."""
    return os.path.relpath(os.path.abspath(path), PM_OS_DIR).replace(os.sep, "/")


# --- Validation ------------------------------------------------------------

def validate(data):
    """Return a list of problems (empty when the file is well-formed)."""
    errs = []
    kind = data.get("kind")
    if kind not in KINDS:
        return [f"kind must be one of {KINDS}"]
    for key in ("feature", "slug"):
        if not data.get(key):
            errs.append(f"missing {key}")
    metrics = data.get("metrics") or []
    if not metrics:
        errs.append("no metrics")
    keys = [m.get("key") for m in metrics]
    if len(set(keys)) != len(keys) or not all(keys):
        errs.append("every metric needs a unique key")
    if kind == "rollout":
        errs += _validate_rollout(data, metrics)
    else:
        errs += _validate_adoption(data, metrics)
    return errs


def _validate_rollout(data, metrics):
    errs = []
    goals = [m for m in metrics if m.get("role") == "goal"]
    if len(goals) != 1:
        errs.append("rollout needs exactly one goal metric")
    for m in metrics:
        if m.get("role") not in ROLLOUT_ROLES:
            errs.append(f"{m.get('key')}: role must be one of {ROLLOUT_ROLES}")
        if m.get("status") and m["status"] not in ROLLOUT_STATUSES:
            errs.append(f"{m.get('key')}: status must be one of {ROLLOUT_STATUSES}")
        for col in ("baseline", "target"):
            if not m.get(col):
                errs.append(f"{m.get('key')}: {col} must be stated (write 'none exists' if so)")
    if not (data.get("stopping_rule") or {}).get("target_n"):
        errs.append("stopping_rule.target_n is required")
    for row in data.get("log") or []:
        if row.get("flag") not in LOG_FLAGS:
            errs.append(f"log row {row.get('time')}: flag must be one of {LOG_FLAGS}")
    for a in data.get("tag_audit") or []:
        if a.get("verdict") not in TAG_VERDICTS:
            errs.append(f"tag_audit {a.get('name')}: verdict must be one of {TAG_VERDICTS}")
    ro = data.get("report_out") or {}
    if ro.get("state") == "final" and ro.get("bottom_line") not in BOTTOM_LINES:
        errs.append(f"report_out.bottom_line must be one of {BOTTOM_LINES}")
    for q in ro.get("questions") or []:
        if not q.get("q") or not q.get("a"):
            errs.append("report_out.questions: each needs q and a (a short answer)")
        if q.get("tone", "") not in TONES:
            errs.append(f"report_out.questions tone must be one of {TONES}")
    for t in data.get("reference_tables") or []:
        if any(len(r) != len(t.get("head") or []) for r in t.get("rows") or []):
            errs.append(f"reference table {t.get('title')}: every row needs one cell per head column")
    comp = ro.get("comparison")
    if comp and any(len(r) != len(comp.get("head") or []) for r in comp.get("rows") or []):
        errs.append("report_out.comparison: every row needs one cell per head column")
    for n in (data.get("notes") or []) + (data.get("appendix") or []):
        if not n.get("title") or not n.get("text"):
            errs.append("notes/appendix entries need title and text")
    for m in data.get("metrics") or []:
        h = m.get("headline")
        if h and len(h) > 12:
            errs.append(f"{m.get('key')}: headline is a stat-tile value - 12 characters at most")
    return errs


def _validate_adoption(data, metrics):
    errs = []
    if not data.get("launched"):
        errs.append("launched (YYYY-MM-DD) is required")
    if data.get("cadence", "weekly") not in CADENCES:
        errs.append(f"cadence must be one of {CADENCES}")
    for m in metrics:
        k = m.get("key")
        if m.get("type") not in ADOPTION_TYPES:
            errs.append(f"{k}: type must be one of {ADOPTION_TYPES}")
        if m.get("format") not in FORMATS:
            errs.append(f"{k}: format must be one of {FORMATS}")
        if (m.get("baseline") or {}).get("method") not in BASELINE_METHODS:
            errs.append(f"{k}: baseline.method must be one of {BASELINE_METHODS}")
        if (m.get("target") or {}).get("value") is None:
            errs.append(f"{k}: target.value is required")
        q = m.get("query") or {}
        if not q.get("source") or not q.get("spec"):
            errs.append(f"{k}: query.source and query.spec are required (the fixed refresh recipe)")
        if not m.get("source_ref"):
            errs.append(f"{k}: source_ref (where in the package this metric is defined) is required")
    for period, row in (data.get("readings") or {}).items():
        for k, r in row.items():
            if r.get("value") is not None and not isinstance(r["value"], (int, float)):
                errs.append(f"reading {period}/{k}: value must be a number")
    pid = data.get("program_id")
    if pid is not None and not PROGRAM_ID_RE.match(str(pid)):
        errs.append("program_id must look like PROG-NNNN")
    v = data.get("verdict")
    if v and v.get("bottom_line") not in ADOPTION_VERDICTS:
        errs.append(f"verdict.bottom_line must be one of {ADOPTION_VERDICTS}")
    return errs


# --- Periods ---------------------------------------------------------------

def _d(s):
    return date.fromisoformat(s[:10]) if isinstance(s, str) else s


def today():
    """Today in the operator's profile timezone (the schedule fires in it)."""
    return datetime.now(_tz()[0]).date()


def last_closed_period(cadence, on=None):
    """Start date of the last fully closed week (Mon-Sun) or month."""
    on = _d(on) if on else today()
    if cadence == "monthly":
        first_this = on.replace(day=1)
        return (first_this - timedelta(days=1)).replace(day=1)
    this_monday = on - timedelta(days=on.weekday())
    return this_monday - timedelta(days=7)


def period_label(period, cadence="weekly"):
    """'Oct 12-18, 2026' for a week, 'Sep 2026' for a month (ASCII only)."""
    start = _d(period)
    if cadence == "monthly":
        return f"{start.strftime('%b')} {start.year}"
    end = start + timedelta(days=6)
    tail = f"{end.day}" if end.month == start.month else f"{end.strftime('%b')} {end.day}"
    return f"{start.strftime('%b')} {start.day}-{tail}, {end.year}"


# --- Adoption status -------------------------------------------------------

def latest_reading(data, key):
    """(period, value) of the newest ok reading for a metric, or (None, None)."""
    for period in sorted(data.get("readings") or {}, reverse=True):
        r = data["readings"][period].get(key) or {}
        if r.get("value") is not None and r.get("status", "ok") == "ok":
            return period, r["value"]
    return None, None


def target_date(data, metric):
    t = (metric.get("target") or {}).get("date")
    if t:
        return _d(t)
    return _d(data["launched"]) + timedelta(days=DEFAULT_HORIZON_DAYS)


def baseline_start(data, metric):
    """Where the straight line to target starts: the baseline's own period for
    a first-period baseline, otherwise launch."""
    base = metric.get("baseline") or {}
    if base.get("method") == "first-period" and base.get("period"):
        return _d(base["period"])
    return _d(data["launched"])


def adoption_status(data, metric, as_of=None):
    """Hit target / On track / Behind / Below target / Baseline / Not yet measurable.

    On track means at or past the straight line from the baseline (at its
    start) to the target (at the target date) for the reading's period. The
    baseline period itself is "Baseline" - there is nothing to judge yet. With
    no baseline there is no line to judge pace against: "Below target"."""
    period, value = latest_reading(data, metric["key"])
    if value is None:
        return "Not yet measurable"
    target = metric["target"]["value"]
    up = metric.get("higher_better", True)
    if (value >= target) if up else (value <= target):
        return "Hit target"
    base = (metric.get("baseline") or {}).get("value")
    if base is None:
        return "Below target"
    start, end = baseline_start(data, metric), target_date(data, metric)
    at = _d(as_of or period)
    if at <= start and (metric.get("baseline") or {}).get("method") == "first-period":
        return "Baseline"
    span = max((end - start).days, 1)
    frac = min(max((at - start).days / span, 0.0), 1.0)
    expected = base + (target - base) * frac
    return "On track" if ((value >= expected) if up else (value <= expected)) else "Behind"


def refresh_statuses(data, as_of=None):
    if data["kind"] == "adoption":
        for m in data["metrics"]:
            m["status"] = adoption_status(data, m, as_of)
    return data


# --- Recording -------------------------------------------------------------

def drift(prev, new):
    """Ratio new/prev when it moves past the 2x / 0.5x band, else None."""
    if prev in (None, 0) or new is None:
        return None
    ratio = new / prev
    return ratio if (ratio > DRIFT_HIGH or ratio < DRIFT_LOW) else None


def record_adoption(data, period, values, accept_drift=False):
    """Merge one period's readings. Other periods are never touched; re-recording
    the same period merges into it (a re-run). Returns drift warnings; raises
    ValueError on unlabelled drift unless accept_drift."""
    period = _d(period).isoformat()
    by_key = {m["key"]: m for m in data["metrics"]}
    unknown = set(values) - set(by_key)
    if unknown:
        raise ValueError(f"unknown metric keys: {sorted(unknown)}")
    readings = data.setdefault("readings", {})
    warnings = []
    for key, r in values.items():
        v = r.get("value")
        if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))):
            raise ValueError(f"{key}: value must be a number (fractions for percentages), got {v!r}")
    launched = data.get("launched")
    for key, r in values.items():
        prior = [p for p in readings if p < period]
        prev = None
        for p in sorted(prior, reverse=True):
            pr = readings[p].get(key) or {}
            if pr.get("value") is not None and pr.get("status", "ok") == "ok":
                prev = pr["value"]
                break
        ratio = drift(prev, r.get("value")) if r.get("status", "ok") == "ok" else None
        if ratio is not None:
            msg = f"DRIFT: {key} moved x{ratio:.2f} vs prior reading"
            labelled = (r.get("notes") or "").startswith("METHODOLOGY CHANGE:")
            if not (labelled or accept_drift):
                raise ValueError(msg + " - fix the method or label notes 'METHODOLOGY CHANGE: ...'")
            warnings.append(msg)
    for key, r in values.items():
        readings.setdefault(period, {})[key] = {
            "value": r.get("value"),
            "status": r.get("status", "ok"),
            "notes": r.get("notes", ""),
            "computed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        base = by_key[key].setdefault("baseline", {})
        ok = r.get("value") is not None and r.get("status", "ok") == "ok"
        # First full period only: a week that starts before launch is partial.
        # Re-recording the baseline's own period corrects the baseline too.
        unset = base.get("value") is None and (not launched or period >= _d(launched).isoformat())
        if base.get("method") == "first-period" and ok and (unset or base.get("period") == period):
            base["value"] = r["value"]
            base["period"] = period
            base["window"] = f"first full period after launch ({period})"
    refresh_statuses(data, period)
    return warnings


def record_rollout(data, row):
    """Append one Monitoring Log row and sync the tracking table.

    row = {"time": ..., "flag": ..., "metrics": {key: {"current": "53.1%",
           "n": 812, "status": "Tracking"}}}. A row with an existing time
    replaces that row (a re-run), never an earlier one."""
    by_key = {m["key"]: m for m in data["metrics"]}
    unknown = set(row.get("metrics", {})) - set(by_key)
    if unknown:
        raise ValueError(f"unknown metric keys: {sorted(unknown)}")
    if row.get("flag") not in LOG_FLAGS:
        raise ValueError(f"flag must be one of {LOG_FLAGS}")
    entry = {"time": row["time"], "flag": row["flag"],
             "values": {k: v.get("current") for k, v in row["metrics"].items()}}
    if row.get("note"):
        entry["note"] = row["note"]
    log = data.setdefault("log", [])
    log[:] = [r for r in log if r.get("time") != entry["time"]] + [entry]
    for key, v in row["metrics"].items():
        m = by_key[key]
        for field in ("current", "n", "status"):
            if field in v:
                m[field] = v[field]
    return []


# --- Scheduling ------------------------------------------------------------

def _tz():
    try:
        from zoneinfo import ZoneInfo
        import profile_lib
        name = profile_lib.profile().get("timezone")
        return (ZoneInfo(name), name) if name else (timezone.utc, "UTC")
    except Exception:
        return timezone.utc, "UTC"


def schedule_spec(cadence, hour=9, now=None):
    """(cron_expr in UTC, cron_human in local time). Weekly runs Monday, after
    the week closes; monthly runs on the 2nd, after the month closes."""
    tz, tz_name = _tz()
    now = now or datetime.now(timezone.utc)
    offset = now.astimezone(tz).utcoffset() or timedelta(0)
    local = datetime(2000, 1, 3, hour, 0)  # a Monday
    utc = local - offset
    day_shift = (utc.date() - local.date()).days
    label = f"{hour % 12 or 12}:00{'am' if hour < 12 else 'pm'}"
    # Cron runs in UTC, so daylight saving moves the local time by an hour;
    # the label names the UTC time so it stays true all year.
    utc_label = f"{utc.hour:02d}:{utc.minute:02d} UTC"
    if cadence == "monthly":
        dom = 2 + day_shift
        return (f"{utc.minute} {utc.hour} {dom} * *",
                f"Monthly on the 2nd at {label} {tz_name} ({utc_label})")
    dow = (1 + day_shift) % 7
    return (f"{utc.minute} {utc.hour} * * {dow}",
            f"Every Monday at {label} {tz_name} ({utc_label})")


def expires_for(data):
    cadence = data.get("cadence", "weekly")
    latest = max(target_date(data, m) for m in data["metrics"])
    pad = 31 if cadence == "monthly" else 7
    return (latest + timedelta(days=pad + 1)).isoformat() + "T00:00:00Z"


def schedule_adoption(data_path, hour=9):
    """Create the Schedules (cron) job that refreshes this scorecard and leaves
    a review card. Records the job on the data file. Returns the job."""
    import cron_lib
    data = load(data_path)
    if data.get("kind") != "adoption":
        raise ValueError("schedule is for adoption scorecards")
    existing = (data.get("schedule") or {}).get("cron_id")
    job = cron_lib.get_job(existing) if existing else None
    if job and job.get("enabled"):
        raise ValueError(f"already scheduled as {existing}")
    cadence = data.get("cadence", "weekly")
    cron_expr, cron_human = schedule_spec(cadence, hour)
    feature = data["feature"]
    job = cron_lib.create_job(
        name=f"Adoption scorecard - {feature}",
        cron_expr=cron_expr,
        cron_human=cron_human,
        expires=expires_for(data),
        task_template={
            "title": f"Adoption scorecard: {feature} - {{date}}",
            "queue": "agent",
            "priority": "medium",
            "domain": "metrics",
            "task_type": WORKER_TASK_TYPE,
            "output_format": "html",
            "tags": ["adoption-scorecard", data["slug"]],
            "description": (
                f"Refresh the {feature} adoption scorecard for the last closed "
                f"{'month' if cadence == 'monthly' else 'week'}.\n\n"
                f"Data file: {rel(data_path)}\n"
                f"Page: {rel(html_path(data_path))}"
            ),
        },
    )
    data["schedule"] = {
        "cron_id": job["id"],
        "cadence": cadence,
        "cron_human": cron_human,
        "next_run": job.get("next_run"),
        "expires": job.get("expires"),
    }
    save(data_path, data)
    return job


def stop_schedule(data_path):
    """Turn the scorecard's cron job off. Safe to call twice (never re-enables)."""
    import cron_lib
    data = load(data_path)
    sched = data.get("schedule") or {}
    job = cron_lib.get_job(sched.get("cron_id") or "")
    if job and job.get("enabled"):
        cron_lib.toggle_job(job["id"])
    if sched:
        sched["next_run"] = None
        sched["stopped"] = True
        save(data_path, data)
    return job


def refresh_schedule(data):
    """Copy the cron job's live next_run onto the data file.

    `schedule` snapshots next_run once, so without this the page's "Next refresh"
    shows the first run date forever. Called on every `record`. Never fails a refresh.
    """
    sched = data.get("schedule") or {}
    if not sched.get("cron_id") or sched.get("stopped"):
        return
    try:
        import cron_lib
        job = cron_lib.get_job(sched["cron_id"])
    except Exception:
        return
    if job:
        sched["next_run"] = job.get("next_run") if job.get("enabled") else None


# --- The did-it-work link (Cadence) -----------------------------------------
#
# The scorecard is the measured evidence for the feature's "Did it work?"
# program, so a feature has one outcome tracker. The link lives on both sides:
#   scorecard JSON  program_id: PROG-NNNN
#   program         bindings: {role: evidence, kind: metrics, anchor: <data file>}
#                   (kind matches the type's declared `metrics` source), plus
#                   metric.instrument and a `did-it-work-verdict` checkpoint.
# sync_program then writes, deterministically from the data file:
#   - one `metric` observation per recorded period, source
#     `scorecard:<data file>#<period>` (unique per period, so the same-file
#     dedupe never swallows week two);
#   - `series` (pred/act) + metric.tolerance that the reconciler's existing
#     target verdict reads: a "pace health" point per period, 100 when no
#     primary metric is Behind, 85 after one Behind period (drifting), 70 after
#     two or more in a row (broken -> the type's drift:broken escalate);
#   - the final verdict: Hit target -> checkpoint `verified` + a completion
#     observation (the completion-verified archive door, which only PROPOSES);
#     Missed target -> checkpoint `missed` + a broken point; Partly hit ->
#     a drifting point, checkpoint left for the operator.

CHECKPOINT_ID = "did-it-work-verdict"
SENTINEL = "adoption-scorecard"
PACE_ON, PACE_STEP, PACE_TOLERANCE = 100, 15, 10
SUSTAINED_BEHIND = 2  # consecutive recorded periods with a primary metric Behind


def _programs_root(root):
    return root if root is not None else PROGRAMS_ROOT


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()).strip()


def _evidence_anchor(data_path):
    return rel(data_path)


def _pm_anchors(fm):
    return {str(b.get("anchor")) for b in (fm.get("bindings") or [])
            if isinstance(b, dict) and b.get("kind") == "project_management" and b.get("anchor")}


def find_programs(data, data_path, root=None):
    """did-it-work programs (not archived) for this scorecard, best match first.

    Matches, in order: an evidence binding already pointing at this data file;
    the scorecard's tracker `anchor` among the program's project-management
    bindings; the title "Did it work: <feature>" (or the bare feature name).
    Returns [(program_id, how)] for the strongest kind of match found."""
    import program_lib
    root = _programs_root(root)
    progs = [p for p in program_lib.list_programs(root=root)
             if (p["frontmatter"] or {}).get("type") == PROGRAM_TYPE
             and (p["frontmatter"] or {}).get("status") != "archived"]
    here = _evidence_anchor(data_path)
    tiers = (
        ("evidence", lambda fm: any(isinstance(b, dict) and b.get("kind") == "metrics"
                                     and b.get("anchor") == here
                                     for b in fm.get("bindings") or [])),
        ("anchor", lambda fm: bool(data.get("anchor")) and str(data["anchor"]) in _pm_anchors(fm)),
        ("title", lambda fm: _norm(fm.get("title")) in (
            _norm(f"Did it work: {data.get('feature')}"), _norm(data.get("feature")))),
    )
    for how, match in tiers:
        hits = [(p["program_id"], how) for p in progs if match(p["frontmatter"] or {})]
        if hits:
            return hits
    return []


def latest_target_date(data):
    return max(target_date(data, m) for m in data["metrics"])


def _write_link(data_path, data, program_id, root):
    """Both sides of the link. Idempotent."""
    import program_lib
    root = _programs_root(root)
    program_lib.set_binding(program_id, "evidence", "metrics", _evidence_anchor(data_path), root=root)
    fm = program_lib.read_program(program_id, root=root)["frontmatter"]
    metric = dict(fm.get("metric") or {})
    metric.setdefault("instrument", "adoption scorecard (deterministic metric)")
    metric["tolerance"] = PACE_TOLERANCE
    checkpoints = [dict(c) for c in (fm.get("checkpoints") or []) if isinstance(c, dict)]
    if not any(c.get("id") == CHECKPOINT_ID for c in checkpoints):
        checkpoints.append({
            "id": CHECKPOINT_ID, "label": "Adoption scorecard verdict",
            "due": latest_target_date(data).isoformat(),
            "instrument": "adoption scorecard (deterministic metric)",
            "status": "pending",
        })
    program_lib.update_frontmatter(program_id, {"metric": metric, "checkpoints": checkpoints}, root=root)
    if data.get("program_id") != program_id:
        data["program_id"] = program_id
        save(data_path, data)


def _open_setup_card(title):
    import task_lib
    for t in task_lib.list_tasks(queue="human", status="open"):
        if t.get("card_type") == "program-setup" and t.get("title") == title:
            return t["id"]
    return None


def propose_program(data_path, data=None):
    """No did-it-work program exists: file a program-setup card (the board's
    existing create-a-program path - the operator clicks Create program). One
    open card per feature. Returns the card id. Local write only (Tier-1)."""
    import task_lib
    data = data or load(data_path)
    feature = data["feature"]
    title = f"Set up: Did it work: {feature}"
    existing = _open_setup_card(title)
    if existing:
        return existing
    intent = (
        f"## Intent\n"
        f"Outcome tracker for **{feature}**, which launched {data.get('launched')}.\n\n"
        f"**Question:** Did this feature move the numbers it was supposed to move?\n\n"
        f"**Evidence:** the adoption scorecard at {rel(data_path)} "
        f"({data.get('cadence', 'weekly')} refresh). Each refresh adds a dated observation "
        f"here; the final verdict (target {latest_target_date(data).isoformat()}) closes the loop. "
        f"The scorecard links itself to this program on its next refresh.\n"
    )
    task_id, _ = task_lib.create_task(
        title, queue="human", priority="medium", creator="agent",
        card_type="program-setup", description=intent)
    changes = {"program_type": PROGRAM_TYPE}
    if data.get("anchor"):
        changes["tracker_key"] = str(data["anchor"])
    task_lib.update_task(task_id, changes=changes)
    return task_id


def link_program(data_path, program_id=None, propose=True, root=None):
    """Link an adoption scorecard to its feature's did-it-work program.

    Returns {"status": linked|already-linked|ambiguous|none|proposed, ...}.
    With program_id, links that program (it must be a did-it-work program).
    Otherwise finds one (find_programs); none found -> proposes one through a
    program-setup card when `propose`, else reports none."""
    import program_lib
    data = load(data_path)
    if data.get("kind") != "adoption":
        raise ValueError("link-program is for adoption scorecards")
    root = _programs_root(root)
    if program_id:
        fm = program_lib.read_program(program_id, root=root)["frontmatter"]
        if fm.get("type") != PROGRAM_TYPE:
            raise ValueError(f"{program_id} is a {fm.get('type')} program, not {PROGRAM_TYPE}")
        if fm.get("status") == "archived":
            raise ValueError(f"{program_id} is archived")
        hits = [(program_id, "explicit")]
    else:
        hits = find_programs(data, data_path, root)
    if len(hits) > 1:
        return {"status": "ambiguous", "candidates": [h[0] for h in hits]}
    if not hits:
        if propose:
            return {"status": "proposed", "task_id": propose_program(data_path, data)}
        return {"status": "none"}
    pid, how = hits[0]
    before = data.get("program_id") == pid and how == "evidence"
    _write_link(data_path, data, pid, root)
    return {"status": "already-linked" if before else "linked", "program_id": pid, "how": how}


def period_statuses(data, period):
    """{metric key: status} as the scorecard stood at `period` (later readings
    ignored), so a period's observation never changes after the fact."""
    view = copy.deepcopy(data)
    view["readings"] = {p: r for p, r in (data.get("readings") or {}).items() if p <= period}
    return {m["key"]: adoption_status(view, m, period) for m in view["metrics"]}


def period_claim(data, period):
    """'Oct 12-18, 2026: builders 135 vs 100 baseline - On track; ...' (ASCII)."""
    from launch_monitor_render import fmt
    statuses = period_statuses(data, period)
    row = (data.get("readings") or {}).get(period) or {}
    parts = []
    for m in data["metrics"]:
        r = row.get(m["key"])
        if r is None:
            continue
        if r.get("value") is None or r.get("status", "ok") != "ok":
            parts.append(f"{m['key']} not measured ({r.get('status', 'error')})")
            continue
        st = statuses[m["key"]]
        text = f"{m['key']} {fmt(r['value'], m['format'])}"
        base = m.get("baseline") or {}
        if st != "Baseline" and base.get("value") is not None:
            text += f" vs {fmt(base['value'], m['format'])} baseline"
        elif st != "Baseline":
            target = m["target"].get("display") or fmt(m["target"]["value"], m["format"])
            text += f" vs target {target}"
        parts.append(f"{text} - {st}")
    return f"{period_label(period, data.get('cadence', 'weekly'))}: " + "; ".join(parts)


def pace_series(data):
    """The reconciler's target series: pred 100 per recorded period, act the
    pace-health point (see the section comment). Final verdict sets the last."""
    primaries = [m["key"] for m in data["metrics"] if m["type"] == "primary"] or \
        [m["key"] for m in data["metrics"]]
    runs = {k: 0 for k in primaries}
    act = []
    for period in sorted(data.get("readings") or {}):
        statuses = period_statuses(data, period)
        for k in primaries:
            runs[k] = runs[k] + 1 if statuses.get(k) == "Behind" else 0
        worst = min(max(runs.values()), SUSTAINED_BEHIND)
        act.append(PACE_ON - PACE_STEP * worst)
    bottom = (data.get("verdict") or {}).get("bottom_line")
    if act and bottom == "Missed target":
        act[-1] = 0
    elif act and bottom == "Partly hit":
        act[-1] = min(act[-1], PACE_ON - PACE_STEP)
    elif act and bottom == "Hit target":
        act[-1] = PACE_ON
    return {"pred": [PACE_ON] * len(act), "act": act}


_VERDICT_SIGNAL = {
    # bottom line -> (observation kind, checkpoint status or None = leave it)
    "Hit target": ("completion", "verified"),
    "Missed target": ("risk", "missed"),
    "Partly hit": ("status-signal", None),
}


def sync_program(data_path, root=None):
    """Write the scorecard's evidence onto its did-it-work program.

    Deterministic and idempotent: per-period observations, the pace series, and
    the final verdict's signals. Links a program first when none is linked and
    exactly one matches (e.g. one the operator created from the setup card).
    No linked program -> {"status": "unlinked"} and nothing is written."""
    import program_lib
    root = _programs_root(root)
    data = load(data_path)
    if data.get("kind") != "adoption":
        return {"status": "not-adoption"}
    pid = data.get("program_id")
    if not pid:
        res = link_program(data_path, propose=False, root=root)
        if res["status"] not in ("linked", "already-linked"):
            return {"status": "unlinked", "detail": res["status"]}
        pid = res["program_id"]
        data = load(data_path)
    prog = program_lib.read_program(pid, root=root)
    fm = prog["frontmatter"]
    if fm.get("status") == "archived":
        return {"status": "archived", "program_id": pid}
    if not any(c.get("id") == CHECKPOINT_ID for c in fm.get("checkpoints") or [] if isinstance(c, dict)):
        _write_link(data_path, data, pid, root)

    here = _evidence_anchor(data_path)
    seen = {src for _d, _k, _s, src, _c in program_lib.iter_observations(prog["body"] or "")}
    periods = sorted(p for p, row in (data.get("readings") or {}).items() if row)
    observed = 0
    for i, period in enumerate(periods):
        source = f"scorecard:{here}#{period}"
        # Older periods are observed once; the newest may be re-recorded (a
        # corrected re-run), which the content hash lets through only if it changed.
        if source in seen and i < len(periods) - 1:
            continue
        if program_lib.append_observation(
                pid, kind="metric", sentinel=SENTINEL, source=source,
                claim=period_claim(data, period), root=root):
            observed += 1

    updates = {"series": pace_series(data)}
    verdict = data.get("verdict") or {}
    bottom = verdict.get("bottom_line")
    if bottom in _VERDICT_SIGNAL:
        kind, cp_status = _VERDICT_SIGNAL[bottom]
        claim = f"Final verdict: {bottom}"
        if verdict.get("summary"):
            claim += f" - {verdict['summary']}"
        if program_lib.append_observation(
                pid, kind=kind, sentinel=SENTINEL, source=f"scorecard:{here}#verdict",
                claim=program_lib.ascii_fold(claim), root=root):
            observed += 1
        if cp_status:
            fm = program_lib.read_program(pid, root=root)["frontmatter"]
            cps = [dict(c) for c in fm.get("checkpoints") or [] if isinstance(c, dict)]
            for c in cps:
                if c.get("id") == CHECKPOINT_ID:
                    c["status"] = cp_status
            updates["checkpoints"] = cps
    program_lib.update_frontmatter(pid, updates, root=root)
    return {"status": "synced", "program_id": pid, "observed": observed,
            "pace": (updates["series"]["act"] or [None])[-1], "verdict": bottom}


def _sync_quietly(data_path):
    """The record/stop hook: never fails the scorecard refresh itself."""
    try:
        res = sync_program(data_path)
    except Exception as e:  # a program write problem must not lose the reading
        return f"WARNING: program sync failed: {e}"
    if res["status"] == "synced":
        return (f"program {res['program_id']}: {res['observed']} observation(s) added, "
                f"pace {res['pace']}" + (f", verdict {res['verdict']}" if res.get("verdict") else ""))
    return "program: none linked (run link-program)" if res["status"] == "unlinked" else ""


# --- CLI -------------------------------------------------------------------

def _render(data_path, out=None):
    import launch_monitor_render
    data = load(data_path)
    out = out or html_path(data_path)
    with open(out, "w", encoding="utf-8") as f:
        f.write(launch_monitor_render.render(data))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="launch-monitor data files")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate"); v.add_argument("--data", required=True)
    p = sub.add_parser("period"); p.add_argument("--cadence", choices=CADENCES, default="weekly")
    p.add_argument("--on")
    r = sub.add_parser("record"); r.add_argument("--data", required=True)
    r.add_argument("--values", required=True, help="JSON file with this refresh's readings")
    r.add_argument("--period", help="adoption: period start (default: last closed period)")
    r.add_argument("--accept-drift", action="store_true")
    n = sub.add_parser("render"); n.add_argument("--data", required=True); n.add_argument("--out")
    s = sub.add_parser("schedule"); s.add_argument("--data", required=True)
    s.add_argument("--hour", type=int, default=9, help="local hour to run")
    t = sub.add_parser("stop"); t.add_argument("--data", required=True)
    lk = sub.add_parser("link-program"); lk.add_argument("--data", required=True)
    lk.add_argument("--program", help="link this did-it-work program (PROG-NNNN)")
    lk.add_argument("--no-propose", action="store_true",
                    help="only report when no program exists; do not file a setup card")
    sp = sub.add_parser("sync-program"); sp.add_argument("--data", required=True)
    a = ap.parse_args(argv)

    try:
        if a.cmd == "period":
            print(last_closed_period(a.cadence, a.on).isoformat())
        elif a.cmd == "validate":
            errs = validate(load(a.data))
            for e in errs:
                print(f"ERROR: {e}")
            print("OK" if not errs else f"{len(errs)} problem(s)")
            return 1 if errs else 0
        elif a.cmd == "record":
            data = load(a.data)
            values = load(a.values)
            if data["kind"] == "adoption":
                period = a.period or last_closed_period(data.get("cadence", "weekly")).isoformat()
                warns = record_adoption(data, period, values, a.accept_drift)
                refresh_schedule(data)
            else:
                warns = record_rollout(data, values)
            for w in warns:
                print(w)
            save(a.data, data)
            print(f"recorded -> {rel(a.data)}")
            if data["kind"] == "adoption":
                line = _sync_quietly(a.data)
                if line:
                    print(line)
        elif a.cmd == "render":
            print(f"rendered -> {rel(_render(a.data, a.out))}")
        elif a.cmd == "schedule":
            job = schedule_adoption(a.data, a.hour)
            print(f"scheduled {job['id']}: {job['cron_human']} (ends {job['expires'][:10]})")
        elif a.cmd == "stop":
            job = stop_schedule(a.data)
            print(f"stopped {job['id']}" if job else "no schedule to stop")
            line = _sync_quietly(a.data)
            if line:
                print(line)
        elif a.cmd == "link-program":
            res = link_program(a.data, a.program, propose=not a.no_propose)
            st = res["status"]
            if st in ("linked", "already-linked"):
                print(f"{st} {res['program_id']} ({res['how']})")
                print(_sync_quietly(a.data))
            elif st == "proposed":
                print(f"proposed: no did-it-work program yet - setup card {res['task_id']} "
                      f"(the scorecard links itself once the operator creates it)")
            elif st == "none":
                print("none: no did-it-work program for this feature")
            else:
                print(f"ambiguous: {', '.join(res['candidates'])} - rerun with --program")
                return 1
        elif a.cmd == "sync-program":
            res = sync_program(a.data)
            if res["status"] == "synced":
                print(f"synced {res['program_id']}: {res['observed']} observation(s) added, "
                      f"pace {res['pace']}")
            else:
                print(f"{res['status']}: nothing written")
    except (ValueError, KeyError, TypeError, FileNotFoundError) as e:
        print(f"ERROR: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
