import json
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import html_artifact_lib  # noqa: E402
import launch_monitor_lib as lib  # noqa: E402
import launch_monitor_render as render  # noqa: E402

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "launch_monitor")


def fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return json.load(f)


def _adoption_with_readings():
    d = fixture("adoption.json")
    lib.record_adoption(d, "2026-10-05", {"adopters": {"value": 120}, "completion": {"value": 0.6}})
    lib.record_adoption(d, "2026-10-12", {"adopters": {"value": 135}, "completion": {"value": 0.64}})
    d["assessment"] = "Builders are up 35 over baseline and ahead of the line to 200."
    d["schedule"] = {"cron_id": "CRON-0042", "cron_human": "Every Monday at 9:00am",
                     "next_run": "2026-10-26T13:00:00Z", "expires": "2027-01-07T00:00:00Z"}
    return d


@pytest.fixture(params=["rollout", "adoption"])
def page(request):
    data = fixture("rollout.json") if request.param == "rollout" else _adoption_with_readings()
    return render.render(data)


def test_contract(page):
    assert page.startswith("<!DOCTYPE html>")
    assert re.search(r"<title>[^<]+</title>", page)
    assert "@media (max-width:720px)" in page
    assert "@media print" in page
    assert "—" not in page  # no em dashes
    assert page.isascii() or "·" in page  # middle dot is the only allowed non-ASCII


def test_style_never_list(page):
    low = page.lower()
    for banned in ("pill", "chip", "badge", "gradient", "prefers-color-scheme", "animation", "@keyframes"):
        assert banned not in low, banned
    assert "<script" not in low  # no network, no JS needed
    assert "http://" not in low and "https://" not in low  # fully self-contained


def test_readable_text(page):
    text = html_artifact_lib.html_to_text(page)
    assert "Sample Forms" in text


def test_palette_from_profile_style_file(tmp_path, monkeypatch):
    import profile_lib
    style = tmp_path / "html.md"
    style.write_text("Palette\n--blue #123456 (accent)\n--green #0a0b0c\n")
    monkeypatch.setattr(profile_lib, "voice_path", lambda ch, root=None: str(style))
    pal = render.palette()
    assert pal["blue"] == "#123456" and pal["green"] == "#0a0b0c"
    assert pal["ink"] == render.DEFAULT_PALETTE["ink"]  # unset token falls back
    assert "--blue:#123456" in render.render(fixture("rollout.json"))


def test_palette_falls_back_without_profile(tmp_path, monkeypatch):
    import profile_lib
    monkeypatch.setattr(profile_lib, "voice_path", lambda ch, root=None: str(tmp_path / "missing.md"))
    assert render.palette(root=str(tmp_path)) == render.DEFAULT_PALETTE


def test_rollout_shows_tracking_table_and_pending():
    out = render.render(fixture("rollout.json"))
    for col in ("Historical baseline", "Target / threshold", "Observations"):
        assert col in out
    assert "1,000 observations needed, 400 collected" in out
    assert 'class="status blue">Tracking' in out


def test_rollout_final_report():
    d = fixture("rollout.json")
    d["report_out"] = {"state": "final", "bottom_line": "Revert / investigate",
                       "summary": "Rage clicks breached.", "lines": ["Goal: CI 66-70%"]}
    out = render.render(d)
    assert "Bottom line: Revert / investigate" in out and "callout red" in out


def test_adoption_scorecard_content():
    out = render.render(_adoption_with_readings())
    assert "Weekly forms builders" in out
    assert "+35" in out  # change vs baseline
    assert "CRON-0042" in out
    assert "Not yet measurable" not in out
    assert 'class="bar' in out


def test_adoption_labels_periods_as_ranges():
    out = render.render(_adoption_with_readings())
    assert "Oct 12-18, 2026" in out


def test_progress_bar_lower_is_better_without_baseline():
    m = {"higher_better": False, "baseline": {"method": "none", "value": None},
         "target": {"value": 2.0}}
    assert render._progress(m, 5.0) == pytest.approx(0.4)
    assert render._progress(m, 1.5) == 1.0
    m2 = {"higher_better": True, "baseline": {"value": 3.0}, "target": {"value": 3.0}}
    assert render._progress(m2, 2.0) == 0.0
