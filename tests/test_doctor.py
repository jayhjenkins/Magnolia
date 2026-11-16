import os

import doctor


def test_probe_which_ok(monkeypatch):
    monkeypatch.setattr(doctor.shutil, "which", lambda n: "/usr/bin/" + n)
    cap = doctor.probe_which("pandoc")
    assert cap["kind"] == "local"
    assert cap["status"] == "ok"
    assert "remedy" not in cap


def test_probe_which_missing(monkeypatch):
    monkeypatch.setattr(doctor.shutil, "which", lambda n: None)
    cap = doctor.probe_which("qmd", remedy="brew install qmd")
    assert cap["status"] == "missing"
    assert cap["remedy"] == "brew install qmd"


def test_probe_python_deps_all_present(monkeypatch):
    monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda n: object())
    cap = doctor.probe_python_deps(["ruamel.yaml", "otterai"])
    assert cap["status"] == "ok"


def test_probe_python_deps_missing(monkeypatch):
    monkeypatch.setattr(doctor.importlib.util, "find_spec",
                        lambda n: None if n == "otterai" else object())
    cap = doctor.probe_python_deps(["ruamel.yaml", "otterai"])
    assert cap["status"] == "degraded"
    assert "otterai" in cap["missing"]


def test_probe_python_deps_handles_find_spec_raising(monkeypatch):
    def fake_find_spec(n):
        if n == "ruamel.yaml":
            raise ModuleNotFoundError("No module named 'ruamel'")
        return object()
    monkeypatch.setattr(doctor.importlib.util, "find_spec", fake_find_spec)
    cap = doctor.probe_python_deps(["ruamel.yaml", "json"])
    assert cap["status"] == "degraded"
    assert "ruamel.yaml" in cap["missing"]


def test_probe_server_down(monkeypatch):
    # nothing listening on this port
    cap = doctor.probe_server(port=59999)
    assert cap["kind"] == "service"
    assert cap["status"] == "down"
    assert cap["port"] == 59999


def test_probe_transcript_not_expected(tmp_path):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text("transcript:\n  provider: none\n")
    cap = doctor.probe_transcript(root=str(tmp_path))
    assert cap["status"] == "not_expected"


def test_probe_transcript_needs_reauth_when_no_session(tmp_path, monkeypatch):
    # Deps present (Playwright + otterai installed) but no saved session yet.
    monkeypatch.setattr(doctor, "_dep_missing", lambda m: False)
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text("transcript:\n  provider: otter\n")
    cap = doctor.probe_transcript(root=str(tmp_path))
    assert cap["provider"] == "otter"
    assert cap["status"] == "needs_reauth"  # no session.json present


def test_probe_transcript_otter_needs_setup_when_deps_missing(tmp_path, monkeypatch):
    # The Otter feed needs the transcript extras (Playwright + otterai) installed
    # before otter_auth.py can even run. The Doctor must surface that as a setup
    # step, NOT send the user to re-auth against a script that will crash on import.
    monkeypatch.setattr(doctor, "_dep_missing", lambda m: m in ("playwright", "otterai"))
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text("transcript:\n  provider: otter\n")
    cap = doctor.probe_transcript(root=str(tmp_path))
    assert cap["provider"] == "otter"
    assert cap["status"] == "needs_setup"
    assert "requirements-transcript.txt" in cap.get("remedy", "")
    assert "playwright" in cap.get("missing", [])


def test_probe_transcript_otter_external_feed_ok_by_marker(tmp_path, monkeypatch):
    # An adopted (external) Otter feed is verified by OUTPUT MARKER, not by a
    # Playwright/otterai dep probe — the extras may live only in the prior
    # install's venv. A present otter_sync.log means the feed is running.
    monkeypatch.setattr(doctor, "_dep_missing", lambda m: True)  # deps ABSENT
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text(
        "transcript:\n  provider: otter\n  external_feed: true\n")
    st = tmp_path / "profile" / "transcript"
    st.mkdir(parents=True)
    (st / "otter_sync.log").write_text("2026-07-01  INFO  synced\n")
    cap = doctor.probe_transcript(root=str(tmp_path))
    assert cap["provider"] == "otter"
    assert cap["status"] == "ok"


def test_probe_transcript_otter_external_feed_no_marker_needs_reauth(tmp_path, monkeypatch):
    monkeypatch.setattr(doctor, "_dep_missing", lambda m: True)
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text(
        "transcript:\n  provider: otter\n  external_feed: true\n")
    cap = doctor.probe_transcript(root=str(tmp_path))
    assert cap["status"] == "needs_reauth"  # no marker yet


def test_probe_transcript_otter_no_external_flag_still_needs_setup(tmp_path, monkeypatch):
    # external_feed absent/false → the existing dep check runs UNCHANGED.
    monkeypatch.setattr(doctor, "_dep_missing", lambda m: m in ("playwright", "otterai"))
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text(
        "transcript:\n  provider: otter\n")
    cap = doctor.probe_transcript(root=str(tmp_path))
    assert cap["status"] == "needs_setup"
    assert "playwright" in cap.get("missing", [])


def test_probe_transcript_granola_no_marker_needs_reauth(tmp_path):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text("transcript:\n  provider: granola\n")
    cap = doctor.probe_transcript(root=str(tmp_path))
    assert cap["provider"] == "granola"
    assert cap["status"] == "needs_reauth"
    assert "mcp-signup" in cap.get("detail", "")


def test_probe_transcript_granola_with_marker_ok(tmp_path):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text("transcript:\n  provider: granola\n")
    st = tmp_path / "profile" / "transcript"
    st.mkdir(parents=True)
    (st / "granola_downloaded.json").write_text("{}")
    cap = doctor.probe_transcript(root=str(tmp_path))
    assert cap["status"] == "ok"


def _granola_status(tmp_path, **status):
    import json
    (tmp_path / "profile").mkdir(exist_ok=True)
    (tmp_path / "profile" / "integrations.yaml").write_text("transcript:\n  provider: granola\n")
    st = tmp_path / "profile" / "transcript"
    st.mkdir(parents=True, exist_ok=True)
    (st / "granola_status.json").write_text(json.dumps(status))
    return st


def _ago(hours):
    from datetime import datetime, timedelta, timezone
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()


def test_probe_transcript_granola_green_after_empty_first_run(tmp_path):
    # An empty first sync writes status with last_success and an empty ledger.
    st = _granola_status(tmp_path, last_success=_ago(0.1), last_error=None, pending={})
    (st / "granola_downloaded.json").write_text("{}")
    cap = doctor.probe_transcript(root=str(tmp_path))
    assert cap["status"] == "ok"


def test_probe_transcript_granola_stale_after_26h(tmp_path):
    _granola_status(tmp_path, last_success=_ago(30))
    cap = doctor.probe_transcript(root=str(tmp_path))
    assert cap["status"] == "stale"
    assert "30h" in cap["detail"]
    assert cap.get("remedy")


def test_probe_transcript_granola_needs_reauth_from_status(tmp_path):
    _granola_status(tmp_path, last_success=_ago(2), last_attempt=_ago(0.5),
                    error_kind="needs_reauth", last_error="granola_unavailable: not connected")
    cap = doctor.probe_transcript(root=str(tmp_path))
    assert cap["status"] == "needs_reauth"
    assert "mcp-signup" in cap.get("detail", "")


def test_probe_transcript_granola_transient_error_with_fresh_success_is_ok(tmp_path):
    _granola_status(tmp_path, last_success=_ago(2), last_attempt=_ago(1),
                    error_kind="error", last_error="listing timed out")
    cap = doctor.probe_transcript(root=str(tmp_path))
    assert cap["status"] == "ok"


def test_probe_transcript_granola_never_succeeded_error_is_degraded(tmp_path):
    _granola_status(tmp_path, last_attempt=_ago(1), error_kind="error",
                    last_error="listing timed out after 180s")
    cap = doctor.probe_transcript(root=str(tmp_path))
    assert cap["status"] == "degraded"
    assert "timed out" in cap["detail"]


def test_probe_transcript_granola_legacy_ledger_stale_by_mtime(tmp_path):
    import time
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text("transcript:\n  provider: granola\n")
    st = tmp_path / "profile" / "transcript"
    st.mkdir(parents=True)
    led = st / "granola_downloaded.json"
    led.write_text("{}")
    old = time.time() - 72 * 3600
    os.utime(led, (old, old))
    cap = doctor.probe_transcript(root=str(tmp_path))
    assert cap["status"] == "stale"


def test_detect_assembles_capabilities(tmp_path, monkeypatch):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text(
        "project_management:\n  provider: jira\n"
        "transcript:\n  provider: none\n"
    )
    (tmp_path / "profile" / "config.yaml").write_text("server:\n  port: 59998\n")
    monkeypatch.setattr(doctor.shutil, "which", lambda n: None)
    monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda n: object())
    caps = doctor.detect(root=str(tmp_path))
    assert caps["schema_version"] == 1
    assert "platform" in caps
    c = caps["capabilities"]
    assert c["qmd"]["status"] == "missing"
    assert c["msgraph_cli"]["required"] is False
    assert c["server"]["status"] == "down"
    # remote MCP seeded as expected from integrations.yaml
    assert c["jira"]["kind"] == "remote" and c["jira"]["expected"] is True
    # detect() persisted the file
    assert (tmp_path / "profile" / "capabilities.json").is_file()


def test_detect_counts_windows_npm_qmd_cmd_as_installed(tmp_path, monkeypatch):
    # npm installs qmd as qmd.cmd on Windows; shutil.which finds it via PATHEXT,
    # and the qmd MCP launcher (scripts/qmd_mcp.py) can run it - so it's "ok".
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "config.yaml").write_text("server:\n  port: 59998\n")
    monkeypatch.setattr(doctor.platform_lib, "os_kind", lambda: "windows")
    shim = r"C:\Users\pat\AppData\Roaming\npm\qmd.cmd"
    monkeypatch.setattr(doctor.shutil, "which", lambda n: shim if n == "qmd" else None)
    monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda n: object())
    c = doctor.detect(root=str(tmp_path))["capabilities"]
    assert c["qmd"]["status"] == "ok"
    assert "remedy" not in c["qmd"]


def test_msgraph_remedy_is_a_real_install_command():
    # The msgraph_cli remedy must be a real macOS install route, not a placeholder.
    remedy = doctor._LOCAL_TOOLS["msgraph_cli"]["remedy"]
    assert "claude.ai/code install" not in remedy   # placeholder gone
    assert "mgc" in remedy or "msgraph" in remedy
    assert "# confirm" not in remedy   # internal note must not leak to users


def test_msgraph_remedy_includes_unified_login_scopes():
    # Onboarding/Doctor must capture the SEND scopes, not just calendar — one
    # login grants calendar + email + Teams. The remedy carries the full set.
    remedy = doctor._LOCAL_TOOLS["msgraph_cli"]["remedy"]
    assert "mgc login --scopes" in remedy
    assert "Mail.Send" in remedy and "Chat.ReadWrite" in remedy


def test_messaging_m365_seeds_a_remote_capability(tmp_path, monkeypatch):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text(
        "messaging:\n  provider: m365\n")
    (tmp_path / "profile" / "config.yaml").write_text("server:\n  port: 59997\n")
    monkeypatch.setattr(doctor.shutil, "which", lambda n: None)
    monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda n: object())
    caps = doctor.detect(root=str(tmp_path))["capabilities"]
    assert caps["m365"]["kind"] == "remote" and caps["m365"]["expected"] is True


def test_detect_preserves_stamped_remote_status(tmp_path, monkeypatch):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text(
        "project_management:\n  provider: jira\n"
        "transcript:\n  provider: none\n"
    )
    monkeypatch.setattr(doctor.shutil, "which", lambda n: None)
    monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda n: object())
    # first detect seeds jira as remote/unknown
    caps1 = doctor.detect(root=str(tmp_path))
    assert caps1["capabilities"]["jira"]["status"] == "unknown"
    # Claude stamps jira ok + last_seen (simulate the workflow-doctor skill)
    doc = doctor.profile_lib.read_capabilities(root=str(tmp_path))
    doc["capabilities"]["jira"]["status"] = "ok"
    doc["capabilities"]["jira"]["last_seen"] = "2026-06-05"
    doctor.profile_lib.write_capabilities(doc, root=str(tmp_path))
    # re-detect must PRESERVE the stamp, not clobber back to unknown
    caps2 = doctor.detect(root=str(tmp_path))
    assert caps2["capabilities"]["jira"]["status"] == "ok"
    assert caps2["capabilities"]["jira"]["last_seen"] == "2026-06-05"


def test_detect_seeds_new_remote_as_unknown(tmp_path, monkeypatch):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text(
        "project_management:\n  provider: jira\n"
        "transcript:\n  provider: none\n"
    )
    monkeypatch.setattr(doctor.shutil, "which", lambda n: None)
    monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda n: object())
    caps = doctor.detect(root=str(tmp_path))
    assert caps["capabilities"]["jira"]["status"] == "unknown"  # first-seen → unknown


def test_report_text_lists_caps(tmp_path):
    caps = {"schema_version": 1, "platform": "darwin", "capabilities": {
        "qmd": {"kind": "local", "status": "missing", "remedy": "brew install qmd"},
        "server": {"kind": "service", "status": "down", "port": 8742},
    }}
    text = doctor.report_text(caps)
    assert "qmd" in text and "missing" in text
    assert "brew install qmd" in text


def test_qmd_is_not_required(tmp_path):
    (tmp_path / "profile").mkdir()
    doc = doctor.detect(root=str(tmp_path))
    qmd = doc["capabilities"]["qmd"]
    assert qmd.get("required") is False


def test_recommended_tools_carry_rationale(tmp_path):
    # qmd/pandoc/mgc are strongly recommended (non-blocking) and must carry a
    # plain-language rationale the Doctor can surface — see _LOCAL_TOOLS.
    (tmp_path / "profile").mkdir()
    doc = doctor.detect(root=str(tmp_path))
    caps = doc["capabilities"]
    for name in ("qmd", "pandoc", "msgraph_cli"):
        assert caps[name].get("recommended") is True, name
        assert caps[name].get("rationale"), name


def test_qmd_remedy_points_at_correct_repo():
    # Guard against the wrong-qmd hallucination: the remedy must name the npm
    # package + tobi/qmd, NOT a brew formula. (Asserted against the source-of-
    # truth spec, since detect() omits remedy when the tool is already present.)
    remedy = doctor._LOCAL_TOOLS["qmd"]["remedy"]
    assert "@tobilu/qmd" in remedy
    assert "github.com/tobi/qmd" in remedy
    assert "brew install qmd" not in remedy


def test_report_text_surfaces_strong_recommendation():
    caps = {"schema_version": 1, "platform": "windows", "capabilities": {
        "qmd": {"kind": "local", "status": "missing", "recommended": True,
                "rationale": "the killer feature", "remedy": "npm install -g @tobilu/qmd"},
    }}
    text = doctor.report_text(caps)
    assert "STRONGLY RECOMMENDED" in text
    assert "the killer feature" in text


def test_check_exit_code(tmp_path, monkeypatch):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text("transcript:\n  provider: none\n")
    monkeypatch.setattr(doctor.shutil, "which", lambda n: None)
    monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda n: object())
    doctor.detect(root=str(tmp_path))
    assert doctor.check("qmd", root=str(tmp_path)) == 1   # missing → nonzero
    assert doctor.check("python_deps", root=str(tmp_path)) == 0  # ok → zero


# ─── Cadence liveness: sentinels + reconciler ────────────────────────────────
#
# Regression guard: on 2026-10-30 every sentinel silently stopped firing and
# nothing noticed for 17 days; a program file whose frontmatter got mangled was
# skipped by list_programs() and never reconciled again. The weekly Doctor cron
# (detect) must surface both.

def _write_runs(tmp_path, runs):
    import json
    d = tmp_path / "datasets" / "cadence"
    d.mkdir(parents=True, exist_ok=True)
    (d / "sentinel-runs.json").write_text(json.dumps(runs))


def _write_prog(tmp_path, pid, last_run, status="active", raw=None):
    d = tmp_path / "datasets" / "programs"
    d.mkdir(parents=True, exist_ok=True)
    text = raw if raw is not None else (
        f"---\nprogram_id: {pid}\nstatus: {status}\nlast_run: '{last_run}'\n---\n## Intent\nx\n")
    (d / f"{pid}.md").write_text(text)


def test_sentinels_ok_when_all_succeeded_recently(tmp_path):
    _write_runs(tmp_path, {n: {"last_run": _ago(5), "last_success": _ago(5)}
                           for n in doctor._SENTINEL_NAMES})
    cap = doctor.probe_sentinels(root=str(tmp_path))
    assert cap["status"] == "ok"


def test_sentinels_stale_when_one_has_not_succeeded_in_4_days(tmp_path):
    runs = {n: {"last_run": _ago(5), "last_success": _ago(5)} for n in doctor._SENTINEL_NAMES}
    runs["movement-watch"] = {"last_run": _ago(17 * 24), "last_success": _ago(17 * 24)}
    _write_runs(tmp_path, runs)
    cap = doctor.probe_sentinels(root=str(tmp_path))
    assert cap["status"] == "stale"
    assert "movement-watch" in cap["detail"]
    assert cap["remedy"]


def test_sentinels_weekend_gap_is_not_stale(tmp_path):
    """Friday 1pm -> Monday 9am (~68h) is normal; the threshold must clear it."""
    _write_runs(tmp_path, {n: {"last_run": _ago(68), "last_success": _ago(68)}
                           for n in doctor._SENTINEL_NAMES})
    assert doctor.probe_sentinels(root=str(tmp_path))["status"] == "ok"


def test_sentinels_never_ran_is_stale(tmp_path):
    _write_runs(tmp_path, {})
    cap = doctor.probe_sentinels(root=str(tmp_path))
    assert cap["status"] == "stale"
    assert "never" in cap["detail"]


def test_sentinels_degraded_when_last_run_failed(tmp_path):
    runs = {n: {"last_run": _ago(2), "last_success": _ago(2)} for n in doctor._SENTINEL_NAMES}
    runs["tracker-truth"] = {"last_run": _ago(1), "last_success": _ago(20), "last_error": "boom"}
    _write_runs(tmp_path, runs)
    cap = doctor.probe_sentinels(root=str(tmp_path))
    assert cap["status"] == "degraded"
    assert "tracker-truth" in cap["detail"]


def test_reconciler_ok_when_programs_recent(tmp_path):
    _write_prog(tmp_path, "PROG-0001", _ago(1))
    _write_prog(tmp_path, "PROG-0002", _ago(2))
    assert doctor.probe_reconciler(root=str(tmp_path))["status"] == "ok"


def test_reconciler_stale_when_nothing_reconciled_in_4_days(tmp_path):
    _write_prog(tmp_path, "PROG-0001", _ago(5 * 24))
    cap = doctor.probe_reconciler(root=str(tmp_path))
    assert cap["status"] == "stale"
    assert cap["remedy"]


def test_reconciler_degraded_on_unparseable_program(tmp_path):
    _write_prog(tmp_path, "PROG-0001", _ago(1))
    _write_prog(tmp_path, "PROG-0002", None, raw="***\n\nprogram\\_id: PROG-0002\n***\n")
    cap = doctor.probe_reconciler(root=str(tmp_path))
    assert cap["status"] == "degraded"
    assert "PROG-0002" in cap["detail"]


def test_reconciler_degraded_when_one_active_program_lags(tmp_path):
    _write_prog(tmp_path, "PROG-0001", _ago(1))
    _write_prog(tmp_path, "PROG-0002", _ago(10 * 24))
    cap = doctor.probe_reconciler(root=str(tmp_path))
    assert cap["status"] == "degraded"
    assert "PROG-0002" in cap["detail"]


def test_reconciler_ignores_paused_and_archived(tmp_path):
    _write_prog(tmp_path, "PROG-0001", _ago(1))
    _write_prog(tmp_path, "PROG-0002", _ago(60 * 24), status="paused")
    assert doctor.probe_reconciler(root=str(tmp_path))["status"] == "ok"


def test_reconciler_not_expected_without_programs(tmp_path):
    assert doctor.probe_reconciler(root=str(tmp_path))["status"] == "not_expected"


def test_detect_includes_cadence_liveness(tmp_path, monkeypatch):
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / "integrations.yaml").write_text("transcript:\n  provider: none\n")
    (tmp_path / "profile" / "config.yaml").write_text("server:\n  port: 59998\n")
    monkeypatch.setattr(doctor.shutil, "which", lambda n: None)
    monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda n: object())
    c = doctor.detect(root=str(tmp_path))["capabilities"]
    assert "sentinels" in c and "reconciler" in c
