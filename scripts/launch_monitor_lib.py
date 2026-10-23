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
"""
import argparse
import json
import os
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
            else:
                warns = record_rollout(data, values)
            for w in warns:
                print(w)
            save(a.data, data)
            print(f"recorded -> {rel(a.data)}")
        elif a.cmd == "render":
            print(f"rendered -> {rel(_render(a.data, a.out))}")
        elif a.cmd == "schedule":
            job = schedule_adoption(a.data, a.hour)
            print(f"scheduled {job['id']}: {job['cron_human']} (ends {job['expires'][:10]})")
        elif a.cmd == "stop":
            job = stop_schedule(a.data)
            print(f"stopped {job['id']}" if job else "no schedule to stop")
    except (ValueError, KeyError, TypeError, FileNotFoundError) as e:
        print(f"ERROR: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
