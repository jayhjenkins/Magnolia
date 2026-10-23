#!/usr/bin/env python3
"""launch_monitor_render - turns a launch-monitor JSON data file into its page.

Builds only from the operator's Visual style vocabulary (profile/voice/html.md):
eyebrow + H1 + one meta line, a stat row, hairline sections with blue labels,
ruled tables, callouts, and plain horizontal bars. Status is colored uppercase
text, never a pill. Palette tokens come from the style file's `--name #hex`
lines; tokens it doesn't set fall back to a brand-neutral default. Output meets
the context-html-artifact contract (self-contained, 720px + print passes,
<title>, no em dashes). Called via `launch_monitor_lib render`.
"""
import html
import os
import re
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

PM_OS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Brand-neutral defaults; the operator's style file overrides any it names.
DEFAULT_PALETTE = {
    "blue": "#2f6fdb", "ink": "#1c2330", "muted": "#687385", "line": "#e4e8ef",
    "bg": "#f1f4f9", "lightblue": "#eaf0fb", "green": "#1f9d5c",
    "amber": "#c98a12", "red": "#cc4444",
}
_TOKEN = re.compile(r"--([a-z][a-z0-9-]*)\s*:?\s*(#[0-9a-fA-F]{3,8})\b")

STATUS_COLOR = {
    "Hit target": "green", "On track": "green", "Normal": "green", "Proceed": "green",
    "Behind": "amber", "Below target": "amber", "Tracking": "blue", "Baseline": "blue", "Not yet measurable": "muted",
    "Hold, gather more data": "amber", "Short of target": "amber",
    "Short of target - investigate": "amber",
    "Breached": "red", "Revert / investigate": "red",
    "normal": "green", "elevated": "amber", "escalate": "red",
}


def palette(root=None):
    """Palette tokens from the operator's style file (profile, then example)."""
    import profile_lib
    pal = dict(DEFAULT_PALETTE)
    candidates = [profile_lib.voice_path("html", root),
                  os.path.join(root or PM_OS_DIR, "profile.example", "voice", "html.md")]
    for path in candidates:
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                found = dict(_TOKEN.findall(f.read()))
            if found:
                pal.update(found)
                break
    return pal


# --- formatting -------------------------------------------------------------

def e(s):
    return html.escape("" if s is None else str(s)).replace("—", "-").replace("–", "-")


def fmt(value, kind):
    if value is None:
        return "-"
    if kind == "pct":
        return f"{value * 100:.1f}%"
    if kind == "k":
        return f"{value / 1000:.1f}k"
    if kind == "int":
        return f"{int(round(value)):,}"
    if kind == "ratio2":
        return f"{value:.2f}"
    return f"{value:.1f}"


def fmt_delta(value, base, kind):
    if value is None or base is None:
        return "-"
    d = value - base
    sign = "+" if d >= 0 else "-"
    if kind == "pct":
        return f"{sign}{abs(d) * 100:.1f} pts"
    return sign + fmt(abs(d), kind)


def short(iso):
    if not iso:
        return "-"
    d = date.fromisoformat(str(iso)[:10])
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def status(text):
    color = STATUS_COLOR.get(text, "ink")
    return f'<span class="status {color}">{e(text)}</span>'


# --- building blocks ---------------------------------------------------------

def css(p):
    root = "; ".join(f"--{k}:{v}" for k, v in p.items())
    return f"""
:root {{ {root}; }}
* {{ box-sizing:border-box; margin:0; padding:0; }}
body {{ font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; background:var(--bg);
  color:var(--ink); line-height:1.6; padding:48px 20px; }}
.wrap {{ max-width:1060px; margin:0 auto; background:white; border-radius:16px;
  box-shadow:0 2px 20px rgba(20,40,80,.08); overflow:hidden; }}
header {{ padding:36px 40px 28px; border-bottom:1px solid var(--line); }}
.eyebrow {{ font-size:12px; font-weight:700; letter-spacing:.09em; text-transform:uppercase; color:var(--blue); }}
h1 {{ font-size:28px; margin:6px 0; }}
.meta {{ color:var(--muted); font-size:14px; }}
.section {{ padding:32px 40px; border-bottom:1px solid var(--line); }}
.section:last-child {{ border-bottom:none; }}
.label {{ font-size:11px; font-weight:700; letter-spacing:.09em; text-transform:uppercase; color:var(--blue); margin-bottom:16px; }}
.body {{ font-size:14px; max-width:780px; }}
.hero {{ display:grid; grid-template-columns:repeat(4,1fr); border-bottom:1px solid var(--line); }}
.stat {{ padding:28px 24px; text-align:center; border-right:1px solid var(--line); }}
.stat:last-child {{ border-right:none; }}
.stat .num {{ font-size:36px; font-weight:800; color:var(--blue); line-height:1; }}
.stat .num.green {{ color:var(--green); }} .stat .num.amber {{ color:var(--amber); }} .stat .num.red {{ color:var(--red); }}
.stat .cap {{ font-size:12px; font-weight:600; letter-spacing:.04em; text-transform:uppercase; color:var(--muted); margin-top:6px; }}
.callout {{ padding:16px 20px; background:var(--bg); border-radius:10px; }}
.callout + .callout {{ margin-top:12px; }}
.callout-title {{ font-size:12px; font-weight:700; text-transform:uppercase; letter-spacing:.06em; color:var(--blue); margin-bottom:6px; }}
.callout p {{ font-size:13px; }}
.callout.red .callout-title {{ color:var(--red); }} .callout.green .callout-title {{ color:var(--green); }}
.callout.amber .callout-title {{ color:var(--amber); }}
.scroll {{ overflow-x:auto; }}
table {{ width:100%; border-collapse:collapse; font-size:13px; }}
thead th {{ text-align:left; font-size:11px; font-weight:700; letter-spacing:.04em; text-transform:uppercase;
  color:var(--muted); padding:8px 12px 10px 0; border-bottom:1px solid var(--line); }}
thead th.n {{ text-align:right; }}
tbody td {{ padding:9px 12px 9px 0; border-bottom:1px solid var(--line); vertical-align:top; }}
tbody td:first-child {{ font-weight:600; }}
tbody td.n {{ text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }}
tbody tr:last-child td {{ border-bottom:none; }}
td .def {{ display:block; font-weight:400; color:var(--muted); font-size:12px; }}
.status {{ font-size:11px; font-weight:700; letter-spacing:.06em; text-transform:uppercase; white-space:nowrap; }}
.status.green {{ color:var(--green); }} .status.amber {{ color:var(--amber); }} .status.red {{ color:var(--red); }}
.status.blue {{ color:var(--blue); }} .status.muted {{ color:var(--muted); }}
.bar-row {{ display:grid; grid-template-columns:220px 1fr 140px; align-items:center; gap:14px; padding:10px 0;
  border-bottom:1px solid var(--line); font-size:13px; }}
.bar-row:last-child {{ border-bottom:none; }}
.bar-name {{ font-weight:600; }}
.bar-track {{ height:16px; background:var(--bg); border-radius:4px; overflow:hidden; }}
.bar {{ height:100%; border-radius:4px; background:var(--blue); }}
.bar.green {{ background:var(--green); }} .bar.amber {{ background:var(--amber); }} .bar.red {{ background:var(--red); }}
.bar-val {{ text-align:right; font-variant-numeric:tabular-nums; color:var(--muted); }}
dl.kv {{ display:grid; grid-template-columns:180px 1fr; gap:8px 16px; font-size:13px; }}
dl.kv dt {{ color:var(--muted); font-weight:600; text-transform:uppercase; font-size:11px; letter-spacing:.04em; padding-top:2px; }}
@media (max-width:720px) {{
  body {{ padding:16px 8px; }}
  .hero {{ grid-template-columns:repeat(2,1fr) !important; }}
  .stat {{ border-bottom:1px solid var(--line); }}
  .section {{ padding:24px 20px; }}
  header {{ padding:24px 20px 20px; }}
  .bar-row {{ grid-template-columns:1fr; gap:6px; }}
  .bar-val {{ text-align:left; }}
  dl.kv {{ grid-template-columns:1fr; }}
}}
@media print {{
  body {{ background:white; padding:0; }}
  .wrap {{ box-shadow:none; border-radius:0; max-width:none; }}
  .section, .callout, tr, .bar-row {{ break-inside:avoid; }}
}}
"""


def page(title, eyebrow, meta, parts, root=None):
    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"<title>{e(title)}</title>\n<style>{css(palette(root))}</style>\n</head>\n<body>\n"
        f"<div class=\"wrap\">\n<header><div class=\"eyebrow\">{e(eyebrow)}</div>"
        f"<h1>{e(title)}</h1><div class=\"meta\">{e(meta)}</div></header>\n"
        + "\n".join(p for p in parts if p) + "\n</div>\n</body>\n</html>\n"
    )


def hero(stats):
    tiles = "".join(
        f'<div class="stat"><div class="num {color}">{e(num)}</div><div class="cap">{e(cap)}</div></div>'
        for num, cap, color in stats)
    return f'<div class="hero" style="grid-template-columns:repeat({len(stats)},1fr)">{tiles}</div>'


def section(label, inner):
    return f'<div class="section"><div class="label">{e(label)}</div>{inner}</div>'


def table(head, rows, numeric=()):
    th = "".join(f'<th class="{"n" if i in numeric else ""}">{e(h)}</th>' for i, h in enumerate(head))
    body = "".join(
        "<tr>" + "".join(f'<td class="{"n" if i in numeric else ""}">{c}</td>' for i, c in enumerate(r)) + "</tr>"
        for r in rows)
    return f'<div class="scroll"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def callout(title, text, color=""):
    return f'<div class="callout {color}"><div class="callout-title">{e(title)}</div><p>{e(text)}</p></div>'


def bar(name, frac, value_text, color="blue"):
    pct = max(0.0, min(frac, 1.0)) * 100
    return (f'<div class="bar-row"><div class="bar-name">{e(name)}</div>'
            f'<div class="bar-track"><div class="bar {color}" style="width:{pct:.1f}%"></div></div>'
            f'<div class="bar-val">{e(value_text)}</div></div>')


def name_cell(m):
    d = m.get("definition")
    return e(m["name"]) + (f'<span class="def">{e(d)}</span>' if d else "")


# --- rollout page --------------------------------------------------------------

def render_rollout(data, root=None):
    metrics = data["metrics"]
    goal = next(m for m in metrics if m["role"] == "goal")
    rule = data.get("stopping_rule") or {}
    ro = data.get("report_out") or {}
    target_n = rule.get("target_n") or 0
    n = goal.get("n") or 0
    breaches = sum(1 for m in metrics if m.get("status") == "Breached")
    final = ro.get("state") == "final"
    verdict = ro.get("bottom_line") if final else "Pending"
    role_name = {"goal": "Goal", "dnh": "Do-No-Harm", "context": "Context"}

    stats = [
        (goal.get("current") or "-", goal["name"], "blue"),
        (f"{n:,} / {target_n:,}", "Observations to N", "blue"),
        (str(breaches), "Do-no-harm breaches", "red" if breaches else "green"),
        (verdict, "Verdict", STATUS_COLOR.get(verdict, "blue")),
    ]
    rows = [[name_cell(m), e(role_name.get(m["role"], m["role"])), e(m.get("baseline")),
             e(m.get("target")), e(m.get("current") or "-"),
             e(f"{m.get('n') or 0:,} / {target_n:,}" if m["role"] == "goal" else "ongoing"),
             status(m.get("status") or "Tracking")] for m in metrics]
    tracking = table(["Metric", "Role", "Historical baseline", "Target / threshold",
                      "Current", "Observations", "Status"], rows, numeric=(4, 5))

    rule_text = rule.get("text") or (
        f"Target N = {target_n:,} goal-metric observations. Every reading before that point is "
        "progress tracking, not a verdict - no call is made until N is reached.")
    progress = bar(goal["name"], (n / target_n) if target_n else 0, f"{n:,} of {target_n:,}")

    audit = data.get("tag_audit") or []
    audit_html = table(["Element", "Pendo ID", "Result", "Notes"],
                       [[e(a.get("name")), e(a.get("id")), status(a.get("verdict", "")),
                         e(a.get("notes"))] for a in audit]) if audit else ""

    log = data.get("log") or []
    keys = [m["key"] for m in metrics]
    log_rows = [[e(i + 1), e(r.get("time"))] + [e(r.get("values", {}).get(k, "-")) for k in keys]
                + [status(r.get("flag", ""))] for i, r in enumerate(log)]
    log_html = table(["#", "Time"] + [m["name"] for m in metrics] + ["Flag"], log_rows,
                     numeric=tuple(range(2, 2 + len(keys)))) if log else ""

    if final:
        lines = "".join(f"<p>{e(x)}</p>" for x in ro.get("lines") or [])
        report = (callout(f"Bottom line: {verdict}", ro.get("summary", ""), STATUS_COLOR.get(verdict, ""))
                  + (f'<div class="body" style="margin-top:12px">{lines}</div>' if lines else ""))
    else:
        report = callout("Pending", f"{target_n:,} observations needed, {n:,} collected.")

    launch = data.get("launch") or {}
    launch_html = ""
    if launch:
        items = [("What shipped", launch.get("summary")), ("Surfaces", ", ".join(launch.get("surfaces") or [])),
                 ("Cohort / flag", launch.get("cohort")), ("Launched", short(data.get("launched")))]
        launch_html = '<dl class="kv">' + "".join(
            f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in items if v and v != "-") + "</dl>"

    parts = [
        hero(stats),
        section("Metrics", tracking),
        section("Stopping rule", callout("One evaluation, at N", rule_text) + progress),
        section("Report out", report),
        section("Launch", launch_html) if launch_html else "",
        section("Tag audit", audit_html) if audit_html else "",
        section("Monitoring log", log_html) if log_html else "",
    ]
    meta = "Rollout health" + (f" · updated {short(data['updated'])}" if data.get("updated") else "")
    return page(f"{data['feature']} Rollout Health", data.get("area") or "Launch monitor", meta, parts, root)


# --- adoption page -------------------------------------------------------------

def _progress(m, value):
    """Share of the way from baseline to target (0..1; the bar clamps)."""
    base = (m.get("baseline") or {}).get("value")
    target = m["target"]["value"]
    up = m.get("higher_better", True)
    if value is None:
        return 0.0
    if (value >= target) if up else (value <= target):
        return 1.0
    if base is None:
        # No starting point: show closeness to target instead.
        if up:
            return value / target if target else 0.0
        return target / value if value else 0.0
    if target == base:
        return 0.0
    return (value - base) / (target - base)


def render_adoption(data, root=None):
    import launch_monitor_lib as lib
    lib.refresh_statuses(data)
    metrics = data["metrics"]
    periods = sorted(data.get("readings") or {})
    latest_period = periods[-1] if periods else None
    cadence = data.get("cadence", "weekly")

    def current(m):
        return lib.latest_reading(data, m["key"])[1]

    primaries = [m for m in metrics if m["type"] == "primary"] or metrics
    stats = []
    for m in primaries[:3]:
        st = m.get("status")
        color = {"Hit target": "green", "On track": "green", "Behind": "amber", "Below target": "amber"}.get(st, "blue")
        stats.append((fmt(current(m), m["format"]), m["name"], color))
    judged = [m for m in metrics if m.get("status") in ("Hit target", "On track", "Behind", "Below target")]
    on_track = sum(1 for m in judged if m["status"] in ("Hit target", "On track"))
    if judged:
        stats.append((f"{on_track} / {len(judged)}", "On track or hit",
                      "green" if on_track == len(judged) else "amber"))
    else:
        stats.append(("Baseline", "Status", "blue"))

    rows = []
    for m in metrics:
        base = (m.get("baseline") or {}).get("value")
        val = current(m)
        rows.append([name_cell(m), e("Primary" if m["type"] == "primary" else "Outcome"),
                     e(fmt(base, m["format"])), e(m["target"].get("display") or fmt(m["target"]["value"], m["format"])),
                     e(fmt(val, m["format"])), e(fmt_delta(val, base, m["format"])),
                     status(m.get("status"))])
    scorecard = table(["Metric", "Type", "Baseline", "Target", "Current", "Change", "Status"],
                      rows, numeric=(2, 3, 4, 5))

    bars = "".join(
        bar(m["name"], _progress(m, current(m)),
            f"{fmt(current(m), m['format'])} · target {m['target'].get('display') or fmt(m['target']['value'], m['format'])}",
            {"Hit target": "green", "On track": "green", "Behind": "amber",
             "Below target": "amber"}.get(m.get("status"), "blue"))
        for m in metrics)

    reading_rows = [[e(lib.period_label(p, cadence))] + [e(fmt((data["readings"][p].get(m["key"]) or {}).get("value"), m["format"]))
                                     for m in metrics] for p in reversed(periods)]
    readings = table(["Period"] + [m["name"] for m in metrics], reading_rows,
                     numeric=tuple(range(1, len(metrics) + 1))) if periods else ""

    verdict = data.get("verdict") or {}
    read = (callout(f"Final read: {verdict.get('bottom_line', '')}", verdict.get("summary", ""))
            if verdict else callout(lib.period_label(latest_period, cadence) if latest_period else "Baseline",
                                    data.get("assessment") or "Baseline set. First refresh pending."))

    sched = data.get("schedule") or {}
    sched_items = [("Refreshes", sched.get("cron_human")), ("Next refresh", short(sched.get("next_run"))),
                   ("Ends", short(sched.get("expires"))), ("Schedule", sched.get("cron_id")),
                   ("Launched", short(data.get("launched")))]
    sched_html = '<dl class="kv">' + "".join(
        f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in sched_items if v and v != "-") + "</dl>"

    defs = table(["Metric", "Defined in", "Baseline", "Target date", "Source", "Query"],
                 [[e(m["name"]), e(m.get("source_ref")),
                   e((m.get("baseline") or {}).get("window") or (m.get("baseline") or {}).get("method")),
                   e(short(lib.target_date(data, m).isoformat())),
                   e(m["query"]["source"]), e(m["query"]["spec"])] for m in metrics])

    parts = [
        hero(stats),
        section("Read", read),
        section("Scorecard", scorecard),
        section("Progress to target", bars),
        section("Readings", readings) if readings else "",
        section("Schedule", sched_html),
        section("Definitions", defs),
    ]
    meta = (f"Adoption scorecard · {lib.period_label(latest_period, cadence)}" if latest_period
            else "Adoption scorecard · baseline")
    return page(f"{data['feature']} Adoption", data.get("area") or "Launch monitor", meta, parts, root)


def render(data, root=None):
    return render_rollout(data, root) if data["kind"] == "rollout" else render_adoption(data, root)
