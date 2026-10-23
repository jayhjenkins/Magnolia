import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import cron_lib  # noqa: E402


def test_auto_dispatch_uses_headless_env(monkeypatch):
    # Cron dispatch goes through task_server._spawn_task_dispatch (the
    # scheduler's dispatch_fn); execute_job no longer spawns on its own.
    import task_server
    seen = {}
    monkeypatch.setattr(task_server.platform_lib, "headless_claude_env",
                        lambda: {"PATH": "SENTINEL"})

    def fake_popen(cmd, **k):
        seen["env"] = k.get("env")

        class P:
            pass

        return P()

    monkeypatch.setattr(task_server.subprocess, "Popen", fake_popen)
    task_server._spawn_task_dispatch("TASK-9999")
    assert seen["env"]["PATH"] == "SENTINEL"  # no hand-rolled colon PATH


def _isolate_jobs(monkeypatch, tmp_path):
    (tmp_path / "_counter").write_text("1")
    monkeypatch.setattr(cron_lib, "JOBS_FILE", str(tmp_path / "jobs.json"))
    monkeypatch.setattr(cron_lib, "COUNTER_FILE", str(tmp_path / "_counter"))


def test_template_carries_task_type_and_output_format(monkeypatch, tmp_path):
    _isolate_jobs(monkeypatch, tmp_path)
    job = cron_lib.create_job("Scorecard", "0 13 * * 1", "Mondays", {
        "title": "Refresh {date}", "queue": "agent", "domain": "metrics",
        "task_type": "adoption-scorecard-refresh", "output_format": "html"})
    assert job["task_template"]["task_type"] == "adoption-scorecard-refresh"
    assert job["task_template"]["output_format"] == "html"

    import task_lib
    seen = {}
    monkeypatch.setattr(task_lib, "create_task",
                        lambda **k: (seen.update(k), ("TASK-0001", "p"))[1])
    cron_lib.execute_job(job)
    assert seen["task_type"] == "adoption-scorecard-refresh"
    assert seen["output_format"] == "html"


def test_template_without_routing_fields_passes_none(monkeypatch, tmp_path):
    _isolate_jobs(monkeypatch, tmp_path)
    job = cron_lib.create_job("Plain", "0 13 * * 1", "Mondays", {"title": "t"})
    assert "task_type" not in job["task_template"]
    import task_lib
    seen = {}
    monkeypatch.setattr(task_lib, "create_task",
                        lambda **k: (seen.update(k), ("TASK-0001", "p"))[1])
    cron_lib.execute_job(job)
    assert seen["task_type"] is None and seen["output_format"] is None


def test_invalid_output_format_rejected(monkeypatch, tmp_path):
    _isolate_jobs(monkeypatch, tmp_path)
    import pytest
    with pytest.raises(ValueError):
        cron_lib.create_job("Bad", "0 13 * * 1", "Mondays",
                            {"title": "t", "output_format": "pdf"})


def test_edit_without_routing_fields_keeps_them(monkeypatch, tmp_path):
    # The Schedules edit form doesn't show task_type/output_format/tags; a save
    # merges the template, so they survive.
    _isolate_jobs(monkeypatch, tmp_path)
    job = cron_lib.create_job("Scorecard", "0 13 * * 1", "Mondays", {
        "title": "t", "task_type": "adoption-scorecard-refresh", "output_format": "html"})
    cron_lib.update_job(job["id"], {"cron_expr": "0 14 * * 1",
                                    "task_template": {"title": "new", "queue": "agent"}})
    tpl = cron_lib.get_job(job["id"])["task_template"]
    assert tpl["task_type"] == "adoption-scorecard-refresh"
    assert tpl["output_format"] == "html"
    assert job["id"] in tpl["tags"]
