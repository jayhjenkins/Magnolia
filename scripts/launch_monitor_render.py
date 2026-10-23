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
    "Breached": "red", "Revert / investigate": "red", "Needs recompute": "amber",
    "normal": "green", "elevated": "amber", "escalate": "red",
    # tag-audit results
    "Verified": "green", "Corrected": "amber", "Replaced": "blue", "New only": "muted", "Wrong scope": "amber", "Broken": "red",
}
# Verdicts are long; the stat tile gets the short form.
VERDICT_TILE = {"Short of target - investigate": "Short of target", "Revert / investigate": "Revert",
                "Hold, gather more data": "Hold"}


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
.stat .num.word {{ font-size:24px; line-height:1.2; }}
.stat .num.green {{ color:var(--green); }} .stat .num.amber {{ color:var(--amber); }} .stat .num.red {{ color:var(--red); }}
.stat .cap {{ font-size:12px; font-weight:600; letter-spacing:.04em; text-transform:uppercase; color:var(--muted); margin-top:6px; }}
.callout {{ padding:16px 20px; background:var(--bg); border-radius:10px; }}
.callout + .callout {{ margin-top:12px; }}
.callout-title {{ font-size:12px; font-weight:700; text-transform:uppercase; letter-spacing:.06em; color:var(--blue); margin-bottom:6px; }}
.callout p {{ font-size:13px; }}
.callout.red .callout-title {{ color:var(--red); }} .callout.green .callout-title {{ color:var(--green); }}
.callout.amber .callout-title {{ color:var(--amber); }}
.notes {{ margin-top:20px; }}
.sub {{ font-size:12px; font-weight:700; letter-spacing:.06em; text-transform:uppercase; color:var(--muted); margin:24px 0 8px; }}
.sub:first-child {{ margin-top:0; }}
.qa {{ display:grid; grid-template-columns:240px 1fr; gap:16px; padding:14px 0; border-bottom:1px solid var(--line); font-size:14px; }}
.qa:last-child {{ border-bottom:none; }}
.qa .q {{ font-weight:700; }}
.qa .a .status {{ font-size:13px; margin-right:8px; }}
.qa .a .status.ink {{ color:var(--ink); }}
ol.steps {{ font-size:14px; max-width:780px; padding-left:20px; }}
ol.steps li {{ padding:4px 0; }}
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
  .qa {{ grid-template-columns:1fr; gap:4px; }}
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
    def num_class(num, color):
        # Words (a verdict, "Baseline") get a smaller size than figures
        return f"{color} word" if re.search(r"[A-Za-z]{3}", str(num)) else color
    tiles = "".join(
        f'<div class="stat"><div class="num {num_class(num, color)}">{e(num)}</div><div class="cap">{e(cap)}</div></div>'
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

def headline(m):
    """Short value for a stat tile: the metric's `headline`, else `current`
    up to its first parenthetical."""
    return m.get("headline") or (m.get("current") or "-").split(" (")[0]


def notes_html(notes):
    return '<div class="notes">' + "".join(
        callout(n.get("title", "Note"), n.get("text", ""), n.get("tone", "")) for n in notes) + "</div>"


def ref_tables(tables):
    return "".join(f'<div class="sub">{e(t.get("title", ""))}</div>'
                   + table(t["head"], [[e(c) for c in r] for r in t["rows"]],
                           numeric=tuple(t.get("numeric") or ()))
                   for t in tables)


def report_html(ro, verdict, target_n, n, unit="observations"):
    outcomes = ro.get("outcomes") or []
    outcomes_html = ('<div class="sub">Possible outcomes</div>' + '<div class="notes">' + "".join(
        f'<div class="qa"><div class="q"><span class="status {STATUS_COLOR.get(o.get("name"), "ink")}">'
        f'{e(o.get("name"))}</span></div><div class="a">{e(o.get("when", ""))}</div></div>'
        for o in outcomes) + "</div>") if outcomes else ""
    if ro.get("state") != "final":
        return callout("Pending", ro.get("summary") or f"{target_n:,} {unit} needed, {n:,} collected.") + outcomes_html
    out = [callout(f"Bottom line: {verdict}", ro.get("summary", ""), STATUS_COLOR.get(verdict, ""))]
    qs = ro.get("questions") or []
    if qs:
        out.append('<div class="notes">' + "".join(
            f'<div class="qa"><div class="q">{e(q["q"])}</div><div class="a">'
            f'<span class="status {q.get("tone") or "ink"}">{e(q["a"])}</span>{e(q.get("detail", ""))}</div></div>'
            for q in qs) + "</div>")
    comp = ro.get("comparison")
    if comp:
        out.append(f'<div class="sub">{e(comp.get("title", "Comparison"))}</div>'
                   + table(comp["head"], [[e(c) for c in r] for r in comp["rows"]]))
    steps = ro.get("next_steps") or ro.get("lines") or []
    if steps:
        label = "Next steps" if ro.get("next_steps") else "Detail"
        out.append(f'<div class="sub">{label}</div><ol class="steps">'
                   + "".join(f"<li>{e(x)}</li>" for x in steps) + "</ol>")
    return "".join(out)


def render_rollout(data, root=None):
    metrics = data["metrics"]
    goal = next(m for m in metrics if m["role"] == "goal")
    guards = [m for m in metrics if m["role"] != "goal"]
    rule = data.get("stopping_rule") or {}
    ro = data.get("report_out") or {}
    target_n = rule.get("target_n") or 0
    unit = rule.get("unit") or "observations"
    n = goal.get("n") or 0
    breaches = sum(1 for m in metrics if m.get("status") == "Breached")
    final = ro.get("state") == "final"
    verdict = ro.get("bottom_line") if final else "Pending"

    stats = [
        (headline(goal), goal["name"], STATUS_COLOR.get(goal.get("status"), "blue")
         if goal.get("status") in ("Hit target", "Short of target", "Breached") else "blue"),
        (f"{n:,} / {target_n:,}", f"{unit.capitalize()} to N", "blue"),
        (str(breaches), "Do-no-harm breaches", "red" if breaches else "green"),
        (VERDICT_TILE.get(verdict, verdict), "Verdict", STATUS_COLOR.get(verdict, "blue")),
    ]

    goal_table = table(["Metric", "Historical baseline", "Target", "Current", "Observations", "Status"],
                       [[name_cell(goal), e(goal.get("baseline")), e(goal.get("target")),
                         e(goal.get("current") or "-"), e(f"{n:,} / {target_n:,}"),
                         status(goal.get("status") or "Tracking")]], numeric=(3, 4))
    def guard_table(ms, head):
        return ('<div class="sub">' + e(head) + "</div>" + table(
            ["Metric", "Historical baseline", "Threshold", "Current", "Status"],
            [[name_cell(m), e(m.get("baseline")), e(m.get("target")), e(m.get("current") or "-"),
              status(m.get("status") or "Normal")] for m in ms], numeric=(3,))) if ms else ""
    metrics_html = ('<div class="sub">Goal</div>' + goal_table
                    + guard_table([m for m in guards if m["role"] == "dnh"], "Do-no-harm")
                    + guard_table([m for m in guards if m["role"] == "context"], "Context")
                    + (notes_html(data["notes"]) if data.get("notes") else "")
                    + ref_tables(data.get("reference_tables") or []))

    rule_text = rule.get("text") or (
        f"Target N = {target_n:,} goal-metric observations. Every reading before that point is "
        "progress tracking, not a verdict - no call is made until N is reached.")
    reached = target_n and n >= target_n
    rule_html = callout("N reached" if reached else "One evaluation, at N", rule_text, "green" if reached else "")
    if not reached:
        rule_html += bar(goal["name"], (n / target_n) if target_n else 0, f"{n:,} of {target_n:,} {unit}")

    audit = data.get("tag_audit") or []
    audit_html = table(["Element", "Pendo ID", "Result", "Notes"],
                       [[e(a.get("name")), e(a.get("id")), status(a.get("verdict", "")),
                         e(a.get("notes"))] for a in audit]) if audit else ""

    log = data.get("log") or []
    keys = [m["key"] for m in metrics]
    with_notes = any(r.get("note") for r in log)
    log_rows = [[e(i + 1), e(r.get("time"))] + [e(r.get("values", {}).get(k, "-")) for k in keys]
                + [status(r.get("flag", ""))] + ([e(r.get("note", ""))] if with_notes else [])
                for i, r in enumerate(log)]
    log_html = table(["#", "Time"] + [m["name"] for m in metrics] + ["Flag"] + (["Note"] if with_notes else []),
                     log_rows, numeric=tuple(range(2, 2 + len(keys)))) if log else ""

    launch = data.get("launch") or {}
    launch_html = ""
    if launch:
        items = [("What shipped", launch.get("summary")), ("Surfaces", ", ".join(launch.get("surfaces") or [])),
                 ("Cohort / flag", launch.get("cohort")), ("Launched", short(data.get("launched")))]
        launch_html = '<dl class="kv">' + "".join(
            f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in items if v and v != "-") + "</dl>"

    history = data.get("history") or []
    history_html = table(["Date", "Change"], [[e(h.get("date")), e(h.get("text"))] for h in history]) if history else ""
    appendix = data.get("appendix") or []

    parts = [
        hero(stats),
        section("Report out", report_html(ro, verdict, target_n, n, unit)),
        section("Metrics", metrics_html),
        section("Stopping rule", rule_html),
        section("Launch", launch_html) if launch_html else "",
        section("Tag audit", audit_html) if audit_html else "",
        section("Monitoring log", log_html) if log_html else "",
        section("Revision history", history_html) if history_html else "",
        section("Lessons", notes_html(appendix)) if appendix else "",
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
