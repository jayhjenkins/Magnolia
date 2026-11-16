import copy
import json
import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import launch_monitor_lib as lib  # noqa: E402

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "launch_monitor")


@pytest.fixture(autouse=True)
def _no_real_programs(tmp_path, monkeypatch):
    # `record` / `stop` sync a linked did-it-work program; keep every test off
    # the real datasets/programs.
    monkeypatch.setattr(lib, "PROGRAMS_ROOT", str(tmp_path / "programs-root"))


def fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return json.load(f)


def test_fixtures_validate():
    assert lib.validate(fixture("rollout.json")) == []
    assert lib.validate(fixture("adoption.json")) == []


def test_rollout_needs_one_goal_and_stated_baselines():
    d = fixture("rollout.json")
    d["metrics"][1]["role"] = "goal"
    d["metrics"][0]["baseline"] = ""
    errs = lib.validate(d)
    assert any("exactly one goal" in x for x in errs)
    assert any("baseline must be stated" in x for x in errs)


def test_adoption_requires_query_recipe_and_source():
    d = fixture("adoption.json")
    del d["metrics"][0]["query"]
    d["metrics"][1]["source_ref"] = ""
    errs = lib.validate(d)
    assert any("query.source" in x for x in errs)
    assert any("source_ref" in x for x in errs)


def test_last_closed_period():
    # Thursday Oct 22 2026 -> last closed week starts Mon Oct 12
    assert lib.last_closed_period("weekly", "2026-10-22") == date(2026, 10, 12)
    assert lib.last_closed_period("weekly", "2026-10-19") == date(2026, 10, 12)
    assert lib.last_closed_period("monthly", "2026-10-22") == date(2026, 9, 1)


def test_record_adoption_merges_and_sets_first_period_baseline():
    d = fixture("adoption.json")
    lib.record_adoption(d, "2026-10-05", {"adopters": {"value": 120}, "completion": {"value": 0.6}})
    assert d["metrics"][1]["baseline"]["value"] == 0.6
    assert "2026-10-05" in d["metrics"][1]["baseline"]["window"]
    lib.record_adoption(d, "2026-10-12", {"adopters": {"value": 130}})
    # re-run of the same period merges; earlier period untouched
    lib.record_adoption(d, "2026-10-12", {"adopters": {"value": 131}})
    assert d["readings"]["2026-10-05"]["adopters"]["value"] == 120
    assert d["readings"]["2026-10-12"]["adopters"]["value"] == 131
    assert d["metrics"][1]["baseline"]["value"] == 0.6  # baseline set once


def test_record_rejects_unlabelled_drift():
    d = fixture("adoption.json")
    lib.record_adoption(d, "2026-10-05", {"adopters": {"value": 100}})
    with pytest.raises(ValueError, match="DRIFT"):
        lib.record_adoption(d, "2026-10-12", {"adopters": {"value": 250}})
    warns = lib.record_adoption(d, "2026-10-12", {"adopters": {
        "value": 250, "notes": "METHODOLOGY CHANGE: feature re-tagged"}})
    assert warns and "DRIFT" in warns[0]


def test_record_rejects_unknown_keys():
    with pytest.raises(ValueError):
        lib.record_adoption(fixture("adoption.json"), "2026-10-05", {"nope": {"value": 1}})


def test_adoption_status():
    d = fixture("adoption.json")
    m = d["metrics"][0]  # baseline 100 at Oct 1 -> target 200 at Dec 30
    assert lib.adoption_status(d, m) == "Not yet measurable"
    d["readings"] = {"2026-11-16": {"adopters": {"value": 160}}}  # ~51% elapsed, expected ~151
    assert lib.adoption_status(d, m) == "On track"
    d["readings"] = {"2026-11-16": {"adopters": {"value": 120}}}
    assert lib.adoption_status(d, m) == "Behind"
    d["readings"] = {"2026-11-16": {"adopters": {"value": 205}}}
    assert lib.adoption_status(d, m) == "Hit target"


def test_adoption_status_lower_is_better():
    d = fixture("adoption.json")
    m = copy.deepcopy(d["metrics"][0])
    m.update(higher_better=False, baseline={"method": "pre-launch", "value": 10},
             target={"value": 5, "date": "2026-12-30"})
    d["metrics"][0] = m
    d["readings"] = {"2026-12-28": {"adopters": {"value": 4}}}
    assert lib.adoption_status(d, m) == "Hit target"


def test_record_rollout_appends_and_syncs_table():
    d = fixture("rollout.json")
    lib.record_rollout(d, {"time": "2026-10-03 09:00", "flag": "elevated",
                           "metrics": {"completion": {"current": "66.0%", "n": 520},
                                       "rage": {"current": "1.4%", "status": "Normal"}}})
    assert len(d["log"]) == 2 and d["log"][-1]["flag"] == "elevated"
    goal = d["metrics"][0]
    assert goal["current"] == "66.0%" and goal["n"] == 520
    # same time = re-run replaces that row only
    lib.record_rollout(d, {"time": "2026-10-03 09:00", "flag": "normal",
                           "metrics": {"completion": {"current": "66.1%", "n": 521}}})
    assert len(d["log"]) == 2 and d["log"][0]["time"] == "2026-10-02 09:00"
    with pytest.raises(ValueError):
        lib.record_rollout(d, {"time": "x", "flag": "panic", "metrics": {}})


def test_schedule_spec_utc_conversion(monkeypatch):
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo
    monkeypatch.setattr(lib, "_tz", lambda: (ZoneInfo("America/New_York"), "America/New_York"))
    expr, human = lib.schedule_spec("weekly", 9, now=datetime(2026, 10, 22, tzinfo=timezone.utc))
    assert expr == "0 13 * * 1"
    assert human.startswith("Every Monday at 9:00am") and "(13:00 UTC)" in human
    expr, _ = lib.schedule_spec("monthly", 9, now=datetime(2026, 10, 22, tzinfo=timezone.utc))
    assert expr == "0 13 2 * *"


def test_schedule_adoption_creates_routed_cron(monkeypatch, tmp_path):
    import cron_lib
    (tmp_path / "_counter").write_text("41")
    monkeypatch.setattr(cron_lib, "JOBS_FILE", str(tmp_path / "jobs.json"))
    monkeypatch.setattr(cron_lib, "COUNTER_FILE", str(tmp_path / "_counter"))
    path = tmp_path / "adoption-scorecard_sample-forms.json"
    path.write_text(json.dumps(fixture("adoption.json")))
    job = lib.schedule_adoption(str(path))
    tpl = job["task_template"]
    assert tpl["task_type"] == lib.WORKER_TASK_TYPE and tpl["output_format"] == "html"
    assert tpl["queue"] == "agent" and "adoption-scorecard_sample-forms.json" in tpl["description"]
    # latest target date is launch+90d (Dec 30) -> expires a week after
    assert job["expires"].startswith("2027-01-0")
    saved = json.loads(path.read_text())
    assert saved["schedule"]["cron_id"] == job["id"]
    with pytest.raises(ValueError, match="already scheduled"):
        lib.schedule_adoption(str(path))
    lib.stop_schedule(str(path))
    lib.stop_schedule(str(path))  # idempotent: never toggles back on
    assert cron_lib.get_job(job["id"])["enabled"] is False
    assert json.loads(path.read_text())["schedule"]["stopped"] is True


def test_cli_record_and_render(tmp_path):
    path = tmp_path / "adoption-scorecard_sample-forms.json"
    path.write_text(json.dumps(fixture("adoption.json")))
    vals = tmp_path / "v.json"
    vals.write_text(json.dumps({"adopters": {"value": 120}}))
    assert lib.main(["record", "--data", str(path), "--values", str(vals), "--period", "2026-10-05"]) == 0
    assert lib.main(["render", "--data", str(path)]) == 0
    assert (tmp_path / "adoption-scorecard_sample-forms.html").exists()
    assert lib.main(["validate", "--data", str(path)]) == 0


def test_first_period_baseline_reads_baseline_then_tracks_from_there():
    d = fixture("adoption.json")
    m = d["metrics"][1]  # first-period, target 0.7 by launch+90d (Dec 30)
    lib.record_adoption(d, "2026-10-12", {"completion": {"value": 0.6}})
    assert m["baseline"]["period"] == "2026-10-12"
    assert m["status"] == "Baseline"
    lib.record_adoption(d, "2026-10-19", {"completion": {"value": 0.61}})
    assert m["status"] == "On track"  # line starts at Oct 12, not launch
    lib.record_adoption(d, "2026-11-30", {"completion": {"value": 0.61}})
    assert m["status"] == "Behind"


def test_period_label():
    assert lib.period_label("2026-10-12") == "Oct 12-18, 2026"
    assert lib.period_label("2026-09-28") == "Sep 28-Oct 4, 2026"
    assert lib.period_label("2026-09-01", "monthly") == "Sep 2026"


def test_save_recomputes_stale_status(tmp_path):
    d = fixture("adoption.json")
    lib.record_adoption(d, "2026-10-12", {"completion": {"value": 0.6}})
    d["metrics"][1]["status"] = "Behind"  # stale, e.g. hand-edited
    path = tmp_path / "a.json"
    lib.save(str(path), d)
    assert json.loads(path.read_text())["metrics"][1]["status"] == "Baseline"
    assert d["readings"]["2026-10-12"]["completion"]["computed_at"].endswith("Z")


def test_half_hour_timezone_keeps_minutes(monkeypatch):
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo
    monkeypatch.setattr(lib, "_tz", lambda: (ZoneInfo("Asia/Kolkata"), "Asia/Kolkata"))
    expr, human = lib.schedule_spec("weekly", 9, now=datetime(2026, 10, 22, tzinfo=timezone.utc))
    assert expr == "30 3 * * 1" and "(03:30 UTC)" in human


def test_partial_launch_week_is_not_the_baseline():
    d = fixture("adoption.json")
    d["launched"] = "2026-10-21"  # a Wednesday
    lib.record_adoption(d, "2026-10-19", {"completion": {"value": 0.4}})
    assert d["metrics"][1]["baseline"]["value"] is None
    lib.record_adoption(d, "2026-10-26", {"completion": {"value": 0.6}})
    assert d["metrics"][1]["baseline"]["value"] == 0.6


def test_rerecording_baseline_period_corrects_baseline():
    d = fixture("adoption.json")
    lib.record_adoption(d, "2026-10-05", {"completion": {"value": 0.10}})
    lib.record_adoption(d, "2026-10-05", {"completion": {"value": 0.11}})
    assert d["metrics"][1]["baseline"]["value"] == 0.11


def test_no_baseline_reads_below_target():
    d = fixture("adoption.json")
    d["metrics"][1]["baseline"] = {"method": "none", "value": None}
    lib.record_adoption(d, "2026-10-05", {"completion": {"value": 0.5}})
    assert d["metrics"][1]["status"] == "Below target"


def test_non_numeric_value_rejected():
    with pytest.raises(ValueError, match="must be a number"):
        lib.record_adoption(fixture("adoption.json"), "2026-10-05", {"completion": {"value": "64%"}})


def test_drift_ignores_errored_priors():
    d = fixture("adoption.json")
    lib.record_adoption(d, "2026-10-05", {"adopters": {"value": 100}})
    lib.record_adoption(d, "2026-10-12", {"adopters": {"value": 5, "status": "error"}})
    lib.record_adoption(d, "2026-10-19", {"adopters": {"value": 110}})  # compared to 100, no drift


def test_adoption_verdict_validated():
    d = fixture("adoption.json")
    d["verdict"] = {"bottom_line": "Great", "summary": "x"}
    assert any("verdict.bottom_line" in x for x in lib.validate(d))


def test_reschedule_after_stop(monkeypatch, tmp_path):
    import cron_lib
    (tmp_path / "_counter").write_text("1")
    monkeypatch.setattr(cron_lib, "JOBS_FILE", str(tmp_path / "jobs.json"))
    monkeypatch.setattr(cron_lib, "COUNTER_FILE", str(tmp_path / "_counter"))
    path = tmp_path / "a.json"
    path.write_text(json.dumps(fixture("adoption.json")))
    first = lib.schedule_adoption(str(path))
    lib.stop_schedule(str(path))
    second = lib.schedule_adoption(str(path))
    assert second["id"] != first["id"]


def test_record_rollout_keeps_row_note():
    d = fixture("rollout.json")
    lib.record_rollout(d, {"time": "t2", "flag": "normal", "note": "concentration flag",
                           "metrics": {"completion": {"current": "65%"}}})
    assert d["log"][-1]["note"] == "concentration flag"


def test_record_refreshes_next_run(monkeypatch, tmp_path):
    import cron_lib
    (tmp_path / "_counter").write_text("1")
    monkeypatch.setattr(cron_lib, "JOBS_FILE", str(tmp_path / "jobs.json"))
    monkeypatch.setattr(cron_lib, "COUNTER_FILE", str(tmp_path / "_counter"))
    path = tmp_path / "a.json"
    path.write_text(json.dumps(fixture("adoption.json")))
    job = lib.schedule_adoption(str(path))
    cron_lib.update_job(job["id"], {"next_run": "2099-01-05T13:00:00Z"})  # cron fired, moved on
    d = json.loads(path.read_text())
    lib.refresh_schedule(d)
    assert d["schedule"]["next_run"] == "2099-01-05T13:00:00Z"
    lib.stop_schedule(str(path))
    d = json.loads(path.read_text())
    lib.refresh_schedule(d)  # stopped: stays None
    assert d["schedule"]["next_run"] is None
