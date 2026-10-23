"""The adoption scorecard as the measured evidence for a did-it-work program.

Everything runs against temp roots: programs under tmp_path/datasets/programs,
tasks under the tasks_root fixture. No real program or scorecard is touched.
"""
import json
import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import launch_monitor_lib as lib  # noqa: E402
import program_lib  # noqa: E402
from cadence import reconcile  # noqa: E402

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "launch_monitor")
NOW = datetime(2026, 10, 23, 12, 0, tzinfo=timezone.utc)


def fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def root(tmp_path, monkeypatch):
    r = str(tmp_path / "pmos")
    os.makedirs(os.path.join(r, "datasets", "programs"))
    monkeypatch.setattr(lib, "PROGRAMS_ROOT", r)
    return r


def scorecard(tmp_path, **extra):
    d = fixture("adoption.json")
    d.update(extra)
    path = tmp_path / "adoption-scorecard_sample-forms.json"
    path.write_text(json.dumps(d))
    return str(path)


def did_it_work(root, title="Did it work: Sample Forms", anchor=None, type="did-it-work"):
    extra = {"drift": "holding"}
    if anchor:
        extra["bindings"] = [{"role": "truth", "kind": "project_management", "anchor": anchor}]
    pid, _ = program_lib.create_program(type=type, title=title, owner_role="product",
                                        intent="Outcome tracker.", frontmatter_extra=extra,
                                        root=root)
    return pid


def record(path, period, values):
    d = lib.load(path)
    lib.record_adoption(d, period, values)
    lib.save(path, d)


def observations(root, pid):
    body = program_lib.read_program(pid, root=root)["body"]
    return list(program_lib.iter_observations(body))


def fm(root, pid):
    return program_lib.read_program(pid, root=root)["frontmatter"]


# --- linking ------------------------------------------------------------------

def test_link_by_anchor_writes_both_sides(tmp_path, root):
    pid = did_it_work(root, title="Did it work: Something else", anchor="ABC-1")
    path = scorecard(tmp_path, anchor="ABC-1")
    res = lib.link_program(path)
    assert res["status"] == "linked" and res["program_id"] == pid
    assert lib.load(path)["program_id"] == pid
    f = fm(root, pid)
    assert {"role": "evidence", "kind": "metrics", "anchor": lib.rel(path)} in f["bindings"]
    assert f["metric"]["instrument"]
    cp = next(c for c in f["checkpoints"] if c["id"] == "did-it-work-verdict")
    assert cp["status"] == "pending" and cp["due"] == "2026-12-30"
    # Linking twice is a no-op
    assert lib.link_program(path)["status"] == "already-linked"
    assert len([b for b in fm(root, pid)["bindings"] if b["kind"] == "metrics"]) == 1


def test_link_by_title_when_no_anchor(tmp_path, root):
    did_it_work(root, title="Did it work: Other Feature")
    pid = did_it_work(root)
    assert lib.link_program(scorecard(tmp_path))["program_id"] == pid


def test_link_ignores_other_program_types(tmp_path, root):
    did_it_work(root, title="Sample Forms", type="roadmap-initiative")
    assert lib.link_program(scorecard(tmp_path), propose=False)["status"] == "none"


def test_link_ambiguous_does_not_write(tmp_path, root):
    did_it_work(root, anchor="ABC-1")
    did_it_work(root, title="Did it work: Sample Forms v2", anchor="ABC-1")
    path = scorecard(tmp_path, anchor="ABC-1")
    res = lib.link_program(path)
    assert res["status"] == "ambiguous" and len(res["candidates"]) == 2
    assert "program_id" not in lib.load(path)


def test_link_explicit_program_must_be_did_it_work(tmp_path, root):
    other = did_it_work(root, title="Roadmap thing", type="roadmap-initiative")
    with pytest.raises(ValueError, match="did-it-work"):
        lib.link_program(scorecard(tmp_path), program_id=other)
    pid = did_it_work(root, title="Unrelated title")
    assert lib.link_program(scorecard(tmp_path), program_id=pid)["status"] == "linked"


def test_none_found_proposes_setup_card_once(tmp_path, root, tasks_root):
    import task_lib
    path = scorecard(tmp_path, anchor="ABC-9")
    res = lib.link_program(path)
    assert res["status"] == "proposed" and res["task_id"]
    t = task_lib.read_task(res["task_id"])["frontmatter"]
    assert t["card_type"] == "program-setup"
    assert t["program_type"] == "did-it-work"
    assert t["tracker_key"] == "ABC-9"
    assert t["title"] == "Set up: Did it work: Sample Forms"
    # A second run finds the open card instead of filing another
    again = lib.link_program(path)
    assert again["status"] == "proposed" and again["task_id"] == res["task_id"]


# --- per-period observations -----------------------------------------------------

def test_two_periods_both_land_and_resync_is_idempotent(tmp_path, root):
    pid = did_it_work(root)
    path = scorecard(tmp_path)
    lib.link_program(path)
    record(path, "2026-10-05", {"adopters": {"value": 120}, "completion": {"value": 0.6}})
    record(path, "2026-10-12", {"adopters": {"value": 135}, "completion": {"value": 0.64}})
    lib.sync_program(path)
    obs = [o for o in observations(root, pid) if o[1] == "metric"]
    assert [o[4] for o in obs] == [
        "Oct 5-11, 2026: adopters 120 vs 100 baseline - On track; completion 60.0% - Baseline",
        "Oct 12-18, 2026: adopters 135 vs 100 baseline - On track; "
        "completion 64.0% vs 60.0% baseline - On track",
    ]
    # Both cite the same scorecard file - the source is unique per period
    assert obs[0][3] != obs[1][3] and lib.rel(path) in obs[0][3]
    lib.sync_program(path)
    assert len([o for o in observations(root, pid) if o[1] == "metric"]) == 2


def test_period_recorded_on_a_later_refresh_still_lands(tmp_path, root):
    """The gotcha: same kind + same scorecard file must not swallow week two."""
    pid = did_it_work(root)
    path = scorecard(tmp_path)
    lib.link_program(path)
    record(path, "2026-10-05", {"adopters": {"value": 120}})
    lib.sync_program(path)
    record(path, "2026-10-12", {"adopters": {"value": 135}})
    lib.sync_program(path)
    claims = [o[4] for o in observations(root, pid) if o[1] == "metric"]
    assert len(claims) == 2 and claims[1].startswith("Oct 12-18, 2026")


def test_sync_without_program_is_a_noop(tmp_path, root):
    path = scorecard(tmp_path)
    record(path, "2026-10-05", {"adopters": {"value": 120}})
    before = open(path, encoding="utf-8").read()
    assert lib.sync_program(path)["status"] == "unlinked"
    assert open(path, encoding="utf-8").read() == before


def test_sync_auto_links_a_program_created_later(tmp_path, root):
    path = scorecard(tmp_path, anchor="ABC-1")
    record(path, "2026-10-05", {"adopters": {"value": 120}})
    assert lib.sync_program(path)["status"] == "unlinked"
    pid = did_it_work(root, anchor="ABC-1")  # operator accepted the setup card
    res = lib.sync_program(path)
    assert res["program_id"] == pid and res["observed"] == 1


def test_cli_record_syncs_linked_program(tmp_path, root):
    pid = did_it_work(root)
    path = scorecard(tmp_path)
    assert lib.main(["link-program", "--data", path]) == 0
    vals = tmp_path / "v.json"
    vals.write_text(json.dumps({"adopters": {"value": 120}}))
    assert lib.main(["record", "--data", path, "--values", str(vals), "--period", "2026-10-05"]) == 0
    assert len([o for o in observations(root, pid) if o[1] == "metric"]) == 1
    assert lib.main(["sync-program", "--data", path]) == 0


# --- verdicts feed the program's existing signals --------------------------------

def _verdict(root, pid):
    prog = program_lib.read_program(pid, root=root)
    return reconcile.compute_verdict(prog, program_lib.load_registry(), NOW)[0]


def _type_entry():
    return next(t for t in program_lib.load_registry()["types"] if t["id"] == "did-it-work")


def behind(path, *periods):
    # adopters 100 -> 200 by Dec 30; 101 is well behind the line after launch
    for p in periods:
        record(path, p, {"adopters": {"value": 101}})


def test_one_behind_period_drifts_two_break(tmp_path, root):
    pid = did_it_work(root)
    path = scorecard(tmp_path)
    lib.link_program(path)
    record(path, "2026-10-05", {"adopters": {"value": 120}})
    lib.sync_program(path)
    assert _verdict(root, pid) == "holding"
    behind(path, "2026-10-12")
    lib.sync_program(path)
    assert _verdict(root, pid) == "drifting"
    behind(path, "2026-10-19")
    lib.sync_program(path)
    assert _verdict(root, pid) == "broken"
    # Back on pace resets the run
    record(path, "2026-10-26", {"adopters": {"value": 160}})
    lib.sync_program(path)
    assert _verdict(root, pid) == "holding"


def test_outcome_metric_behind_does_not_break(tmp_path, root):
    pid = did_it_work(root)
    path = scorecard(tmp_path)
    lib.link_program(path)
    record(path, "2026-10-05", {"adopters": {"value": 120}, "completion": {"value": 0.6}})
    for p in ("2026-10-12", "2026-10-19"):
        record(path, p, {"adopters": {"value": 150}, "completion": {"value": 0.5}})
    lib.sync_program(path)
    assert _verdict(root, pid) == "holding"


def test_hit_target_verifies_checkpoint_and_opens_archive_door(tmp_path, root):
    pid = did_it_work(root)
    path = scorecard(tmp_path)
    lib.link_program(path)
    record(path, "2026-12-28", {"adopters": {"value": 210}, "completion": {"value": 0.72}})
    d = lib.load(path)
    d["verdict"] = {"bottom_line": "Hit target", "summary": "Both metrics cleared target."}
    lib.save(path, d)
    lib.sync_program(path)
    f = fm(root, pid)
    cp = next(c for c in f["checkpoints"] if c["id"] == "did-it-work-verdict")
    assert cp["status"] == "verified"
    final = [o for o in observations(root, pid) if o[1] == "completion"]
    assert len(final) == 1 and final[0][4].startswith("Final verdict: Hit target")
    prog = program_lib.read_program(pid, root=root)
    mutation = reconcile._propose_archive(prog["frontmatter"], _type_entry(), prog["body"], now=NOW)
    assert mutation and mutation["op"] == "archive"
    # It never archives by itself
    assert program_lib.read_program(pid, root=root)["frontmatter"]["status"] == "active"
    lib.sync_program(path)
    assert len([o for o in observations(root, pid) if o[1] == "completion"]) == 1


def test_missed_target_breaks_and_never_proposes_archive(tmp_path, root):
    pid = did_it_work(root)
    path = scorecard(tmp_path)
    lib.link_program(path)
    record(path, "2026-12-28", {"adopters": {"value": 150}})
    d = lib.load(path)
    d["verdict"] = {"bottom_line": "Missed target", "summary": "Adoption stalled."}
    lib.save(path, d)
    lib.sync_program(path)
    assert _verdict(root, pid) == "broken"
    prog = program_lib.read_program(pid, root=root)
    cp = next(c for c in prog["frontmatter"]["checkpoints"] if c["id"] == "did-it-work-verdict")
    assert cp["status"] == "missed"
    assert reconcile._propose_archive(prog["frontmatter"], _type_entry(), prog["body"], now=NOW) is None
    assert any(o[1] == "risk" and "Missed target" in o[4] for o in observations(root, pid))


def test_validate_program_id_shape():
    d = fixture("adoption.json")
    d["program_id"] = "nope"
    assert any("program_id" in e for e in lib.validate(d))
    d["program_id"] = "PROG-0042"
    assert lib.validate(d) == []


def test_scorecard_sources_skip_the_same_file_fence(root):
    """A path with a date-time token would normalize every period to one token."""
    pid = did_it_work(root)
    src = "scorecard:datasets/product/2026-10-05_09-00_pkg/adoption-scorecard_x.json"
    assert program_lib.append_observation(pid, kind="metric", sentinel="adoption-scorecard",
                                          source=src + "#2026-10-05", claim="week one", root=root)
    assert program_lib.append_observation(pid, kind="metric", sentinel="adoption-scorecard",
                                          source=src + "#2026-10-12", claim="week two", root=root)
    # The content hash still dedupes an identical record
    assert not program_lib.append_observation(pid, kind="metric", sentinel="adoption-scorecard",
                                              source=src + "#2026-10-12", claim="week two", root=root)


def test_update_frontmatter_merges_keys(root):
    pid = did_it_work(root)
    program_lib.update_frontmatter(pid, {"series": {"pred": [100], "act": [85]}}, root=root)
    f = fm(root, pid)
    assert f["series"] == {"pred": [100], "act": [85]} and f["title"] == "Did it work: Sample Forms"
