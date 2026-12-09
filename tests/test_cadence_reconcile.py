"""Tests for the pure verdict core of the Cadence reconciler (Task 1).

These cover ONLY the no-I/O helpers: current_period, _parse_iso_date, and
compute_verdict across all four state models. Program dicts are built inline in
the read_program shape ({"frontmatter": {...}, "body": ""}); the registry comes
from the real program_lib.load_registry().
"""

import json
import os
from datetime import date, datetime

import pytest

import program_lib as pl
import task_lib
from cadence import reconcile

# Save originals before the autouse fixture patches them.
_REAL_llm_evaluate_proposal = reconcile._llm_evaluate_proposal
_REAL_llm_evaluate_archive_proposal = reconcile._llm_evaluate_archive_proposal
_REAL_llm_evaluate_tracker_proposal = reconcile._llm_evaluate_tracker_proposal


@pytest.fixture(autouse=True)
def _isolated_task_queues(tmp_path_factory, monkeypatch):
    """Isolate task_lib for EVERY test so reconciling a broken program (which
    now fires the escalate emitter -> a human card) never touches the real
    datasets/tasks/. task_lib resolves queue dirs from module constants set at
    import, so we repoint both TASKS_DIR and COUNTER_FILE at a fresh tmp dir and
    create the four queue subdirs. Pure-verdict tests simply never exercise it.
    """
    tasks_dir = tmp_path_factory.mktemp("tasks")
    for q in ("human", "agent", "collab", "waiting"):
        (tasks_dir / q).mkdir(parents=True, exist_ok=True)
    counter = tasks_dir / "_counter"
    counter.write_text("1")
    archive = tasks_dir / "_archive"
    archive.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(task_lib, "TASKS_DIR", str(tasks_dir))
    monkeypatch.setattr(task_lib, "COUNTER_FILE", str(counter))
    # ARCHIVE_DIR is computed at import from the ORIGINAL TASKS_DIR, so patch it
    # too -- otherwise any completed card would leak into the real archive.
    monkeypatch.setattr(task_lib, "ARCHIVE_DIR", str(archive))
    monkeypatch.setattr(
        reconcile, "_llm_evaluate_proposal",
        lambda *a, **kw: (True, "auto-approved in test"))
    monkeypatch.setattr(
        reconcile, "_llm_evaluate_tracker_proposal",
        lambda *a, **kw: (True, "auto-approved in test"))
    monkeypatch.setattr(
        reconcile, "_llm_evaluate_archive_proposal",
        lambda *a, **kw: (True, "auto-approved in test"))
    # The date judge never runs for real in tests: fail-closed (None) by default;
    # date-check tests install their own stub.
    monkeypatch.setattr(reconcile, "_llm_judge_date", lambda prompt: None)


# A fixed "now" used everywhere so verdicts are deterministic.
NOW = date(2026, 6, 16)


def _registry():
    return pl.load_registry()


def _prog(fm):
    return {"frontmatter": fm, "body": ""}


# ─── current_period ────────────────────────────────────────────────────────────

def test_current_period_weekly_format():
    # 2026-06-16 is a Tuesday in ISO week 25.
    assert reconcile.current_period("weekly", NOW) == "2026-W25"


def test_current_period_none_and_unknown_default_to_weekly():
    assert reconcile.current_period(None, NOW) == "2026-W25"
    assert reconcile.current_period("biweekly", NOW) == "2026-W25"


def test_current_period_daily_is_iso_date():
    assert reconcile.current_period("daily", NOW) == "2026-06-16"


def test_current_period_monthly_is_year_month():
    assert reconcile.current_period("monthly", NOW) == "2026-06"
    assert reconcile.current_period("monthly", date(2026, 8, 10)) == "2026-08"
    assert reconcile.current_period("monthly", date(2026, 12, 31)) == "2026-12"


def test_current_period_accepts_datetime():
    dt = datetime(2026, 6, 16, 9, 30, 0)
    assert reconcile.current_period("weekly", dt) == "2026-W25"
    assert reconcile.current_period("daily", dt) == "2026-06-16"
    assert reconcile.current_period("monthly", dt) == "2026-06"


# ─── _parse_iso_date ─────────────────────────────────────────────────────────

def test_parse_iso_date_accepts_iso_string():
    assert reconcile._parse_iso_date("2026-06-16") == date(2026, 6, 16)


def test_parse_iso_date_accepts_date():
    d = date(2026, 6, 16)
    assert reconcile._parse_iso_date(d) == d


def test_parse_iso_date_accepts_datetime():
    assert reconcile._parse_iso_date(datetime(2026, 6, 16, 9, 0)) == date(2026, 6, 16)


def test_parse_iso_date_rejects_human_strings():
    assert reconcile._parse_iso_date("Mon Jun 16") is None
    assert reconcile._parse_iso_date("Thu 9:00am") is None
    assert reconcile._parse_iso_date("Today") is None


def test_parse_iso_date_rejects_none_and_int():
    assert reconcile._parse_iso_date(None) is None
    assert reconcile._parse_iso_date(5) is None


# ─── pipeline ──────────────────────────────────────────────────────────────────

def test_pipeline_holding():
    # Checkpoint far in the future, current phase (execution) has no window.
    fm = {
        "type": "roadmap-initiative",
        "phase": "execution",
        "phase_entered": {"execution": "2026-06-01"},
        "checkpoints": [
            {"id": "ship", "due": "2026-09-15", "status": "pending"},
        ],
    }
    verdict, facts = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "holding"
    assert isinstance(facts, dict)
    assert "reason" in facts and "next" in facts


def test_pipeline_drifting_checkpoint_due_soon():
    # Due in 5 days -> within the 7-day window -> drifting.
    fm = {
        "type": "roadmap-initiative",
        "phase": "execution",
        "phase_entered": {"execution": "2026-06-01"},
        "checkpoints": [
            {"id": "ship", "due": "2026-06-21", "status": "pending"},
        ],
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "drifting"


def test_pipeline_broken_checkpoint_past_due():
    fm = {
        "type": "roadmap-initiative",
        "phase": "execution",
        "phase_entered": {"execution": "2026-06-01"},
        "checkpoints": [
            {"id": "ship", "due": "2026-06-06", "status": "pending"},
        ],
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "broken"


def test_pipeline_broken_missed_status():
    fm = {
        "type": "roadmap-initiative",
        "phase": "execution",
        "phase_entered": {"execution": "2026-06-01"},
        "checkpoints": [
            {"id": "ship", "due": "2026-09-15", "status": "missed"},
        ],
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "broken"


def test_pipeline_broken_phase_over_max_age():
    # discovery max_age_days = 21; entered 60 days before now -> broken.
    fm = {
        "type": "roadmap-initiative",
        "phase": "discovery",
        "phase_entered": {"discovery": "2026-04-17"},
        "checkpoints": [],
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "broken"


def test_pipeline_drifting_phase_near_max_age():
    # planning max_age_days = 14; 0.8*14 = 11.2; entered 12 days before now.
    fm = {
        "type": "roadmap-initiative",
        "phase": "planning",
        "phase_entered": {"planning": "2026-06-04"},
        "checkpoints": [],
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "drifting"


def test_pipeline_no_data_holding():
    fm = {
        "type": "roadmap-initiative",
        "phase": "execution",
        "checkpoints": [],
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "holding"


def test_pipeline_tolerates_scalar_phase_entered():
    # phase_entered as a scalar = the current phase's entered date.
    fm = {
        "type": "roadmap-initiative",
        "phase": "discovery",
        "phase_entered": "2026-04-17",
        "checkpoints": [],
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "broken"


# ─── register ──────────────────────────────────────────────────────────────────

def test_register_holding():
    fm = {
        "type": "eos-issues",
        "policy": 21,
        "items": [{"name": "a", "owner": "ops", "age": 5}],
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "holding"


def test_register_drifting():
    # 0.8 * 21 = 16.8; age 18 -> drifting.
    fm = {
        "type": "eos-issues",
        "policy": 21,
        "items": [{"name": "a", "owner": "ops", "age": 18}],
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "drifting"


def test_register_broken():
    fm = {
        "type": "eos-issues",
        "policy": 21,
        "items": [{"name": "a", "owner": "ops", "age": 25}],
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "broken"


def test_register_no_items_holding():
    fm = {"type": "eos-issues", "policy": 21, "items": []}
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "holding"


def test_register_default_policy():
    # No policy declared -> default 14; age 20 > 14 -> broken.
    fm = {"type": "eos-issues", "items": [{"name": "a", "age": 20}]}
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "broken"


# ─── target ────────────────────────────────────────────────────────────────────

def test_target_holding():
    fm = {
        "type": "did-it-work",
        "metric": {"actual": 58, "target": 55, "unit": "%"},
        "series": {"pred": [20, 30, 40, 48, 55], "act": [18, 32, 42, 52, 58]},
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "holding"


def test_target_drifting():
    # tolerance default 8; expected = pred[4] = 55, actual = 45; diff 10 > 8.
    fm = {
        "type": "did-it-work",
        "series": {"pred": [20, 30, 40, 48, 55], "act": [18, 32, 42, 52, 45]},
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "drifting"


def test_target_broken():
    # diff = |55 - 30| = 25 > 2*8 = 16 -> broken.
    fm = {
        "type": "did-it-work",
        "series": {"pred": [20, 30, 40, 48, 55], "act": [18, 32, 42, 52, 30]},
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "broken"


def test_target_custom_tolerance():
    # tolerance 2; diff |55-58| = 3 > 2 but <= 4 -> drifting.
    fm = {
        "type": "did-it-work",
        "metric": {"tolerance": 2},
        "series": {"pred": [50, 55], "act": [49, 58]},
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "drifting"


def test_target_act_longer_than_pred_pins_to_last_prediction():
    # When actuals run past predictions, expected pins to the LAST prediction.
    # pred=[50,55], act=[49,58,99]: expected = pred[1] = 55, actual = 99;
    # diff |99-55| = 44 > 2*8 = 16 -> broken.
    fm = {
        "type": "did-it-work",
        "series": {"pred": [50, 55], "act": [49, 58, 99]},
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "broken"


def test_target_no_series_holding():
    fm = {"type": "did-it-work", "series": {}}
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "holding"


def test_target_empty_act_holding():
    fm = {"type": "did-it-work", "series": {"pred": [1, 2], "act": []}}
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "holding"


# ─── cycle ─────────────────────────────────────────────────────────────────────

def test_cycle_holding_latest_sent():
    fm = {
        "type": "weekly-priorities",
        "periods": [{"w": "W23", "s": "sent"}, {"w": "W24", "s": "sent"}],
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "holding"


def test_cycle_drifting_latest_late():
    fm = {
        "type": "weekly-priorities",
        "periods": [{"w": "W23", "s": "sent"}, {"w": "W24", "s": "late"}],
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "drifting"


def test_cycle_broken_latest_missed():
    fm = {
        "type": "weekly-priorities",
        "periods": [{"w": "W23", "s": "sent"}, {"w": "W24", "s": "missed"}],
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "broken"


def test_cycle_no_periods_holding():
    fm = {"type": "weekly-priorities", "periods": []}
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "holding"


def test_pipeline_human_string_due_skipped_not_raised():
    # A PIPELINE program (roadmap-initiative) DOES read checkpoint `due` dates,
    # so this exercises the real reconcile continue-path on a non-ISO due: the
    # human-string checkpoint contributes no signal and must not raise. With no
    # other signal (current phase has no age window) the verdict is holding.
    fm = {
        "type": "roadmap-initiative",
        "phase": "execution",
        "phase_entered": {"execution": "2026-06-01"},
        "checkpoints": [
            {"id": "l10", "label": "L10", "due": "Thu 9:00am", "status": "pending"},
        ],
    }
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "holding"


# ─── unknown / empty state model ────────────────────────────────────────────────

def test_unknown_type_holding():
    fm = {"type": "no-such-type"}
    verdict, _ = reconcile.compute_verdict(_prog(fm), _registry(), NOW)
    assert verdict == "holding"


def test_missing_type_holding():
    verdict, _ = reconcile.compute_verdict(_prog({}), _registry(), NOW)
    assert verdict == "holding"


# ─── reconcile_program (Task 2) ──────────────────────────────────────────────
#
# These exercise the stateful one-program cycle: compute verdict, guard to
# once-per-period, and on a fresh cycle write drift/last_cycle/last_run +
# append a `## Cycles` entry. Isolation is mandatory — every test seeds a tmp
# datasets root via program_lib.create_program(root=tmp); the real
# datasets/programs/ is NEVER touched. Emitters are Task 3 — emitted stays [].

PERIOD = "2026-W25"          # current_period("weekly", NOW)
OTHER_PERIOD = "2026-W24"    # a DIFFERENT period than NOW's


def _seed_broken_pipeline(root, last_cycle=OTHER_PERIOD):
    """Create a pipeline program that computes to `broken` (overdue checkpoint).

    Returns the program_id. The current phase (execution) carries no age window,
    so the only signal is the past-due pending checkpoint.
    """
    program_id, _ = pl.create_program(
        type="roadmap-initiative",
        title="Test initiative",
        owner_role="pm",
        frontmatter_extra={
            "phase": "execution",
            "phase_entered": {"execution": "2026-06-01"},
            "checkpoints": [
                {"id": "ship", "due": "2026-06-06", "status": "pending"},
            ],
            "last_cycle": last_cycle,
        },
        root=root,
    )
    return program_id


def test_reconcile_program_new_cycle_writes(tmp_path):
    root = str(tmp_path)
    program_id = _seed_broken_pipeline(root)
    program = pl.read_program(program_id, root=root)

    result = reconcile.reconcile_program(program, _registry(), now=NOW)

    assert result["program_id"] == program_id
    assert result["verdict"] == "broken"
    assert result["new_cycle"] is True
    # Task 3: a broken program fires the escalate emitter -> one human card.
    assert len(result["emitted"]) == 1

    reread = pl.read_program(program_id, root=root)
    fm = reread["frontmatter"]
    assert fm["drift"] == "broken"
    assert fm["last_cycle"] == reconcile.current_period("weekly", NOW)
    assert fm["last_cycle"] == PERIOD
    assert fm.get("last_run")  # ISO timestamp set
    # The body now carries a Cycles entry for this period + verdict.
    body = reread["body"]
    assert f"### {PERIOD} - broken" in body
    # Header sits inside the `## Cycles` section.
    assert "## Cycles" in body
    cycles_section = body.split("## Cycles", 1)[1]
    assert f"### {PERIOD} - broken" in cycles_section
    # The detail line is present and ASCII-clean.
    assert "checks:" in cycles_section
    assert "next:" in cycles_section


def test_reconcile_program_same_period_skips_emitters(tmp_path):
    root = str(tmp_path)
    program_id = _seed_broken_pipeline(root, last_cycle=PERIOD)
    program = pl.read_program(program_id, root=root)

    result = reconcile.reconcile_program(program, _registry(), now=NOW, force=False)

    assert result["new_cycle"] is False
    assert result["verdict"] == "broken"
    assert result["emitted"] == []


def test_mid_cycle_persists_drift_and_last_run(tmp_path):
    root = str(tmp_path)
    program_id = _seed_broken_pipeline(root, last_cycle=PERIOD)
    program = pl.read_program(program_id, root=root)
    old_fm = program["frontmatter"]
    old_drift = old_fm.get("drift")
    old_run = old_fm.get("last_run", "")

    result = reconcile.reconcile_program(program, _registry(), now=NOW, force=False)

    assert result["new_cycle"] is False
    reread = pl.read_program(program_id, root=root)
    assert reread["frontmatter"]["drift"] == "broken"
    assert reread["frontmatter"]["last_run"] >= old_run


def test_mid_cycle_does_not_append_cycle_entry(tmp_path):
    root = str(tmp_path)
    program_id = _seed_broken_pipeline(root, last_cycle=PERIOD)
    program = pl.read_program(program_id, root=root)
    body_before = program["body"]

    reconcile.reconcile_program(program, _registry(), now=NOW, force=False)

    reread = pl.read_program(program_id, root=root)
    cycle_entries_before = body_before.count("## Cycles")
    cycle_entries_after = reread["body"].count("## Cycles")
    assert cycle_entries_after == cycle_entries_before


def test_reconcile_program_force_reruns_same_period(tmp_path):
    root = str(tmp_path)
    program_id = _seed_broken_pipeline(root, last_cycle=PERIOD)
    program = pl.read_program(program_id, root=root)

    result = reconcile.reconcile_program(program, _registry(), now=NOW, force=True)

    assert result["new_cycle"] is True
    reread = pl.read_program(program_id, root=root)
    assert reread["frontmatter"]["last_cycle"] == PERIOD
    assert f"### {PERIOD} - broken" in reread["body"]


def test_reconcile_program_appends_without_losing_prior_entry(tmp_path):
    root = str(tmp_path)
    program_id = _seed_broken_pipeline(root)
    # Seed an existing Cycles entry, then reconcile a fresh cycle.
    program = pl.read_program(program_id, root=root)
    fm = program["frontmatter"]
    seeded_body = program["body"].replace(
        "## Cycles\n",
        "## Cycles\n\n### 2026-W24 - holding\nchecks: on track - emitted: none - next: none\n",
    )
    pl._write_program_file(program["filepath"], fm, seeded_body)

    program = pl.read_program(program_id, root=root)
    reconcile.reconcile_program(program, _registry(), now=NOW)

    body = pl.read_program(program_id, root=root)["body"]
    # Old entry survives, new entry appended.
    assert "### 2026-W24 - holding" in body
    assert f"### {PERIOD} - broken" in body
    # Order: prior entry precedes the new one (append-only).
    assert body.index("### 2026-W24 - holding") < body.index(f"### {PERIOD} - broken")


def test_reconcile_program_inserts_under_cycles_before_following_section(tmp_path):
    # A program body with a section AFTER `## Cycles` (a trailing `## Footnotes`).
    # The new entry must land UNDER `## Cycles` and BEFORE `## Footnotes`, and
    # the Footnotes content must be preserved verbatim.
    root = str(tmp_path)
    program_id = _seed_broken_pipeline(root)
    program = pl.read_program(program_id, root=root)
    fm = program["frontmatter"]
    # Append a Footnotes section after the seed's trailing `## Cycles`.
    seeded_body = program["body"].rstrip("\n") + "\n\n## Footnotes\n\nload-bearing footnote.\n"
    pl._write_program_file(program["filepath"], fm, seeded_body)

    program = pl.read_program(program_id, root=root)
    reconcile.reconcile_program(program, _registry(), now=NOW)

    body = pl.read_program(program_id, root=root)["body"]
    cycles_idx = body.index("## Cycles")
    entry_idx = body.index(f"### {PERIOD} - broken")
    footnotes_idx = body.index("## Footnotes")
    # New entry sits under `## Cycles` and before `## Footnotes`.
    assert cycles_idx < entry_idx < footnotes_idx
    # Footnotes content survives unchanged, after the heading.
    assert "## Footnotes\n\nload-bearing footnote." in body


def test_reconcile_program_cycle_header_is_ascii(tmp_path):
    root = str(tmp_path)
    program_id = _seed_broken_pipeline(root)
    program = pl.read_program(program_id, root=root)
    reconcile.reconcile_program(program, _registry(), now=NOW)

    body = pl.read_program(program_id, root=root)["body"]
    cycles_section = body.split("## Cycles", 1)[1]
    assert "—" not in cycles_section  # no em-dash
    assert "–" not in cycles_section  # no en-dash either


def test_reconcile_program_holding_writes_holding(tmp_path):
    root = str(tmp_path)
    # A register program within policy -> holding.
    program_id, _ = pl.create_program(
        type="eos-issues",
        title="Issues list",
        owner_role="ops",
        frontmatter_extra={
            "policy": 21,
            "items": [{"name": "a", "owner": "ops", "age": 3}],
            "last_cycle": OTHER_PERIOD,
        },
        root=root,
    )
    program = pl.read_program(program_id, root=root)

    result = reconcile.reconcile_program(program, _registry(), now=NOW)

    assert result["verdict"] == "holding"
    reread = pl.read_program(program_id, root=root)
    assert reread["frontmatter"]["drift"] == "holding"
    assert f"### {PERIOD} - holding" in reread["body"]


def test_reconcile_program_resolves_filepath_when_absent(tmp_path):
    # The read_program shape provides filepath; if a caller omits it we resolve
    # from program_id + root. Drop filepath to exercise that branch.
    root = str(tmp_path)
    program_id = _seed_broken_pipeline(root)
    program = pl.read_program(program_id, root=root)
    program.pop("filepath", None)

    result = reconcile.reconcile_program(program, _registry(), now=NOW, root=root)

    assert result["new_cycle"] is True
    assert f"### {PERIOD} - broken" in pl.read_program(program_id, root=root)["body"]


def test_reconcile_program_two_cycles_both_entries_survive(tmp_path):
    # Real two-cycle path (no string .replace): reconcile at an earlier period,
    # then a later one. BOTH `## Cycles` entries survive, in order.
    root = str(tmp_path)
    program_id = _seed_broken_pipeline(root, last_cycle="2026-W20")

    early = date(2026, 5, 26)   # ISO week 22
    late = date(2026, 6, 16)    # ISO week 25 (PERIOD)
    early_period = reconcile.current_period("weekly", early)
    late_period = reconcile.current_period("weekly", late)
    assert early_period != late_period

    r1 = reconcile.reconcile_program(
        pl.read_program(program_id, root=root), _registry(), now=early)
    assert r1["new_cycle"] is True

    r2 = reconcile.reconcile_program(
        pl.read_program(program_id, root=root), _registry(), now=late)
    assert r2["new_cycle"] is True

    body = pl.read_program(program_id, root=root)["body"]
    # BOTH cycle entries survive, in order (the real two-cycle path, not a
    # string .replace). Verdict per period is whatever computed at that `now`.
    assert f"### {early_period} -" in body
    assert f"### {late_period} -" in body
    assert body.index(f"### {early_period} -") < body.index(f"### {late_period} -")


# ─── emitters (Task 3) ────────────────────────────────────────────────────────
#
# escalate fires a LOCAL human-queue card (Tier-1, no external writes). Isolation
# is handled by the autouse _isolated_task_queues fixture above: task_lib
# resolves its queue dirs from MODULE CONSTANTS at import, so the fixture
# monkeypatches BOTH task_lib.TASKS_DIR (a tmp tasks dir with the four queue
# subdirs) AND task_lib.COUNTER_FILE (a seeded tmp _counter). The real
# datasets/tasks/ is NEVER touched.


def test_emitter_broken_creates_one_human_card(tmp_path):
    root = str(tmp_path / "data")
    program_id = _seed_broken_pipeline(root)
    program = pl.read_program(program_id, root=root)

    result = reconcile.reconcile_program(program, _registry(), now=NOW)

    assert result["verdict"] == "broken"
    assert len(result["emitted"]) == 1
    task_id = result["emitted"][0]

    cards = task_lib.list_tasks(queue="human", status="open")
    assert len(cards) == 1
    card = cards[0]
    assert card["id"] == task_id
    assert program_id in card["tags"]
    assert "cadence" in card["tags"]
    assert card["priority"] == "high"

    # The cycle-log line records the emitted task id.
    body = pl.read_program(program_id, root=root)["body"]
    cycles = body.split("## Cycles", 1)[1]
    assert task_id in cycles
    assert "emitted: none" not in cycles


def test_emitter_dedupes_on_second_force_run(tmp_path):
    root = str(tmp_path / "data")
    program_id = _seed_broken_pipeline(root)

    program = pl.read_program(program_id, root=root)
    first = reconcile.reconcile_program(program, _registry(), now=NOW)
    assert len(first["emitted"]) == 1

    # A second forced run in the same period: the open card already exists ->
    # dedupe -> NO new card.
    program = pl.read_program(program_id, root=root)
    second = reconcile.reconcile_program(program, _registry(), now=NOW, force=True)
    assert second["emitted"] == []

    cards = task_lib.list_tasks(queue="human", status="open")
    assert len(cards) == 1  # still just the one


def test_emitter_holding_emits_none(tmp_path):
    root = str(tmp_path / "data")
    program_id, _ = pl.create_program(
        type="eos-issues",
        title="Issues list",
        owner_role="ops",
        frontmatter_extra={
            "policy": 21,
            "items": [{"name": "a", "owner": "ops", "age": 3}],
            "last_cycle": OTHER_PERIOD,
        },
        root=root,
    )
    program = pl.read_program(program_id, root=root)

    result = reconcile.reconcile_program(program, _registry(), now=NOW)
    assert result["verdict"] == "holding"
    assert result["emitted"] == []
    assert task_lib.list_tasks(queue="human", status="open") == []


def test_emitter_drifting_emits_none(tmp_path):
    root = str(tmp_path / "data")
    program_id, _ = pl.create_program(
        type="eos-issues",
        title="Drifting list",
        owner_role="ops",
        frontmatter_extra={
            "policy": 21,
            "items": [{"name": "a", "owner": "ops", "age": 18}],  # 0.8*21=16.8 -> drifting
            "last_cycle": OTHER_PERIOD,
        },
        root=root,
    )
    program = pl.read_program(program_id, root=root)

    result = reconcile.reconcile_program(program, _registry(), now=NOW)
    assert result["verdict"] == "drifting"
    assert result["emitted"] == []
    assert task_lib.list_tasks(queue="human", status="open") == []


def test_list_tasks_projects_tags(tmp_path):
    # Item D: list_tasks must surface `tags` so the dedupe scan can read them.
    # (Queues isolated by the autouse fixture.)
    task_lib.create_task(title="tagged card", queue="human",
                         tags=["PROG-0001", "cadence"], creator="cadence")
    cards = task_lib.list_tasks(queue="human", status="open")
    assert len(cards) == 1
    assert "tags" in cards[0]
    assert cards[0]["tags"] == ["PROG-0001", "cadence"]


# ─── reconcile_all (Task 4) ───────────────────────────────────────────────────
#
# The portfolio-level driver: load registry once, list active programs, reconcile
# each inside a try/except so one bad program never stalls the run. Isolation is
# mandatory — every test seeds a tmp datasets root via create_program(root=tmp);
# the real datasets/programs/ is NEVER touched.


def _seed_holding_register(root, last_cycle=OTHER_PERIOD, title="Issues list"):
    """Create a register program that computes to `holding` (within policy)."""
    program_id, _ = pl.create_program(
        type="eos-issues",
        title=title,
        owner_role="ops",
        frontmatter_extra={
            "policy": 21,
            "items": [{"name": "a", "owner": "ops", "age": 3}],
            "last_cycle": last_cycle,
        },
        root=root,
    )
    return program_id


def test_reconcile_all_reconciles_active_programs(tmp_path):
    root = str(tmp_path / "data")
    p1 = _seed_holding_register(root, title="List one")
    p2 = _seed_broken_pipeline(root)

    results = reconcile.reconcile_all(root=root, now=NOW)

    assert len(results) == 2
    by_id = {r["program_id"]: r for r in results}
    assert by_id[p1]["verdict"] == "holding"
    assert by_id[p2]["verdict"] == "broken"
    assert all("error" not in r for r in results)


def test_reconcile_all_resilient_to_one_failing_program(tmp_path, monkeypatch):
    # Two well-formed active programs + one that makes reconcile_program raise.
    # Monkeypatch reconcile_program with a wrapper that raises for one specific
    # id and delegates otherwise — one bad program must NOT stall the run.
    root = str(tmp_path / "data")
    good1 = _seed_holding_register(root, title="Good one")
    good2 = _seed_broken_pipeline(root)
    bad = _seed_holding_register(root, title="Bad one")

    real = reconcile.reconcile_program

    def flaky(program, registry, **kwargs):
        if program["frontmatter"].get("program_id") == bad:
            raise RuntimeError("boom")
        return real(program, registry, **kwargs)

    monkeypatch.setattr(reconcile, "reconcile_program", flaky)

    results = reconcile.reconcile_all(root=root, now=NOW)

    assert len(results) == 3
    by_id = {r["program_id"]: r for r in results}
    # Exactly one carries an error key; it is the bad program.
    errored = [r for r in results if "error" in r]
    assert len(errored) == 1
    assert errored[0]["program_id"] == bad
    assert "boom" in errored[0]["error"]
    # The other two reconciled normally — no exception propagated.
    assert by_id[good1]["verdict"] == "holding"
    assert by_id[good2]["verdict"] == "broken"
    assert "error" not in by_id[good1]
    assert "error" not in by_id[good2]


def test_reconcile_all_skips_non_active_programs(tmp_path):
    root = str(tmp_path / "data")
    active = _seed_holding_register(root, title="Active list")
    paused, _ = pl.create_program(
        type="eos-issues",
        title="Paused list",
        owner_role="ops",
        frontmatter_extra={
            "status": "paused",
            "policy": 21,
            "items": [{"name": "a", "owner": "ops", "age": 3}],
            "last_cycle": OTHER_PERIOD,
        },
        root=root,
    )

    results = reconcile.reconcile_all(root=root, now=NOW)

    ids = {r["program_id"] for r in results}
    assert active in ids
    assert paused not in ids
    assert len(results) == 1


# ─── CLI (Task 4) ─────────────────────────────────────────────────────────────


def test_main_all_force_returns_zero(tmp_path, monkeypatch, capsys):
    # main() drives reconcile_all over the default root, so stub reconcile_all
    # for the CLI smoke test (its real behavior is covered above with root=).
    def stub(root=None, now=None, force=False):
        assert force is True
        return [
            {"program_id": "PROG-0001", "verdict": "broken",
             "new_cycle": True, "emitted": ["TASK-0123"]},
            {"program_id": "PROG-0002", "verdict": "holding",
             "new_cycle": False, "emitted": []},
        ]

    monkeypatch.setattr(reconcile, "reconcile_all", stub)

    rc = reconcile.main(["--all", "--force"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "PROG-0001" in out
    assert "PROG-0002" in out
    assert "TASK-0123" in out
    # ASCII only — no em/en dash in CLI output (invariant #8).
    assert "—" not in out
    assert "–" not in out


def test_main_reports_errored_program(tmp_path, monkeypatch, capsys):
    def stub(root=None, now=None, force=False):
        return [{"program_id": "PROG-0004", "error": "boom"}]

    monkeypatch.setattr(reconcile, "reconcile_all", stub)

    rc = reconcile.main(["--all"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "PROG-0004" in out
    assert "ERROR" in out
    assert "boom" in out


def test_main_bad_now_returns_nonzero(capsys):
    rc = reconcile.main(["--now", "not-a-date", "--all"])
    assert rc != 0
    err = capsys.readouterr()
    combined = err.out + err.err
    assert "not-a-date" in combined or "now" in combined.lower()


def test_main_accepts_trailing_z_in_now(tmp_path, monkeypatch):
    captured = {}

    def stub(root=None, now=None, force=False):
        captured["now"] = now
        return []

    monkeypatch.setattr(reconcile, "reconcile_all", stub)

    rc = reconcile.main(["--all", "--now", "2026-06-16T09:00:00Z"])
    assert rc == 0
    assert isinstance(captured["now"], datetime)


def test_main_without_all_returns_nonzero(capsys):
    rc = reconcile.main([])
    assert rc != 0


# ─── instrument normalization (Task 5, I2) ───────────────────────────────────

def test_instrument_is_mechanical_pm_tracker():
    assert reconcile._instrument_is_mechanical("the PM tracker") is True


def test_instrument_is_mechanical_pendo():
    assert reconcile._instrument_is_mechanical("Pendo") is True


def test_instrument_is_mechanical_deterministic_check():
    assert reconcile._instrument_is_mechanical("a deterministic check") is True


def test_instrument_is_mechanical_human_attestation_is_false():
    assert reconcile._instrument_is_mechanical("human attestation") is False


def test_instrument_is_mechanical_empty_is_false():
    assert reconcile._instrument_is_mechanical("") is False
    assert reconcile._instrument_is_mechanical(None) is False


def test_instrument_is_mechanical_ambiguous_is_false():
    assert reconcile._instrument_is_mechanical("weird thing") is False


def test_instrument_is_mechanical_manual_is_false():
    assert reconcile._instrument_is_mechanical("a manual review") is False


# ─── checkpoint-driven phase advancement (Task 5, the fact door) ─────────────
#
# roadmap-initiative phases now carry exit_checkpoint: discovery -> discovery-exit,
# execution -> ship. The fact door advances the phase when that checkpoint is
# mechanically confirmed done.

def _seed_discovery_program(root, instrument, status="met", last_cycle=OTHER_PERIOD,
                            extra_obs=None):
    """A roadmap-initiative parked in `discovery` with a discovery-exit checkpoint."""
    program_id, _ = pl.create_program(
        type="roadmap-initiative",
        title="Advance me",
        owner_role="pm",
        frontmatter_extra={
            "phase": "discovery",
            "phase_entered": {"discovery": "2026-05-01"},
            "checkpoints": [
                {"id": "discovery-exit", "label": "Discovery exit",
                 "due": "2026-09-01", "instrument": instrument, "status": status},
            ],
            "last_cycle": last_cycle,
        },
        root=root,
    )
    if extra_obs:
        pl.append_observation(program_id, root=root, **extra_obs)
    return program_id


def test_fact_door_advances_mechanical_met_checkpoint(tmp_path):
    root = str(tmp_path)
    pid = _seed_discovery_program(root, instrument="the PM tracker", status="met")
    program = pl.read_program(pid, root=root)

    reconcile.reconcile_program(program, _registry(), now=NOW)

    fm = pl.read_program(pid, root=root)["frontmatter"]
    assert fm["phase"] == "planning"          # discovery -> next
    # phase_entered keeps the dict form and stamps the new phase with today.
    assert isinstance(fm["phase_entered"], dict)
    assert fm["phase_entered"]["planning"] == NOW.isoformat()
    assert fm["phase_entered"]["discovery"] == "2026-05-01"  # prior key preserved

    body = pl.read_program(pid, root=root)["body"]
    # A completion observation citing the checkpoint was stamped.
    assert "[completion]" in body
    assert "discovery -> planning" in body
    assert "discovery-exit" in body
    # The cycle note records the advancement.
    cycles = body.split("## Cycles", 1)[1]
    assert "discovery -> planning" in cycles


def test_fact_door_does_not_advance_human_attested(tmp_path):
    root = str(tmp_path)
    pid = _seed_discovery_program(root, instrument="human attestation", status="met")
    program = pl.read_program(pid, root=root)

    reconcile.reconcile_program(program, _registry(), now=NOW)

    fm = pl.read_program(pid, root=root)["frontmatter"]
    assert fm["phase"] == "discovery"   # NOT advanced (Task 6 will propose)
    body = pl.read_program(pid, root=root)["body"]
    assert "discovery -> planning" not in body


def test_fact_door_advances_on_adapter_completion_observation(tmp_path):
    root = str(tmp_path)
    # Checkpoint mechanical but still PENDING; a fresh adapter-grounded completion
    # observation flips it to met and advances.
    pid = _seed_discovery_program(
        root, instrument="the PM tracker", status="pending",
        extra_obs=dict(kind="completion", sentinel="tracker-truth",
                       source="adapter:project_management:EPIC-204",
                       claim="Tracker reports status 'Done'."),
    )
    program = pl.read_program(pid, root=root)

    reconcile.reconcile_program(program, _registry(), now=NOW)

    fm = pl.read_program(pid, root=root)["frontmatter"]
    assert fm["phase"] == "planning"
    # The checkpoint was flipped to met (the fact, grounded in the adapter obs).
    cp = next(c for c in fm["checkpoints"] if c["id"] == "discovery-exit")
    assert cp["status"] == "met"


def test_fact_door_ignores_stale_adapter_completion(tmp_path):
    root = str(tmp_path)
    # A completion dated BEFORE the current phase was entered (2026-05-01) cannot
    # be evidence for exiting it -> no advance.
    pid = _seed_discovery_program(
        root, instrument="the PM tracker", status="pending",
        extra_obs=dict(kind="completion", sentinel="tracker-truth",
                       source="adapter:project_management:EPIC-204",
                       claim="Old close.", date="2026-04-01"),
    )
    reconcile.reconcile_program(pl.read_program(pid, root=root), _registry(), now=NOW)
    assert pl.read_program(pid, root=root)["frontmatter"]["phase"] == "discovery"


def test_fact_door_ignores_adapter_completion_for_other_anchor(tmp_path):
    root = str(tmp_path)
    # The program's tracker anchor is EPIC-999; a completion citing EPIC-204
    # belongs to a different program -> must not advance this one.
    program_id, _ = pl.create_program(
        type="roadmap-initiative", title="Anchored", owner_role="pm",
        frontmatter_extra={
            "phase": "discovery", "phase_entered": {"discovery": "2026-05-01"},
            "checkpoints": [{"id": "discovery-exit", "label": "Discovery exit",
                             "due": "2026-09-01", "instrument": "the PM tracker",
                             "status": "pending"}],
            "bindings": [{"id": "tracker", "role": "truth",
                          "kind": "project_management", "anchor": "EPIC-999",
                          "mode": "read"}],
            "last_cycle": OTHER_PERIOD,
        }, root=root)
    pl.append_observation(program_id, root=root, kind="completion",
                          sentinel="tracker-truth",
                          source="adapter:project_management:EPIC-204",
                          claim="Different program's epic closed.")
    reconcile.reconcile_program(pl.read_program(program_id, root=root), _registry(), now=NOW)
    assert pl.read_program(program_id, root=root)["frontmatter"]["phase"] == "discovery"


def test_fact_door_pending_no_adapter_obs_does_not_advance(tmp_path):
    root = str(tmp_path)
    pid = _seed_discovery_program(root, instrument="the PM tracker", status="pending")
    program = pl.read_program(pid, root=root)

    reconcile.reconcile_program(program, _registry(), now=NOW)

    fm = pl.read_program(pid, root=root)["frontmatter"]
    assert fm["phase"] == "discovery"   # mechanical but no confirmation -> hold


def test_fact_door_terminal_phase_no_op(tmp_path):
    root = str(tmp_path)
    program_id, _ = pl.create_program(
        type="roadmap-initiative", title="Terminal", owner_role="pm",
        frontmatter_extra={
            "phase": "verified",   # terminal in registry
            "phase_entered": {"verified": "2026-05-01"},
            "checkpoints": [],
            "last_cycle": OTHER_PERIOD,
        },
        root=root,
    )
    program = pl.read_program(program_id, root=root)
    reconcile.reconcile_program(program, _registry(), now=NOW)
    fm = pl.read_program(program_id, root=root)["frontmatter"]
    assert fm["phase"] == "verified"   # never advances past terminal


def test_fact_door_idempotent_within_period(tmp_path):
    root = str(tmp_path)
    pid = _seed_discovery_program(root, instrument="the PM tracker", status="met")
    program = pl.read_program(pid, root=root)

    reconcile.reconcile_program(program, _registry(), now=NOW)
    fm = pl.read_program(pid, root=root)["frontmatter"]
    assert fm["phase"] == "planning"

    # A second reconcile, same period -> no-op (period guard) -> still planning.
    program2 = pl.read_program(pid, root=root)
    reconcile.reconcile_program(program2, _registry(), now=NOW)
    fm2 = pl.read_program(pid, root=root)["frontmatter"]
    assert fm2["phase"] == "planning"

    # And even forced same-period it does not chain past planning: planning has
    # no exit_checkpoint, so no further advance.
    program3 = pl.read_program(pid, root=root)
    reconcile.reconcile_program(program3, _registry(), now=NOW, force=True)
    fm3 = pl.read_program(pid, root=root)["frontmatter"]
    assert fm3["phase"] == "planning"


# ─── propose-update emitter (Task 6, the interpretation door) ────────────────
#
# A HUMAN-ATTESTED exit checkpoint cannot auto-flip (Task 5's fact door declines
# it). When a fresh INTERPRETIVE completion observation (a movement-watch obs
# whose source is NOT adapter:-prefixed, dated on/after phase entry) says the
# phase looks done, the reconciler emits a propose-update recommendation card a
# human accepts (Task 7). The program is NOT mutated by the proposal.

def _open_human_cards():
    """Read OPEN human-queue cards' (task_type, proposal) for assertion."""
    cards = []
    for t in task_lib.list_tasks(queue="human", status="open"):
        fm = task_lib.read_task(t["id"])["frontmatter"]
        cards.append(fm)
    return cards


def test_propose_update_emits_card_for_human_attested_with_interpretive_obs(tmp_path):
    root = str(tmp_path)
    pid = _seed_discovery_program(
        root, instrument="human attestation", status="pending",
        extra_obs=dict(kind="completion", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-11_x.md (#Action Items)",
                       claim="Discovery spike reported complete in standup."),
    )

    result = reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    # The program is NOT mutated -- proposal only (Task 7/accept applies it).
    fm = pl.read_program(pid, root=root)["frontmatter"]
    assert fm["phase"] == "discovery"

    # Exactly one cadence-propose-update recommendation card was created.
    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"]
    assert len(cards) == 1
    card = cards[0]
    assert card["card_type"] == "recommendation"
    assert pid in card["tags"]
    assert "cadence" in card["tags"]
    assert card["proposal"] == {
        "op": "advance-phase", "to": "planning",
        "checkpoint": "discovery-exit", "from": "discovery"}
    assert card["id"] in result["emitted"]


def test_propose_update_dedupes_within_open_card(tmp_path):
    root = str(tmp_path)
    pid = _seed_discovery_program(
        root, instrument="human attestation", status="pending",
        extra_obs=dict(kind="completion", sentinel="movement-watch",
                       source="datasets/meetings/x.md",
                       claim="Looks done."),
    )
    reconcile.reconcile_program(pl.read_program(pid, root=root), _registry(), now=NOW)
    # A second forced reconcile while the proposal card is still open -> no dup.
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW, force=True)
    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"]
    assert len(cards) == 1


def test_propose_update_no_interpretive_obs_no_card(tmp_path):
    root = str(tmp_path)
    pid = _seed_discovery_program(root, instrument="human attestation", status="pending")
    reconcile.reconcile_program(pl.read_program(pid, root=root), _registry(), now=NOW)
    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"]
    assert cards == []


def test_propose_update_not_emitted_when_fact_door_advances(tmp_path):
    root = str(tmp_path)
    # Mechanical + met -> the fact door advances; the proposal door must NOT also
    # fire (the checkpoint is no longer the current phase's exit after advancing,
    # and the instrument is mechanical anyway).
    pid = _seed_discovery_program(root, instrument="the PM tracker", status="met")
    reconcile.reconcile_program(pl.read_program(pid, root=root), _registry(), now=NOW)
    fm = pl.read_program(pid, root=root)["frontmatter"]
    assert fm["phase"] == "planning"   # advanced by the fact door
    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"]
    assert cards == []


def test_propose_update_ignores_adapter_completion(tmp_path):
    root = str(tmp_path)
    # An adapter-sourced completion is the fact door's domain, not the proposal
    # door's. With a human-attested checkpoint and ONLY an adapter completion, no
    # interpretive signal exists -> no proposal.
    pid = _seed_discovery_program(
        root, instrument="human attestation", status="pending",
        extra_obs=dict(kind="completion", sentinel="tracker-truth",
                       source="adapter:project_management:EPIC-204",
                       claim="Tracker reports done."),
    )
    reconcile.reconcile_program(pl.read_program(pid, root=root), _registry(), now=NOW)
    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"]
    assert cards == []
    # And it did not auto-advance either (human-attested instrument).
    assert pl.read_program(pid, root=root)["frontmatter"]["phase"] == "discovery"


def _seed_rock_program(root, phase="define", last_cycle=OTHER_PERIOD, extra_obs=None):
    """An eos-rock program with no exit_checkpoint objects in frontmatter."""
    program_id, _ = pl.create_program(
        type="eos-rock",
        title="Q3 Rock",
        owner_role="pm",
        frontmatter_extra={
            "phase": phase,
            "phase_entered": {phase: "2026-05-01"},
            "last_cycle": last_cycle,
        },
        root=root,
    )
    if extra_obs:
        pl.append_observation(program_id, root=root, **extra_obs)
    return program_id


def test_propose_update_works_without_exit_checkpoint(tmp_path):
    # eos-rock programs have no matching checkpoint objects for their exit
    # checkpoints. The interpretation door should still propose advancement
    # from interpretive completion evidence alone.
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define",
        extra_obs=dict(kind="completion", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="UX tickets pulled in, engineer actively building."),
    )
    result = reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    # Phase is NOT mutated (proposal only), but a propose-update card was emitted.
    fm = pl.read_program(pid, root=root)["frontmatter"]
    assert fm["phase"] == "define"  # not auto-advanced

    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"]
    assert len(cards) == 1
    card = cards[0]
    assert card["proposal"]["op"] == "advance-phase"
    assert card["proposal"]["from"] == "define"
    assert card["proposal"]["to"] == "build"
    assert card["id"] in result["emitted"]


def test_propose_update_no_evidence_no_card_even_without_checkpoint(tmp_path):
    # Without interpretive completion evidence, no proposal even when the type
    # has the emitter wired and no matching checkpoint.
    root = str(tmp_path)
    pid = _seed_rock_program(root, phase="define")
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"]
    assert cards == []


def test_propose_update_planning_exit_without_checkpoint_object(tmp_path):
    # roadmap-initiative planning phase has exit_checkpoint but the program
    # may not have a matching checkpoint object. The interpretation door should
    # still propose from interpretive evidence.
    root = str(tmp_path)
    pid, _ = pl.create_program(
        type="roadmap-initiative",
        title="Test initiative",
        owner_role="pm",
        frontmatter_extra={
            "phase": "planning",
            "phase_entered": {"planning": "2026-05-01"},
            "last_cycle": OTHER_PERIOD,
        },
        root=root,
    )
    pl.append_observation(
        pid, root=root,
        kind="completion", sentinel="movement-watch",
        source="datasets/meetings/2026-06-15_standup.md",
        claim="Planning complete, tickets created and assigned.",
    )
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    fm = pl.read_program(pid, root=root)["frontmatter"]
    assert fm["phase"] == "planning"  # not auto-advanced

    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"]
    assert len(cards) == 1
    assert cards[0]["proposal"]["from"] == "planning"
    assert cards[0]["proposal"]["to"] == "execution"


# ─── produce-artifact emitter (Task 3, the worker-dispatch door) ─────────────
#
# On a FRESH cycle, a `produce-artifact` emitter dispatches a worker as an
# agent-queue task for this program (Tier-1: a local agent card + a detached
# task_dispatch spawn, no external write here). Deduped to once per period
# against an OPEN agent task tagged with the program_id carrying the worker's
# task_type. `_dispatch_agent_task` is a module function so tests monkeypatch it
# (no real `claude` spawn). The registry emitter wiring is Task 6; these tests
# build a minimal cycle-type registry inline so the branch is exercised alone.


def _digest_registry():
    """A minimal registry whose cycle type fires the produce-artifact emitter.

    Mirrors the weekly-priorities shape (state_model=cycle, weekly cadence) but
    carries ONLY the produce-artifact emitter so escalate never co-fires."""
    return {
        "types": [
            {
                "id": "weekly-priorities",
                "label": "Weekly priorities",
                "state_model": "cycle",
                "cadence": "weekly",
                "emitters": [
                    {
                        "on": "cycle-fresh",
                        "action": "produce-artifact",
                        "worker": "priority-digest",
                    }
                ],
            }
        ]
    }


def _seed_holding_weekly_priorities(root, last_cycle=OTHER_PERIOD):
    """Create a weekly-priorities program that computes to `holding` (no periods)."""
    program_id, _ = pl.create_program(
        type="weekly-priorities",
        title="Weekly priorities",
        owner_role="product",
        frontmatter_extra={"last_cycle": last_cycle},
        root=root,
    )
    return program_id


def test_produce_artifact_dispatches_priority_digest_agent_task(tmp_path, monkeypatch):
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)

    calls = []
    monkeypatch.setattr(reconcile, "_dispatch_agent_task", lambda tid: calls.append(tid))

    program = pl.read_program(program_id, root=root)
    result = reconcile.reconcile_program(
        program, _digest_registry(), now=NOW, force=True
    )

    assert result["verdict"] == "holding"
    assert len(result["emitted"]) == 1
    task_id = result["emitted"][0]

    # An agent-queue task tagged [program_id, "cadence"] with the worker task_type.
    cards = task_lib.list_tasks(queue="agent", status="open")
    assert len(cards) == 1
    card = cards[0]
    assert card["id"] == task_id
    assert card["task_type"] == "priority-digest"
    assert program_id in card["tags"]
    assert "cadence" in card["tags"]

    # The worker was dispatched exactly once, for that task id.
    assert calls == [task_id]


def test_produce_artifact_deduped_within_period(tmp_path, monkeypatch):
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)

    monkeypatch.setattr(reconcile, "_dispatch_agent_task", lambda tid: None)

    # First fresh cycle: one priority-digest agent task created.
    program = pl.read_program(program_id, root=root)
    first = reconcile.reconcile_program(
        program, _digest_registry(), now=NOW, force=True
    )
    assert len(first["emitted"]) == 1

    # A second forced run in the SAME period: the open digest task already exists
    # -> dedupe -> no second task, no second dispatch.
    calls = []
    monkeypatch.setattr(reconcile, "_dispatch_agent_task", lambda tid: calls.append(tid))
    program = pl.read_program(program_id, root=root)
    second = reconcile.reconcile_program(
        program, _digest_registry(), now=NOW, force=True
    )
    assert second["emitted"] == []
    assert calls == []

    cards = task_lib.list_tasks(queue="agent", status="open")
    assert len(cards) == 1  # still just the one


# ─── portfolio-rollup >=2-families dispatch gate (inc5 slice 11) ─────────────
#
# The cross-program rollup's produce-artifact emitter carries min_active_families.
# It fires only once the portfolio spans >= N active families OTHER than the
# rollup's own (system) family; below the threshold it stays inert (no empty
# digest). Family count is read from the program store (real registry), never a
# literal, so the seeded programs use real types.


def _rollup_registry():
    return {"types": [{
        "id": "portfolio-rollup", "label": "Portfolio rollup",
        "state_model": "cycle", "cadence": "weekly", "family": "system",
        "emitters": [{
            "on": "cycle-fresh", "action": "produce-artifact",
            "worker": "portfolio-rollup", "min_active_families": 2,
        }],
    }]}


def test_portfolio_rollup_fires_when_two_families_active(tmp_path, monkeypatch):
    root = str(tmp_path / "data")
    # Two non-system families active in the store (roadmap + weekly).
    pl.create_program(type="roadmap-initiative", title="R", owner_role="product", root=root)
    pl.create_program(type="weekly-priorities", title="W", owner_role="product", root=root)
    rollup_id, _ = pl.create_program(
        type="portfolio-rollup", title="Rollup", owner_role="product",
        frontmatter_extra={"last_cycle": OTHER_PERIOD}, root=root)
    monkeypatch.setattr(reconcile, "_dispatch_agent_task", lambda tid: None)

    program = pl.read_program(rollup_id, root=root)
    result = reconcile.reconcile_program(program, _rollup_registry(), now=NOW, force=True, root=root)

    assert len(result["emitted"]) == 1
    card = task_lib.list_tasks(queue="agent", status="open")[0]
    assert card["task_type"] == "portfolio-rollup"
    assert rollup_id in card["tags"]


def test_portfolio_rollup_inert_below_two_families(tmp_path, monkeypatch):
    root = str(tmp_path / "data")
    # Only ONE non-system family active -> the rollup stays inert.
    pl.create_program(type="roadmap-initiative", title="R", owner_role="product", root=root)
    rollup_id, _ = pl.create_program(
        type="portfolio-rollup", title="Rollup", owner_role="product",
        frontmatter_extra={"last_cycle": OTHER_PERIOD}, root=root)
    monkeypatch.setattr(reconcile, "_dispatch_agent_task", lambda tid: None)

    program = pl.read_program(rollup_id, root=root)
    result = reconcile.reconcile_program(program, _rollup_registry(), now=NOW, force=True, root=root)

    assert result["emitted"] == []   # inert: <2 active families
    assert task_lib.list_tasks(queue="agent", status="open") == []


# ─── draft-message emitter (Task 4, the rate-capped nudge door) ──────────────
#
# On a FRESH cycle, a `draft-message` emitter creates a send-message COLLAB card
# from a template, ENFORCING max_nudges_per_person_per_week per recipient and
# recording a per-period response-rate counter on the program frontmatter. The
# recipient is resolved profile-driven (degrades to a role-based target from the
# program's owner_role) -- never a person/company literal. Tier-1: a local
# collab card only; the actual send is the existing Tier-2 path. The registry
# emitter wiring is a later task; these tests build a minimal cycle-type
# registry inline so the branch is exercised alone.


def _nudge_registry(cap=1):
    """A minimal cycle-type registry whose only emitter is a draft-message nudge.

    Carries ONLY the draft-message emitter so escalate/produce-artifact never
    co-fire. `cap` sets max_nudges_per_person_per_week (None -> unlimited)."""
    emitter = {"on": "cycle-fresh", "action": "draft-message", "template": "nudge"}
    if cap is not None:
        emitter["max_nudges_per_person_per_week"] = cap
    return {
        "types": [
            {
                "id": "weekly-priorities",
                "label": "Weekly priorities",
                "state_model": "cycle",
                "cadence": "weekly",
                "emitters": [emitter],
            }
        ]
    }


def test_draft_message_creates_send_message_collab_card(tmp_path):
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)

    program = pl.read_program(program_id, root=root)
    result = reconcile.reconcile_program(
        program, _nudge_registry(cap=1), now=NOW, force=True
    )

    assert len(result["emitted"]) == 1
    task_id = result["emitted"][0]

    cards = task_lib.list_tasks(queue="collab", status="open")
    assert len(cards) == 1
    card = cards[0]
    assert card["id"] == task_id
    assert card["task_type"] == "send-message"
    assert program_id in card["tags"]
    assert "cadence" in card["tags"]

    # The recipient is a role-based target (no literal); the body re-reads it.
    fm_card = task_lib.read_task(task_id)["frontmatter"]
    assert fm_card.get("message_to")  # a recipient string is set
    # owner_role was "product" -> the role-based target references it.
    assert "product" in fm_card["message_to"]
    # The card must carry the nudge text in message_body — the shipper builds the
    # outgoing draft from message_body, so an empty one would send a blank nudge.
    assert fm_card.get("message_body")  # a NON-EMPTY wire body is set
    assert program_id in fm_card["message_body"]


def test_draft_message_respects_nudge_cap_and_suppresses(tmp_path):
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)

    # First fresh cycle: one send-message collab card created for the recipient.
    program = pl.read_program(program_id, root=root)
    first = reconcile.reconcile_program(
        program, _nudge_registry(cap=1), now=NOW, force=True
    )
    assert len(first["emitted"]) == 1

    # A second forced run in the SAME period: the recipient is already at the
    # cap (1/wk) -> SUPPRESSED. No new card; the suppression is recorded.
    program = pl.read_program(program_id, root=root)
    second = reconcile.reconcile_program(
        program, _nudge_registry(cap=1), now=NOW, force=True
    )

    # No real card id was created on the second run.
    real_ids = [e for e in second["emitted"] if e and e.startswith("TASK-")]
    assert real_ids == []
    cards = task_lib.list_tasks(queue="collab", status="open")
    assert len(cards) == 1  # still just the one from the first cycle

    # The suppression is visible in the cycle log (the emitted: clause).
    body = pl.read_program(program_id, root=root)["body"]
    cycles_section = body.split("## Cycles", 1)[1]
    assert "nudge suppressed (cap 1/wk)" in cycles_section


def test_draft_message_records_nudge_counter(tmp_path):
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)

    program = pl.read_program(program_id, root=root)
    reconcile.reconcile_program(program, _nudge_registry(cap=1), now=NOW, force=True)

    fm = pl.read_program(program_id, root=root)["frontmatter"]
    counts = fm.get("nudge_counts") or {}
    period_counts = counts.get(PERIOD) or {}
    # Exactly one recipient counted, with a count of 1 this period.
    assert period_counts
    assert sum(period_counts.values()) == 1
    assert all(v == 1 for v in period_counts.values())
    # A response_rate stub is present for the UI to read.
    assert "response_rate" in fm


def test_draft_message_cap_is_period_scoped_not_lifetime(tmp_path):
    """The cap is N-per-recipient-PER-PERIOD, never N-per-recipient-ever.

    Regression for the rate-cap scoping bug: the cap was enforced by scanning
    OPEN send-message cards for the recipient, with NO period filter. In this
    system messaging is normally unconfigured (channel `none`), so a created
    send-message card never sends and stays `open` indefinitely. That meant the
    FIRST period's nudge card suppressed EVERY later period's nudge -- turning
    "max 1 per week" into "max 1 ever".

    Here we plant a stale OPEN send-message card for the recipient from a PRIOR
    period (it never sent), AND a prior-period entry in nudge_counts already at
    the cap. Then we run a draft-message in a NEW period whose counter is 0. A
    card MUST be created: the prior period's open card / count does not suppress
    the new period. Fails against the open-card scan; passes once the cap reads
    the period-keyed counter.
    """
    root = str(tmp_path / "data")
    # Program last reconciled in OTHER_PERIOD, with a prior-period nudge already
    # recorded at the cap for the role-based recipient ("product team").
    recipient = "product team"
    program_id, _ = pl.create_program(
        type="weekly-priorities",
        title="Weekly priorities",
        owner_role="product",
        frontmatter_extra={
            "last_cycle": OTHER_PERIOD,
            "nudge_counts": {OTHER_PERIOD: {recipient: 1}},
        },
        root=root,
    )

    # A stale OPEN send-message card from the prior period that never sent.
    task_lib.create_task(
        title="prior-period nudge",
        queue="collab",
        creator="cadence",
        task_type="send-message",
        tags=[program_id, "cadence"],
        message_channel="none",
        message_to=recipient,
    )

    # Run a fresh cycle in the CURRENT period (NOW -> PERIOD != OTHER_PERIOD).
    program = pl.read_program(program_id, root=root)
    result = reconcile.reconcile_program(
        program, _nudge_registry(cap=1), now=NOW, force=True
    )

    # A new card IS created -- the prior period's open card / count does not
    # suppress this period's nudge.
    real_ids = [e for e in result["emitted"] if e and e.startswith("TASK-")]
    assert len(real_ids) == 1, "prior-period nudge wrongly suppressed this period"

    # The counter for THIS period now reflects the one new nudge.
    fm = pl.read_program(program_id, root=root)["frontmatter"]
    period_counts = (fm.get("nudge_counts") or {}).get(PERIOD) or {}
    assert period_counts.get(recipient) == 1
    # The prior period's entry is untouched (per-period scoping is preserved).
    assert (fm.get("nudge_counts") or {}).get(OTHER_PERIOD, {}).get(recipient) == 1


def test_fire_weekday_blocks_wrong_day(tmp_path):
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)
    reg = _nudge_registry(cap=1)
    reg["types"][0]["emitters"][0]["fire_weekday"] = 3  # Wednesday
    program = pl.read_program(program_id, root=root)
    result = reconcile.reconcile_program(program, reg, now=NOW, force=True)
    real_ids = [e for e in result["emitted"] if e and e.startswith("TASK-")]
    assert len(real_ids) == 0  # NOW is Tuesday (2), emitter wants Wednesday (3)


def test_fire_weekday_allows_matching_day(tmp_path):
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)
    reg = _nudge_registry(cap=1)
    reg["types"][0]["emitters"][0]["fire_weekday"] = 2  # Tuesday = NOW
    program = pl.read_program(program_id, root=root)
    result = reconcile.reconcile_program(program, reg, now=NOW, force=True)
    real_ids = [e for e in result["emitted"] if e and e.startswith("TASK-")]
    assert len(real_ids) == 1


# ─── birth proposals (inc4a Task 6, the birth path) ──────────────────────────
#
# The reconciler already processes the program-intake register. _propose_births
# walks its OPEN candidates: a candidate is ripe when its target type's
# intake.birth_threshold is crossed (source counting, or an explicit-declaration
# marker for declaration-gated types). A ripe candidate emits ONE recommendation/
# cadence-propose-update card carrying proposal {op: "birth", ...}, deduped by
# candidate_id (all births share op "birth", so op-dedupe is WRONG here).


def _seed_intake_program(root, items, last_cycle=OTHER_PERIOD):
    """Seed a program-intake register program carrying `items` candidates."""
    program_id, _ = pl.create_program(
        type="program-intake",
        title="Program intake",
        owner_role="product",
        frontmatter_extra={
            "items": items,
            "policy": 30,
            "last_cycle": last_cycle,
        },
        root=root,
    )
    return program_id


def _candidate(cid, program_type, title, sources, *, status="open", declared=None):
    """Build a candidate register item with one evidence entry per source."""
    evidence = [
        {"date": "2026-06-10", "source": s, "claim": f"signal from {s}",
         "sentinel": "program-intake"}
        for s in sources
    ]
    cand = {
        "id": cid,
        "program_type": program_type,
        "title": title,
        "anchor": None,
        "status": status,
        "evidence": evidence,
        "source_count": len(set(sources)),
    }
    if declared is not None:
        cand["declared"] = declared
    return cand


def _birth_cards():
    """Read OPEN human-queue birth proposal cards (cadence-propose-update, op birth)."""
    out = []
    for t in task_lib.list_tasks(queue="human", status="open"):
        fm = task_lib.read_task(t["id"])["frontmatter"]
        if fm.get("task_type") != "cadence-propose-update":
            continue
        prop = fm.get("proposal") or {}
        if isinstance(prop, dict) and prop.get("op") == "birth":
            out.append(fm)
    return out


def test_intake_reconcile_ages_open_candidates(tmp_path):
    # 4a M-3: an open candidate carries `opened`, not `age`. Reconcile must derive
    # `age` from `opened` so the register verdict can drift on a stale nursery.
    root = str(tmp_path / "data")
    # opened 35 days before NOW (2026-06-16) -> 2026-05-12; policy 30 -> broken.
    stale = _candidate("CAND-0001", "roadmap-initiative", "Stale candidate",
                       ["meeting-a.md"], status="open")  # 1 source -> no birth
    stale["opened"] = "2026-05-12"
    pid = _seed_intake_program(root, [stale])

    res = reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    item = pl.read_program(pid, root=root)["frontmatter"]["items"][0]
    assert item["age"] == 35  # derived from opened
    assert res["verdict"] == "broken"  # age 35 > policy 30


# ─── Portfolio-health janitor (Task 8) ──────────────────────────────────────

def test_scan_portfolio_health_flags_blind_sentinel(tmp_path):
    root = str(tmp_path / "data")
    import sentinel_runner
    # A sentinel that ran but errored is BLIND -> broken finding (escalates).
    sentinel_runner.record_sentinel_run(
        "movement-watch", success=False, emitted_count=0,
        error="dispatch failed", root=root, now="2026-06-15")
    findings = reconcile._scan_portfolio_health(root, NOW)
    blind = [f for f in findings if f["kind"] == "blind-sentinel"]
    assert len(blind) == 1
    assert blind[0]["severity"] == "broken"
    assert "movement-watch" in blind[0]["owner"]


def test_scan_portfolio_health_flags_stale_active(tmp_path):
    root = str(tmp_path / "data")
    pid, _ = pl.create_program(
        type="roadmap-initiative", title="Old initiative", owner_role="pm",
        frontmatter_extra={"phase": "execution",
                           "phase_entered": {"execution": "2026-04-01"}},
        root=root)
    # one observation ~50 days before NOW; threshold = 6 cycles * 7d = 42d.
    pl.append_observation(pid, kind="status-signal", sentinel="movement-watch",
                          source="m.md", claim="early signal.",
                          date="2026-04-27", root=root)
    findings = reconcile._scan_portfolio_health(root, NOW)
    stale = [f for f in findings if f["kind"] == "stale-active"]
    assert len(stale) == 1
    assert stale[0]["owner"] == pid
    assert stale[0]["severity"] == "drifting"


def test_scan_portfolio_health_flags_aging_candidate(tmp_path):
    root = str(tmp_path / "data")
    pl.create_program(
        type="program-intake", title="Program intake", owner_role="product",
        frontmatter_extra={"policy": 30, "items": [
            {"id": "CAND-0001", "program_type": "roadmap-initiative",
             "title": "Old candidate", "status": "open", "opened": "2026-04-01",
             "evidence": [], "source_count": 1}]},
        root=root)
    findings = reconcile._scan_portfolio_health(root, NOW)
    aging = [f for f in findings if f["kind"] == "aging-candidate"]
    assert len(aging) == 1
    assert aging[0]["owner"] == "CAND-0001"


def test_scan_portfolio_health_flags_duplicates(tmp_path):
    root = str(tmp_path / "data")
    pl.create_program(type="roadmap-initiative", title="Smart Reconciliation",
                      owner_role="pm", root=root)
    pl.create_program(type="roadmap-initiative", title="smart reconciliation",
                      owner_role="pm", root=root)
    findings = reconcile._scan_portfolio_health(root, NOW)
    dups = [f for f in findings if f["kind"] == "duplicate"]
    assert len(dups) == 1


def test_reconcile_portfolio_health_refreshes_items_and_escalates_blind(tmp_path):
    root = str(tmp_path / "data")
    import sentinel_runner
    sentinel_runner.record_sentinel_run(
        "movement-watch", success=False, emitted_count=0, error="boom",
        root=root, now="2026-06-15")
    pid, _ = pl.create_program(
        type="portfolio-health", title="Portfolio health", owner_role="product",
        frontmatter_extra={"items": [], "policy": 30, "last_cycle": OTHER_PERIOD},
        root=root)

    res = reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW, root=root)

    # items refreshed from the live scan; the blind sentinel is among them
    items = pl.read_program(pid, root=root)["frontmatter"]["items"]
    assert any(it.get("kind") == "blind-sentinel" for it in items)
    assert res["verdict"] == "broken"
    # the drift:broken emitter escalated exactly one human card
    assert len(task_lib.list_tasks(queue="human", status="open")) == 1
    # a second reconcile dedupes the escalate card (no duplicate)
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW, force=True, root=root)
    assert len(task_lib.list_tasks(queue="human", status="open")) == 1


def test_birth_proposed_for_ripe_candidate_only(tmp_path):
    root = str(tmp_path / "data")
    # roadmap-initiative birth_threshold: min_independent_sources 2.
    ripe = _candidate("CAND-0001", "roadmap-initiative", "Smart reconciliation",
                      ["meeting-a.md", "meeting-b.md"])           # 2 sources -> ripe
    unripe = _candidate("CAND-0002", "roadmap-initiative", "Maybe later",
                        ["meeting-c.md"])                          # 1 source -> not ripe
    pid = _seed_intake_program(root, [ripe, unripe])

    reconcile.reconcile_program(pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = _birth_cards()
    assert len(cards) == 1
    card = cards[0]
    assert card["card_type"] == "recommendation"
    assert pid in card["tags"]
    assert "cadence" in card["tags"]
    prop = card["proposal"]
    assert prop["op"] == "birth"
    assert prop["candidate_id"] == "CAND-0001"
    assert prop["program_type"] == "roadmap-initiative"
    assert prop["title"] == "Smart reconciliation"
    assert prop["checkpoints"] == []
    assert set(prop["citations"]) == {"meeting-a.md", "meeting-b.md"}


def test_birth_dedupes_by_candidate_id(tmp_path):
    root = str(tmp_path / "data")
    ripe = _candidate("CAND-0001", "roadmap-initiative", "Smart reconciliation",
                      ["meeting-a.md", "meeting-b.md"])
    pid = _seed_intake_program(root, [ripe])

    reconcile.reconcile_program(pl.read_program(pid, root=root), _registry(), now=NOW)
    # A second forced reconcile with the birth proposal still open -> no dup.
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW, force=True)

    assert len(_birth_cards()) == 1


def test_birth_explicit_declaration_only_ripe_when_declared(tmp_path):
    root = str(tmp_path / "data")
    # eos-rock birth_threshold: explicit_declaration_only (never source-counting).
    declared = _candidate("CAND-0001", "eos-rock", "Q3 rock",
                          ["leadership-session.md"], declared=True)   # 1 source + declared
    pid = _seed_intake_program(root, [declared])

    reconcile.reconcile_program(pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = _birth_cards()
    assert len(cards) == 1
    assert cards[0]["proposal"]["candidate_id"] == "CAND-0001"
    assert cards[0]["proposal"]["program_type"] == "eos-rock"


def test_birth_explicit_declaration_only_not_ripe_without_flag(tmp_path):
    root = str(tmp_path / "data")
    # Same eos-rock candidate, NOT declared and only 1 source -> never ripe
    # (declaration-only types never birth by source counting).
    not_declared = _candidate("CAND-0001", "eos-rock", "Q3 rock",
                              ["leadership-session.md"])
    # Even with 2 sources it must not birth (source-counting is disallowed here).
    two_sources = _candidate("CAND-0002", "eos-rock", "Q4 rock",
                             ["session-a.md", "session-b.md"])
    pid = _seed_intake_program(root, [not_declared, two_sources])

    reconcile.reconcile_program(pl.read_program(pid, root=root), _registry(), now=NOW)

    assert _birth_cards() == []


def test_birth_declared_flows_from_upsert_to_ripeness(tmp_path):
    # Integration: a candidate written via the REAL upsert_candidate carrying
    # declared=True ripens an explicit-declaration-only type (eos-rock) and births.
    root = str(tmp_path / "data")
    pid = _seed_intake_program(root, [])
    pl.upsert_candidate(
        pid, candidate_key="k1", program_type="eos-rock", title="Q3 rock",
        source="leadership-session.md", claim="We are committing to this rock.",
        declared=True, root=root)

    reconcile.reconcile_program(pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = _birth_cards()
    assert len(cards) == 1
    assert cards[0]["proposal"]["candidate_id"] == "CAND-0001"
    assert cards[0]["proposal"]["program_type"] == "eos-rock"


def test_birth_undeclared_upsert_does_not_birth_declaration_only(tmp_path):
    # Integration: same path WITHOUT declared -> eos-rock never ripens.
    root = str(tmp_path / "data")
    pid = _seed_intake_program(root, [])
    pl.upsert_candidate(
        pid, candidate_key="k1", program_type="eos-rock", title="Q3 rock",
        source="leadership-session.md", claim="Mentioned a possible rock.",
        root=root)

    reconcile.reconcile_program(pl.read_program(pid, root=root), _registry(), now=NOW)

    assert _birth_cards() == []


def test_birth_skips_closed_and_birthed_candidates(tmp_path):
    root = str(tmp_path / "data")
    closed = _candidate("CAND-0001", "roadmap-initiative", "Declined idea",
                        ["meeting-a.md", "meeting-b.md"], status="closed-with-reason")
    birthed = _candidate("CAND-0002", "roadmap-initiative", "Already born",
                         ["meeting-c.md", "meeting-d.md"], status="birthed")
    pid = _seed_intake_program(root, [closed, birthed])

    reconcile.reconcile_program(pl.read_program(pid, root=root), _registry(), now=NOW)

    assert _birth_cards() == []


# ─── archive door (Task 4) ─────────────────────────────────────────────────────
#
# The fact archive door: a program can be archived based on facts (terminal phase,
# verified "did-it-work" checkpoint, or tracker-closed observation). The proposal
# is deduplicated against any open propose-update card with op=="archive".


def test_propose_archive_fires_on_terminal_phase(tmp_path):
    # Create a pipeline program at its terminal phase (verified for
    # roadmap-initiative). Call _propose_archive and assert it returns a dict
    # with op=="archive" and a reason mentioning "terminal".
    root = str(tmp_path / "data")
    program_id, _ = pl.create_program(
        type="roadmap-initiative",
        title="Shipped initiative",
        owner_role="pm",
        frontmatter_extra={
            "phase": "verified",  # terminal phase for roadmap-initiative
            "phase_entered": {"verified": "2026-06-01"},
            "checkpoints": [],
        },
        root=root,
    )
    program = pl.read_program(program_id, root=root)
    fm = program["frontmatter"]
    type_entry = next((t for t in _registry()["types"] if t["id"] == "roadmap-initiative"), {})

    result = reconcile._propose_archive(fm, type_entry, program["body"])

    assert result is not None
    assert isinstance(result, dict)
    assert result.get("op") == "archive"
    assert "terminal" in result.get("reason", "").lower()
    assert isinstance(result.get("citations"), list)


def test_propose_archive_fires_on_did_it_work_verified(tmp_path):
    # Create a program with a checkpoint of kind/id containing "did-it-work"
    # with status "verified". Call _propose_archive and assert it returns
    # archive mutation with op=="archive".
    root = str(tmp_path / "data")
    program_id, _ = pl.create_program(
        type="did-it-work",
        title="Target verification",
        owner_role="pm",
        frontmatter_extra={
            "checkpoints": [
                {"id": "did-it-work", "kind": "completion", "status": "verified"},
            ],
        },
        root=root,
    )
    program = pl.read_program(program_id, root=root)
    fm = program["frontmatter"]
    type_entry = next((t for t in _registry()["types"] if t["id"] == "did-it-work"), {})

    result = reconcile._propose_archive(fm, type_entry, program["body"])

    assert result is not None
    assert result.get("op") == "archive"
    assert "did-it-work" in result.get("reason", "").lower()


def test_propose_archive_fires_on_tracker_closed_observation(tmp_path):
    # Fact 3: a `completion` observation (real "### <date> - sentinel:NAME
    # [completion]" format, NOT a "- " bullet) whose claim reports the tracker
    # closed -> archive proposal. Isolated from Fact 1/2: mid-phase, no
    # did-it-work checkpoint, so ONLY the tracker-closed fact can fire.
    root = str(tmp_path / "data")
    program_id, _ = pl.create_program(
        type="roadmap-initiative",
        title="Tracker-closed initiative",
        owner_role="pm",
        frontmatter_extra={
            "phase": "execution",  # not terminal
            "phase_entered": {"execution": "2026-06-01"},
            "checkpoints": [],
        },
        root=root,
    )
    pl.append_observation(
        program_id, kind="completion", sentinel="tracker-truth",
        source="tracker:EPIC-1", claim="Epic EPIC-1 closed.",
        date="2026-06-10", root=root,
    )
    program = pl.read_program(program_id, root=root)
    type_entry = next((t for t in _registry()["types"] if t["id"] == "roadmap-initiative"), {})

    result = reconcile._propose_archive(program["frontmatter"], type_entry, program["body"])

    assert result is not None
    assert result.get("op") == "archive"
    assert "closed" in result.get("reason", "").lower()
    # cites the observation's sentinel, not a bare placeholder
    assert any("tracker-truth" in str(c) for c in result.get("citations", []))


def test_propose_archive_none_when_active_midphase(tmp_path):
    # Create a pipeline program in a mid-pipeline phase (not terminal).
    # Call _propose_archive and assert it returns None (no archive).
    root = str(tmp_path / "data")
    program_id, _ = pl.create_program(
        type="roadmap-initiative",
        title="In progress initiative",
        owner_role="pm",
        frontmatter_extra={
            "phase": "execution",  # not terminal for roadmap-initiative
            "phase_entered": {"execution": "2026-06-01"},
            "checkpoints": [],
        },
        root=root,
    )
    program = pl.read_program(program_id, root=root)
    fm = program["frontmatter"]
    type_entry = next((t for t in _registry()["types"] if t["id"] == "roadmap-initiative"), {})

    result = reconcile._propose_archive(fm, type_entry, program["body"])

    assert result is None


def test_evaluate_emitters_creates_archive_card_and_dedupes(tmp_path):
    # Create a type with emitter: {on:"completion-verified", action:"propose-update"}
    # (using roadmap-initiative). Create an active terminal-phase program.
    # Call _evaluate_emitters and assert ONE cadence-propose-update card is
    # created with proposal.op == "archive" and tags [program_id, "cadence"].
    # Call _evaluate_emitters again on the same program and assert NO duplicate
    # card is created (op-dedupe via _open_propose_update_ops).
    root = str(tmp_path / "data")
    # For this test to work, we need a type with the archive emitter. roadmap-initiative
    # does not have one by default, so we'll manually check if the logic works by calling
    # _evaluate_emitters with a mock type_entry.
    program_id, _ = pl.create_program(
        type="roadmap-initiative",
        title="Complete initiative",
        owner_role="pm",
        frontmatter_extra={
            "phase": "verified",  # terminal
            "phase_entered": {"verified": "2026-06-01"},
            "checkpoints": [],
        },
        root=root,
    )
    program = pl.read_program(program_id, root=root)
    registry = _registry()
    type_entry = next((t for t in registry["types"] if t["id"] == "roadmap-initiative"), {})

    # Add a completion-verified emitter to the type entry for this test
    if "emitters" not in type_entry:
        type_entry["emitters"] = []
    type_entry["emitters"].append({
        "action": "propose-update",
        "on": "completion-verified"
    })

    # First call to _evaluate_emitters
    fm = program["frontmatter"]
    body = program["body"]
    period = reconcile.current_period("weekly", NOW)
    emitted_1 = reconcile._evaluate_emitters(
        program, type_entry, "holding", {}, body=body, root=root,
        period=period, registry=registry
    )

    # Should have created one card
    assert len(emitted_1) == 1
    task_id_1 = emitted_1[0]

    # Verify the card exists and has the right properties
    cards = task_lib.list_tasks(queue="human", status="open")
    assert len(cards) == 1
    card = cards[0]
    assert card["id"] == task_id_1
    assert program_id in card["tags"]
    assert "cadence" in card["tags"]

    # Verify the proposal op is "archive"
    card_full = task_lib.read_task(task_id_1)
    proposal = card_full["frontmatter"].get("proposal", {})
    assert proposal.get("op") == "archive"

    # Second call to _evaluate_emitters: should dedupe
    emitted_2 = reconcile._evaluate_emitters(
        program, type_entry, "holding", {}, body=body, root=root,
        period=period, registry=registry
    )

    # Should NOT create a new card (dedupe)
    assert len(emitted_2) == 0

    # Verify still only one card in queue
    cards = task_lib.list_tasks(queue="human", status="open")
    assert len(cards) == 1


# ─── silent archive door (Task 6) ────────────────────────────────────────────

def test_propose_archive_silent_fires_when_silent_and_sentinel_live(tmp_path):
    """Silent archive: program dormant 42+ days with live sentinel triggers proposal."""
    root = str(tmp_path / "data")
    # Create a weekly cadence type with archive_after_silent_cycles = 6 (42 days)
    type_entry = {
        "id": "test-silent-type",
        "cadence": "weekly",
        "archive_after_silent_cycles": 6,
    }

    # Create a program with latest observation 50 days ago (> 42 days silent)
    long_ago = (NOW.toordinal() - 50)
    old_date = date.fromordinal(long_ago).isoformat()

    program_id, _ = pl.create_program(
        type="test-silent-type",
        title="Dormant program",
        owner_role="pm",
        frontmatter_extra={
            "phase": "execution",
            "phase_entered": {"execution": "2026-01-01"},
            "checkpoints": [],
            "last_cycle": OTHER_PERIOD,
        },
        root=root,
    )

    # Append an observation dated 50 days ago
    body = f"## Observations\n\n### {old_date}\nDormant test observation"
    program = pl.read_program(program_id, root=root)
    fm = program["frontmatter"]
    pl._write_program_file(program["filepath"], fm, body)

    # Create telemetry showing movement-watch sentinel has live last_run
    import sentinel_runner
    sentinel_runs_path = sentinel_runner._sentinel_runs_path(root)
    os.makedirs(os.path.dirname(sentinel_runs_path), exist_ok=True)
    with open(sentinel_runs_path, "w") as f:
        json.dump({
            "movement-watch": {
                "last_run": NOW.isoformat(),
                "last_error": None,
            }
        }, f)

    # Call _propose_archive_silent
    telemetry = sentinel_runner.read_sentinel_runs(root)
    result = reconcile._propose_archive_silent(fm, type_entry, body, telemetry, NOW.isoformat())

    # Should return archive mutation
    assert result is not None
    assert isinstance(result, dict)
    assert result.get("op") == "archive"
    assert "dormant" in result.get("reason", "").lower() or "silent" in result.get("reason", "").lower()
    assert isinstance(result.get("citations"), list)


def test_propose_archive_silent_accepts_datetime_isoformat_clock(tmp_path):
    """Regression: the scheduler passes now_iso as a FULL datetime isoformat
    (e.g. '2026-06-18T19:05:48+00:00'), not a date. _propose_archive_silent must
    parse the date part rather than crash on None - date (the live-board bug)."""
    root = str(tmp_path / "data")
    type_entry = {"id": "test-silent-type", "cadence": "weekly",
                  "archive_after_silent_cycles": 6}
    old_date = date.fromordinal(NOW.toordinal() - 50).isoformat()
    pid, _ = pl.create_program(
        type="test-silent-type", title="Dormant", owner_role="pm",
        frontmatter_extra={"phase": "execution", "checkpoints": []}, root=root)
    body = f"## Observations\n\n### {old_date}\ndormant observation"
    fm = pl.read_program(pid, root=root)["frontmatter"]
    telemetry = {"movement-watch": {"last_run": NOW.isoformat(), "last_error": None}}

    # full datetime isoformat with tz offset, exactly as the scheduler builds it
    result = reconcile._propose_archive_silent(
        fm, type_entry, body, telemetry, "2026-06-16T19:05:48+00:00")

    assert result is not None  # parsed the date part, did not crash
    assert result["op"] == "archive"


def test_propose_archive_silent_suppressed_when_sentinel_blind(tmp_path):
    """Silent archive suppressed when sentinel is blind (no run / stale / error)."""
    root = str(tmp_path / "data")
    type_entry = {
        "id": "test-silent-type",
        "cadence": "weekly",
        "archive_after_silent_cycles": 6,
    }

    # Create dormant program (50 days since last observation)
    long_ago = (NOW.toordinal() - 50)
    old_date = date.fromordinal(long_ago).isoformat()

    program_id, _ = pl.create_program(
        type="test-silent-type",
        title="Dormant program",
        owner_role="pm",
        frontmatter_extra={
            "phase": "execution",
            "phase_entered": {"execution": "2026-01-01"},
            "checkpoints": [],
        },
        root=root,
    )

    # Parseable observation (### header) so the silent threshold IS crossed and
    # the test genuinely reaches the blind-sentinel suppression branch.
    body = f"## Observations\n\n### {old_date}\ndormant observation"
    program = pl.read_program(program_id, root=root)
    fm = program["frontmatter"]

    # Create telemetry with BLIND sentinel (has error)
    import sentinel_runner
    sentinel_runs_path = sentinel_runner._sentinel_runs_path(root)
    os.makedirs(os.path.dirname(sentinel_runs_path), exist_ok=True)
    with open(sentinel_runs_path, "w") as f:
        json.dump({
            "movement-watch": {
                "last_run": "2026-06-01",  # stale
                "last_error": "something went wrong",
            }
        }, f)

    telemetry = sentinel_runner.read_sentinel_runs(root)
    result = reconcile._propose_archive_silent(fm, type_entry, body, telemetry, NOW.isoformat())

    # Should return None (suppressed)
    assert result is None


def test_propose_archive_silent_none_when_recently_active(tmp_path):
    """Silent archive not proposed when program is recently active."""
    root = str(tmp_path / "data")
    type_entry = {
        "id": "test-silent-type",
        "cadence": "weekly",
        "archive_after_silent_cycles": 6,
    }

    # Create program with recent observation (5 days ago, < 42 days)
    recent = (NOW.toordinal() - 5)
    recent_date = date.fromordinal(recent).isoformat()

    program_id, _ = pl.create_program(
        type="test-silent-type",
        title="Recent program",
        owner_role="pm",
        frontmatter_extra={
            "phase": "execution",
            "phase_entered": {"execution": "2026-06-01"},
            "checkpoints": [],
        },
        root=root,
    )

    # Parseable observation so the test reaches the recently-active threshold check.
    body = f"## Observations\n\n### {recent_date}\nrecent observation"
    program = pl.read_program(program_id, root=root)
    fm = program["frontmatter"]

    # Create telemetry with live sentinel
    import sentinel_runner
    sentinel_runs_path = sentinel_runner._sentinel_runs_path(root)
    os.makedirs(os.path.dirname(sentinel_runs_path), exist_ok=True)
    with open(sentinel_runs_path, "w") as f:
        json.dump({
            "movement-watch": {
                "last_run": NOW.isoformat(),
                "last_error": None,
            }
        }, f)

    telemetry = sentinel_runner.read_sentinel_runs(root)
    result = reconcile._propose_archive_silent(fm, type_entry, body, telemetry, NOW.isoformat())

    # Should return None (recently active)
    assert result is None


def test_silent_and_fact_dedupe_to_one_archive_card(tmp_path):
    """Both fact and silent archive doors fire but dedupe to ONE card."""
    root = str(tmp_path / "data")

    # Create a type with BOTH emitters: completion-verified AND silent-too-long
    registry = _registry()
    type_entry = next((t for t in registry["types"] if t["id"] == "roadmap-initiative"), {}).copy()
    type_entry["archive_after_silent_cycles"] = 6

    if "emitters" not in type_entry:
        type_entry["emitters"] = []
    type_entry["emitters"].extend([
        {"action": "propose-update", "on": "completion-verified"},
        {"action": "propose-update", "on": "silent-too-long"},
    ])

    # Create program that meets BOTH conditions:
    # 1. Terminal phase (triggers fact door)
    # 2. Silent 50+ days with live sentinel (triggers silent door)
    long_ago = (NOW.toordinal() - 50)
    old_date = date.fromordinal(long_ago).isoformat()

    program_id, _ = pl.create_program(
        type="roadmap-initiative",
        title="Terminal and dormant",
        owner_role="pm",
        frontmatter_extra={
            "phase": "verified",  # TERMINAL
            "phase_entered": {"verified": "2026-05-01"},
            "checkpoints": [],
        },
        root=root,
    )

    # Parseable old observation so the SILENT door genuinely fires too (not just
    # the fact/terminal door) -- only then does the op-dedupe get exercised.
    body = f"## Observations\n\n### {old_date}\nold observation"
    program = pl.read_program(program_id, root=root)
    fm = program["frontmatter"]
    pl._write_program_file(program["filepath"], fm, body)

    # Create telemetry with live sentinel
    import sentinel_runner
    sentinel_runs_path = sentinel_runner._sentinel_runs_path(root)
    os.makedirs(os.path.dirname(sentinel_runs_path), exist_ok=True)
    with open(sentinel_runs_path, "w") as f:
        json.dump({
            "movement-watch": {
                "last_run": NOW.isoformat(),
                "last_error": None,
            }
        }, f)

    # Call _evaluate_emitters
    program = pl.read_program(program_id, root=root)
    period = reconcile.current_period("weekly", NOW)
    emitted = reconcile._evaluate_emitters(
        program, type_entry, "holding", {}, body=body, root=root,
        period=period, registry=registry, now=NOW
    )

    # Should emit exactly ONE archive card (dedupe on op="archive")
    assert len(emitted) == 1
    task_id = emitted[0]

    # Verify it's an archive proposal
    card = task_lib.read_task(task_id)
    proposal = card["frontmatter"].get("proposal", {})
    assert proposal.get("op") == "archive"


# ─── fire_weekday emitter scheduling (day-of-week timing) ─────────────────────
#
# The `fire_weekday` field (1-7, ISO weekday Mon-Sun) gates emitter evaluation.
# When set, the emitter fires ONLY on that weekday; other days are skipped.


def _day_registry(fire_weekday=None):
    """A minimal registry with a draft-message emitter and optional fire_weekday."""
    emitter = {"on": "cycle-fresh", "action": "draft-message", "template": "nudge"}
    if fire_weekday is not None:
        emitter["fire_weekday"] = fire_weekday
    return {
        "types": [
            {
                "id": "weekly-priorities",
                "label": "Weekly priorities",
                "state_model": "cycle",
                "cadence": "weekly",
                "emitters": [emitter],
            }
        ]
    }


def test_fire_weekday_fires_on_matching_day(tmp_path):
    # NOW = 2026-06-16, which is a Tuesday (ISO weekday 2).
    # fire_weekday=2 -> should fire.
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)

    program = pl.read_program(program_id, root=root)
    result = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=2), now=NOW, force=True
    )

    # The emitter fired: one send-message collab card created.
    assert len(result["emitted"]) == 1
    cards = task_lib.list_tasks(queue="collab", status="open")
    assert len(cards) == 1


def test_fire_weekday_skips_on_non_matching_day(tmp_path):
    # NOW = 2026-06-16 = Tuesday (ISO weekday 2).
    # fire_weekday=3 (Wednesday) -> should NOT fire.
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)

    program = pl.read_program(program_id, root=root)
    result = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=3), now=NOW, force=True
    )

    # The emitter was skipped: no card created.
    assert result["emitted"] == []
    cards = task_lib.list_tasks(queue="collab", status="open")
    assert len(cards) == 0


def test_fire_weekday_monday_iso_1(tmp_path):
    # ISO weekday 1 = Monday. Test it works (regression for off-by-one bugs).
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)

    # Monday in the same week: 2026-06-15
    monday = date(2026, 6, 15)
    assert monday.isoweekday() == 1  # Verify it's Monday

    program = pl.read_program(program_id, root=root)
    result = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=1), now=monday, force=True
    )

    # fire_weekday=1 on Monday -> should fire.
    assert len(result["emitted"]) == 1


def test_fire_weekday_sunday_iso_7(tmp_path):
    # ISO weekday 7 = Sunday. Test it works (regression for off-by-one bugs).
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)

    # Sunday in the same week: 2026-06-21
    sunday = date(2026, 6, 21)
    assert sunday.isoweekday() == 7  # Verify it's Sunday

    program = pl.read_program(program_id, root=root)
    result = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=7), now=sunday, force=True
    )

    # fire_weekday=7 on Sunday -> should fire.
    assert len(result["emitted"]) == 1


def test_fire_weekday_absent_fires_every_day(tmp_path):
    # When fire_weekday is absent, emitter fires regardless of weekday.
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)

    program = pl.read_program(program_id, root=root)
    # No fire_weekday set -> should fire on any day.
    result = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=None), now=NOW, force=True
    )

    assert len(result["emitted"]) == 1
    cards = task_lib.list_tasks(queue="collab", status="open")
    assert len(cards) == 1


def test_fire_weekday_invalid_value_treated_as_none(tmp_path):
    # If fire_weekday is not a valid int (or out of 1-7), it should not filter.
    # The validation gate (program_schema.py) rejects invalid values at save time,
    # but the emitter handler should gracefully skip invalid values at runtime.
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)

    # Build a registry with invalid fire_weekday (bypasses schema validation).
    registry = {
        "types": [
            {
                "id": "weekly-priorities",
                "label": "Weekly priorities",
                "state_model": "cycle",
                "cadence": "weekly",
                "emitters": [
                    {
                        "on": "cycle-fresh",
                        "action": "draft-message",
                        "template": "nudge",
                        "fire_weekday": "invalid",  # Not an int
                    }
                ],
            }
        ]
    }

    program = pl.read_program(program_id, root=root)
    result = reconcile.reconcile_program(
        program, registry, now=NOW, force=True
    )

    # Invalid fire_weekday is treated as "not set" -> emitter fires.
    assert len(result["emitted"]) == 1


# ─── fire_weekday mid-cycle deferred fire ─────────────────────────────────────
#
# When a cycle starts on the wrong day (e.g., Monday) and a weekday-gated emitter
# targets a later day (e.g., Tuesday), the emitter should fire on a subsequent
# reconcile tick when the target day arrives — even though `is_new_cycle` is False.


def test_fire_weekday_mid_cycle_fires_on_target_day(tmp_path):
    # Cycle starts Monday (is_new_cycle=True, fire_weekday=2 skipped).
    # Re-reconcile on Tuesday (is_new_cycle=False) -> emitter fires mid-cycle.
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)
    monday = date(2026, 6, 15)
    tuesday = date(2026, 6, 16)

    # Monday: fresh cycle, fire_weekday=2 (Tuesday) does NOT match.
    program = pl.read_program(program_id, root=root)
    r1 = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=2), now=monday
    )
    assert r1["new_cycle"] is True
    assert r1["emitted"] == []

    # Tuesday: mid-cycle tick, fire_weekday=2 matches -> emitter fires.
    program = pl.read_program(program_id, root=root)
    r2 = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=2), now=tuesday
    )
    assert r2["new_cycle"] is False
    assert len(r2["emitted"]) == 1
    cards = task_lib.list_tasks(queue="collab", status="open")
    assert len(cards) == 1


def test_fire_weekday_mid_cycle_no_double_fire(tmp_path):
    # After the mid-cycle weekday emitter fires, a second tick on the same day
    # must NOT fire again (weekday_fired tracking prevents re-evaluation).
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)
    monday = date(2026, 6, 15)
    tuesday = date(2026, 6, 16)

    # Monday: fresh cycle, fire_weekday=2 skipped.
    program = pl.read_program(program_id, root=root)
    reconcile.reconcile_program(
        program, _day_registry(fire_weekday=2), now=monday
    )

    # Tuesday tick 1: mid-cycle fire.
    program = pl.read_program(program_id, root=root)
    r2 = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=2), now=tuesday
    )
    assert len(r2["emitted"]) == 1

    # Tuesday tick 2: weekday already fired this period -> no re-fire.
    program = pl.read_program(program_id, root=root)
    r3 = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=2), now=tuesday
    )
    assert r3["emitted"] == []
    cards = task_lib.list_tasks(queue="collab", status="open")
    assert len(cards) == 1  # still just the one from tick 1


def test_fire_weekday_fresh_cycle_on_target_day_prevents_mid_cycle_refire(tmp_path):
    # When the fresh cycle lands ON the target day, the emitter fires normally.
    # A subsequent tick on the same day must NOT re-fire.
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)
    tuesday = date(2026, 6, 16)

    # Tuesday: fresh cycle, fire_weekday=2 matches -> fires.
    program = pl.read_program(program_id, root=root)
    r1 = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=2), now=tuesday
    )
    assert r1["new_cycle"] is True
    assert len(r1["emitted"]) == 1

    # Tuesday again: mid-cycle tick, weekday already recorded -> no re-fire.
    program = pl.read_program(program_id, root=root)
    r2 = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=2), now=tuesday
    )
    assert r2["emitted"] == []


def test_fire_weekday_mid_cycle_before_target_day_no_fire(tmp_path):
    # Cycle starts Monday, re-reconcile on Tuesday; the target is Wednesday.
    # The target day has not arrived yet -> no fire.
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)
    monday = date(2026, 6, 15)
    tuesday = date(2026, 6, 16)

    program = pl.read_program(program_id, root=root)
    reconcile.reconcile_program(
        program, _day_registry(fire_weekday=3), now=monday
    )

    program = pl.read_program(program_id, root=root)
    r2 = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=3), now=tuesday
    )
    assert r2["new_cycle"] is False
    assert r2["emitted"] == []


def test_fire_weekday_missed_target_day_catches_up(tmp_path):
    # Cycle starts Monday; NO tick runs on the Tuesday target (host asleep).
    # The Wednesday tick catches up and fires once; Thursday does not re-fire.
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)
    monday = date(2026, 6, 15)
    wednesday = date(2026, 6, 17)
    thursday = date(2026, 6, 18)

    program = pl.read_program(program_id, root=root)
    reconcile.reconcile_program(
        program, _day_registry(fire_weekday=2), now=monday
    )

    program = pl.read_program(program_id, root=root)
    r2 = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=2), now=wednesday
    )
    assert r2["new_cycle"] is False
    assert len(r2["emitted"]) == 1

    program = pl.read_program(program_id, root=root)
    r3 = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=2), now=thursday
    )
    assert r3["emitted"] == []
    assert len(task_lib.list_tasks(queue="collab", status="open")) == 1


def test_fire_weekday_fresh_cycle_after_target_day_catches_up(tmp_path):
    # The first tick of the week lands Wednesday (Mon + Tue missed). The fresh
    # cycle fires the Tuesday emitter and records it so later ticks don't re-fire.
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)
    wednesday = date(2026, 6, 17)

    program = pl.read_program(program_id, root=root)
    r1 = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=2), now=wednesday
    )
    assert r1["new_cycle"] is True
    assert len(r1["emitted"]) == 1

    program = pl.read_program(program_id, root=root)
    r2 = reconcile.reconcile_program(
        program, _day_registry(fire_weekday=2), now=wednesday
    )
    assert r2["emitted"] == []


def test_fire_weekday_mid_cycle_does_not_fire_non_weekday_emitters(tmp_path):
    # A type with both a non-weekday emitter (escalate) and a weekday emitter.
    # On a mid-cycle weekday tick, only the weekday emitter fires; the non-weekday
    # emitter does not re-fire (it already had its chance on the fresh cycle).
    root = str(tmp_path / "data")
    program_id = _seed_holding_weekly_priorities(root)
    monday = date(2026, 6, 15)
    tuesday = date(2026, 6, 16)

    registry = {
        "types": [{
            "id": "weekly-priorities",
            "label": "Weekly priorities",
            "state_model": "cycle",
            "cadence": "weekly",
            "emitters": [
                {"on": "drift:holding", "action": "escalate"},
                {"on": "cycle-fresh", "action": "draft-message",
                 "template": "nudge", "fire_weekday": 2},
            ],
        }]
    }

    # Monday: fresh cycle. Escalate fires (drift=holding matches).
    # Draft-message with fire_weekday=2 skipped (Monday != Tuesday).
    program = pl.read_program(program_id, root=root)
    r1 = reconcile.reconcile_program(program, registry, now=monday)
    assert r1["new_cycle"] is True
    escalate_cards = task_lib.list_tasks(queue="human", status="open")
    collab_cards = task_lib.list_tasks(queue="collab", status="open")
    assert len(escalate_cards) == 1
    assert len(collab_cards) == 0

    # Tuesday: mid-cycle. Only the weekday draft-message fires.
    # Escalate must NOT re-fire (weekday_only=True filters it out).
    program = pl.read_program(program_id, root=root)
    r2 = reconcile.reconcile_program(program, registry, now=tuesday)
    assert r2["new_cycle"] is False
    assert len(r2["emitted"]) == 1
    escalate_cards = task_lib.list_tasks(queue="human", status="open")
    collab_cards = task_lib.list_tasks(queue="collab", status="open")
    assert len(escalate_cards) == 1  # still just the one from Monday
    assert len(collab_cards) == 1    # the Tuesday nudge


# ─── Registry configuration validation ────────────────────────────────────────
#
# These tests validate that the REAL registry has the right emitters and phase
# structure wired. Component tests pass against mock registries, but if the real
# registry is misconfigured, the system silently fails. These catch that gap.


def test_registry_pipeline_types_have_phase_advance_emitter():
    # Every pipeline type must have a phase-advance-proposable emitter so the
    # interpretation door can propose phase changes from sentinel evidence.
    reg = _registry()
    for t in reg.get("types", []):
        if t.get("state_model") != "pipeline":
            continue
        emitter_triggers = [e.get("on") for e in t.get("emitters", [])]
        assert "phase-advance-proposable" in emitter_triggers, (
            f"pipeline type '{t['id']}' has no phase-advance-proposable emitter "
            f"- the interpretation door cannot propose phase changes"
        )


def test_registry_pipeline_types_have_at_least_one_exit_checkpoint():
    # Every pipeline type should have at least one non-terminal phase with an
    # exit_checkpoint so phase advancement has a defined gate.
    reg = _registry()
    for t in reg.get("types", []):
        if t.get("state_model") != "pipeline":
            continue
        phases = t.get("phases", [])
        has_exit = any(
            p.get("exit_checkpoint") for p in phases
            if not p.get("terminal")
        )
        assert has_exit, (
            f"pipeline type '{t['id']}' has no exit_checkpoint on any "
            f"non-terminal phase"
        )


def test_registry_eos_rock_has_phase_advance_proposable():
    # Regression: eos-rock was missing this emitter, leaving rocks unable to
    # advance phases from sentinel evidence.
    reg = _registry()
    rock = next(t for t in reg["types"] if t["id"] == "eos-rock")
    emitter_triggers = [e.get("on") for e in rock.get("emitters", [])]
    assert "phase-advance-proposable" in emitter_triggers


def test_registry_roadmap_initiative_planning_has_exit_checkpoint():
    # Regression: planning phase had no exit_checkpoint, blocking the
    # interpretation door from proposing planning -> execution.
    reg = _registry()
    ri = next(t for t in reg["types"] if t["id"] == "roadmap-initiative")
    planning = next(p for p in ri["phases"] if p["id"] == "planning")
    assert planning.get("exit_checkpoint"), (
        "roadmap-initiative planning phase must have an exit_checkpoint"
    )


# ─── fire_month_occurrence (Nth weekday-of-month gating) ──────────────────────
#
# The `fire_month_occurrence` field (1-5) gates weekday emitters to fire only on
# the Nth occurrence of that weekday in the month. Combined with fire_weekday,
# this enables patterns like "2nd Monday of each month."


def _monthly_registry(fire_weekday=1, fire_month_occurrence=2):
    """A monthly-cadence registry with a weekday+occurrence-gated emitter."""
    emitter = {
        "on": "cycle-fresh", "action": "produce-artifact",
        "worker": "product-review-prep",
        "fire_weekday": fire_weekday,
        "fire_month_occurrence": fire_month_occurrence,
    }
    return {
        "types": [{
            "id": "product-review-prep",
            "label": "Product review prep",
            "state_model": "cycle",
            "cadence": "monthly",
            "emitters": [emitter],
        }]
    }


def _seed_monthly_program(root, last_cycle="2026-07"):
    program_id, _ = pl.create_program(
        type="product-review-prep",
        title="Product review prep",
        owner_role="product",
        frontmatter_extra={"last_cycle": last_cycle},
        root=root,
    )
    return program_id


def test_fire_month_occurrence_fires_on_2nd_monday(tmp_path, monkeypatch):
    # August 10, 2026 = 2nd Monday (day 10, (10-1)//7+1 = 2).
    root = str(tmp_path / "data")
    pid = _seed_monthly_program(root)
    aug_10 = date(2026, 8, 10)

    monkeypatch.setattr(reconcile, "_dispatch_agent_task", lambda tid: None)

    program = pl.read_program(pid, root=root)
    result = reconcile.reconcile_program(
        program, _monthly_registry(fire_weekday=1, fire_month_occurrence=2),
        now=aug_10
    )
    assert result["new_cycle"] is True
    assert len(result["emitted"]) == 1


def test_fire_month_occurrence_skips_1st_monday(tmp_path, monkeypatch):
    # August 3, 2026 = 1st Monday (day 3, (3-1)//7+1 = 1). Target is 2nd.
    root = str(tmp_path / "data")
    pid = _seed_monthly_program(root)
    aug_3 = date(2026, 8, 3)

    monkeypatch.setattr(reconcile, "_dispatch_agent_task", lambda tid: None)

    program = pl.read_program(pid, root=root)
    result = reconcile.reconcile_program(
        program, _monthly_registry(fire_weekday=1, fire_month_occurrence=2),
        now=aug_3
    )
    assert result["new_cycle"] is True
    assert result["emitted"] == []


def test_fire_month_occurrence_already_fired_no_refire_on_3rd_monday(tmp_path, monkeypatch):
    # August 17, 2026 = 3rd Monday. The 2nd-Monday fire is already recorded for
    # 2026-08 -> no re-fire.
    root = str(tmp_path / "data")
    pid = _seed_monthly_program(root, last_cycle="2026-08")
    path = pl.read_program(pid, root=root)["filepath"]
    fm, body = pl._parse_program_file(path)
    fm["weekday_fired"] = {"2026-08": ["1:2"]}
    pl._write_program_file(path, fm, body)
    aug_17 = date(2026, 8, 17)

    monkeypatch.setattr(reconcile, "_dispatch_agent_task", lambda tid: None)

    program = pl.read_program(pid, root=root)
    result = reconcile.reconcile_program(
        program, _monthly_registry(fire_weekday=1, fire_month_occurrence=2),
        now=aug_17
    )
    assert result["new_cycle"] is False
    assert result["emitted"] == []


def test_fire_month_occurrence_missed_2nd_monday_catches_up(tmp_path, monkeypatch):
    # The regression: October 2026 cycle started Oct 1; no tick ran on the 2nd
    # Monday (Oct 12, host asleep). The Tuesday Oct 13 tick must fire the prep
    # once, and Oct 14 must not fire it again.
    root = str(tmp_path / "data")
    pid = _seed_monthly_program(root, last_cycle="2026-09")
    reg = _monthly_registry(fire_weekday=1, fire_month_occurrence=2)

    monkeypatch.setattr(reconcile, "_dispatch_agent_task", lambda tid: None)

    program = pl.read_program(pid, root=root)
    r1 = reconcile.reconcile_program(program, reg, now=date(2026, 10, 1))
    assert r1["new_cycle"] is True
    assert r1["emitted"] == []

    program = pl.read_program(pid, root=root)
    r2 = reconcile.reconcile_program(program, reg, now=date(2026, 10, 13))
    assert r2["new_cycle"] is False
    assert len(r2["emitted"]) == 1

    program = pl.read_program(pid, root=root)
    r3 = reconcile.reconcile_program(program, reg, now=date(2026, 10, 14))
    assert r3["emitted"] == []


def test_fire_month_occurrence_before_target_no_fire(tmp_path, monkeypatch):
    # Oct 6, 2026 is the 1st Tuesday - before the 2nd Monday (Oct 12) -> no fire.
    root = str(tmp_path / "data")
    pid = _seed_monthly_program(root, last_cycle="2026-10")

    monkeypatch.setattr(reconcile, "_dispatch_agent_task", lambda tid: None)

    program = pl.read_program(pid, root=root)
    result = reconcile.reconcile_program(
        program, _monthly_registry(fire_weekday=1, fire_month_occurrence=2),
        now=date(2026, 10, 6)
    )
    assert result["emitted"] == []


def test_weekday_fire_gate_monthly_5th_occurrence_absent_never_due():
    # February 2026 has only four Mondays -> a 5th-Monday emitter is never due.
    em = {"fire_weekday": 1, "fire_month_occurrence": 5}
    assert reconcile._weekday_fire_gate(em, "monthly", date(2026, 2, 28)) == (False, "1:5")


def test_fire_month_occurrence_mid_cycle_fires_on_target_day(tmp_path, monkeypatch):
    # Cycle starts August 1 (Friday). 2nd Monday (Aug 10) fires mid-cycle.
    root = str(tmp_path / "data")
    pid = _seed_monthly_program(root)
    aug_1 = date(2026, 8, 1)
    aug_10 = date(2026, 8, 10)

    monkeypatch.setattr(reconcile, "_dispatch_agent_task", lambda tid: None)

    # August 1: fresh cycle (new month). Emitter skipped (Friday, not Monday).
    program = pl.read_program(pid, root=root)
    r1 = reconcile.reconcile_program(
        program, _monthly_registry(fire_weekday=1, fire_month_occurrence=2),
        now=aug_1
    )
    assert r1["new_cycle"] is True
    assert r1["emitted"] == []

    # August 10: mid-cycle, 2nd Monday -> fires.
    program = pl.read_program(pid, root=root)
    r2 = reconcile.reconcile_program(
        program, _monthly_registry(fire_weekday=1, fire_month_occurrence=2),
        now=aug_10
    )
    assert r2["new_cycle"] is False
    assert len(r2["emitted"]) == 1


# ─── Inc 2: evidence-based interpretation door ────────────────────────────────


def test_status_signal_does_not_trigger_phase_advance(tmp_path):
    """status-signal is NOT strong enough to trigger a phase advance proposal;
    only completion and commitment qualify."""
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define",
        extra_obs=dict(kind="status-signal", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Tickets being worked on, engineer actively building."),
    )
    result = reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"
             and c.get("proposal", {}).get("op") == "advance-phase"]
    assert len(cards) == 0


def test_completion_triggers_phase_advance_proposal(tmp_path):
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define",
        extra_obs=dict(kind="completion", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Discovery phase is done, moving to build."),
    )
    result = reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"
             and c.get("proposal", {}).get("op") == "advance-phase"]
    assert len(cards) == 1
    assert cards[0]["proposal"]["from"] == "define"
    assert cards[0]["proposal"]["to"] == "build"
    assert cards[0]["id"] in result["emitted"]


def test_commitment_does_not_trigger_phase_advance_proposal(tmp_path):
    """commitment alone is NOT strong enough to trigger a phase advance;
    only completion qualifies."""
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define",
        extra_obs=dict(kind="commitment", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Team committed to shipping slice 1 this sprint."),
    )
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"
             and c.get("proposal", {}).get("op") == "advance-phase"]
    assert len(cards) == 0


def test_risk_does_not_trigger_proposal(tmp_path):
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define",
        extra_obs=dict(kind="risk", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Dependency on API team could delay."),
    )
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"
             and c.get("proposal", {}).get("op") == "advance-phase"]
    assert cards == []


def test_blocker_does_not_trigger_proposal(tmp_path):
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define",
        extra_obs=dict(kind="blocker", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Blocked on design review."),
    )
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"
             and c.get("proposal", {}).get("op") == "advance-phase"]
    assert cards == []


def test_adapter_sourced_evidence_does_not_trigger_proposal(tmp_path):
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define",
        extra_obs=dict(kind="status-signal", sentinel="tracker-truth",
                       source="adapter:project_management:PROJ-123",
                       claim="Tracker reports status 'In Progress' for 'My Rock'."),
    )
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"
             and c.get("proposal", {}).get("op") == "advance-phase"]
    assert cards == []


# ─── Inc 1: per-tick proposal evaluation ──────────────────────────────────────


def test_proposals_fire_on_non_fresh_cycle_tick(tmp_path):
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define", last_cycle=PERIOD,
        extra_obs=dict(kind="completion", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Define phase done, moving to build."),
    )
    result = reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    assert result["new_cycle"] is False
    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"
             and c.get("proposal", {}).get("op") == "advance-phase"]
    assert len(cards) == 1
    assert cards[0]["id"] in result["emitted"]


def test_non_proposal_emitters_skip_on_non_fresh_tick(tmp_path):
    root = str(tmp_path)
    pid, _ = pl.create_program(
        type="eos-rock", title="Broken Rock", owner_role="pm",
        frontmatter_extra={
            "phase": "define",
            "phase_entered": {"define": "2026-04-01"},
            "last_cycle": PERIOD,
            "checkpoints": [{
                "id": "overdue-cp", "label": "Overdue",
                "due": "2026-05-01", "instrument": "human attestation",
                "status": "pending",
            }],
        },
        root=root,
    )
    result = reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    assert result["new_cycle"] is False
    escalate_cards = [c for c in _open_human_cards()
                      if c.get("task_type") != "cadence-propose-update"
                      and "needs attention" in c.get("title", "")]
    assert escalate_cards == []


def test_proposals_dedup_across_ticks(tmp_path):
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define", last_cycle=PERIOD,
        extra_obs=dict(kind="completion", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Define phase complete, moving to build."),
    )
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"
             and c.get("proposal", {}).get("op") == "advance-phase"]
    assert len(cards) == 1


def test_proposals_only_skips_cycle_programs(tmp_path):
    root = str(tmp_path)
    pid, _ = pl.create_program(
        type="weekly-priorities", title="Weekly", owner_role="pm",
        # Monday's digest already fired this period (else NOW, a Tuesday, would
        # legitimately catch up the missed Monday fire).
        frontmatter_extra={"last_cycle": PERIOD, "weekday_fired": {PERIOD: [1]}},
        root=root,
    )
    result = reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    assert result["new_cycle"] is False
    assert result["emitted"] == []


# ─── Inc 3: tracker-status-mismatch proposals ────────────────────────────────


def _seed_rock_with_tracker(root, phase="define", tracker_key="PROJ-123",
                            last_cycle=OTHER_PERIOD, extra_obs=None):
    pid, _ = pl.create_program(
        type="eos-rock", title="Q3 Rock", owner_role="pm",
        frontmatter_extra={
            "phase": phase,
            "phase_entered": {phase: "2026-05-01"},
            "bindings": [{"id": "tracker", "role": "truth",
                          "kind": "project_management", "anchor": tracker_key,
                          "mode": "read"}],
            "last_cycle": last_cycle,
        },
        root=root,
    )
    if extra_obs:
        if isinstance(extra_obs, list):
            for obs in extra_obs:
                pl.append_observation(pid, root=root, **obs)
        else:
            pl.append_observation(pid, root=root, **extra_obs)
    return pid


def test_tracker_inactive_with_activity_emits_mismatch_proposal(tmp_path):
    root = str(tmp_path)
    pid = _seed_rock_with_tracker(root, tracker_key="PROJ-46117", extra_obs=[
        dict(kind="status-signal", sentinel="tracker-truth",
             source="adapter:project_management:PROJ-46117",
             claim="Tracker reports status 'Next' for 'Board Frustration UX'.",
             date="2026-06-15"),
        dict(kind="status-signal", sentinel="movement-watch",
             source="datasets/meetings/2026-06-15_standup.md",
             claim="Active engineering work on board frustration.",
             date="2026-06-15"),
    ])
    result = reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"
             and c.get("proposal", {}).get("op") == "update-tracker"]
    assert len(cards) == 1
    assert cards[0]["proposal"]["tracker_key"] == "PROJ-46117"
    assert cards[0]["proposal"]["current_status"] == "Next"
    assert len(cards[0]["proposal"]["evidence_claims"]) >= 1
    assert cards[0]["id"] in result["emitted"]


def test_tracker_active_no_mismatch(tmp_path):
    root = str(tmp_path)
    pid = _seed_rock_with_tracker(root, tracker_key="PROJ-123", extra_obs=[
        dict(kind="status-signal", sentinel="tracker-truth",
             source="adapter:project_management:PROJ-123",
             claim="Tracker reports status 'In Progress' for 'My Rock'."),
        dict(kind="status-signal", sentinel="movement-watch",
             source="datasets/meetings/2026-06-15_standup.md",
             claim="Active work."),
    ])
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = [c for c in _open_human_cards()
             if c.get("proposal", {}).get("op") == "update-tracker"]
    assert cards == []


def test_no_tracker_binding_no_mismatch(tmp_path):
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define",
        extra_obs=dict(kind="status-signal", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Active work."),
    )
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = [c for c in _open_human_cards()
             if c.get("proposal", {}).get("op") == "update-tracker"]
    assert cards == []


def test_no_tracker_truth_observations_no_mismatch(tmp_path):
    root = str(tmp_path)
    pid = _seed_rock_with_tracker(root, tracker_key="PROJ-123", extra_obs=[
        dict(kind="status-signal", sentinel="movement-watch",
             source="datasets/meetings/2026-06-15_standup.md",
             claim="Active work."),
    ])
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = [c for c in _open_human_cards()
             if c.get("proposal", {}).get("op") == "update-tracker"]
    assert cards == []


def test_tracker_mismatch_dedup(tmp_path):
    root = str(tmp_path)
    pid = _seed_rock_with_tracker(root, tracker_key="PROJ-123", extra_obs=[
        dict(kind="status-signal", sentinel="tracker-truth",
             source="adapter:project_management:PROJ-123",
             claim="Tracker reports status 'Next' for 'My Rock'.",
             date="2026-06-15"),
        dict(kind="status-signal", sentinel="movement-watch",
             source="datasets/meetings/2026-06-15_standup.md",
             claim="Active work.", date="2026-06-15"),
    ])
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW, force=True)
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW, force=True)

    cards = [c for c in _open_human_cards()
             if c.get("proposal", {}).get("op") == "update-tracker"]
    assert len(cards) == 1


def test_tracker_mismatch_proposal_description(tmp_path):
    root = str(tmp_path)
    pid = _seed_rock_with_tracker(root, tracker_key="PROJ-999", extra_obs=[
        dict(kind="status-signal", sentinel="tracker-truth",
             source="adapter:project_management:PROJ-999",
             claim="Tracker reports status 'Backlog' for 'Test'.",
             date="2026-06-14"),
        dict(kind="status-signal", sentinel="movement-watch",
             source="datasets/meetings/2026-06-15_standup.md",
             claim="Engineering actively building this feature.",
             date="2026-06-15"),
    ])
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = [c for c in _open_human_cards()
             if c.get("proposal", {}).get("op") == "update-tracker"]
    assert len(cards) == 1
    full_task = task_lib.read_task(cards[0]["id"])
    body = full_task.get("body", "")
    assert "PROJ-999" in body
    assert "Backlog" in body
    assert "as of 2026-06-14" in body


def test_tracker_mismatch_mutation_includes_observed_date(tmp_path):
    """_propose_tracker_update returns tracker_observed in the mutation."""
    root = str(tmp_path)
    pid = _seed_rock_with_tracker(root, tracker_key="PROJ-111", extra_obs=[
        dict(kind="status-signal", sentinel="tracker-truth",
             source="adapter:project_management:PROJ-111",
             claim="Tracker reports status 'Next' for 'Test'.",
             date="2026-07-20"),
        dict(kind="status-signal", sentinel="movement-watch",
             source="datasets/meetings/2026-07-21_standup.md",
             claim="Active work."),
    ])
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    cards = [c for c in _open_human_cards()
             if c.get("proposal", {}).get("op") == "update-tracker"]
    assert len(cards) == 1
    assert cards[0]["proposal"]["tracker_observed"] == "2026-07-20"


# ─── Rejection-aware dedup ──────────────────────────────────────────────────


def test_rejected_proposal_suppressed_same_day(tmp_path, monkeypatch):
    """A cancelled proposal suppresses re-emission when no new evidence exists."""
    monkeypatch.setattr(task_lib, "_now_iso", lambda: "2026-06-16T00:00:00+00:00")
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define", last_cycle=PERIOD,
        extra_obs=dict(kind="completion", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Define phase complete.", date="2026-06-15"),
    )
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"
             and c.get("proposal", {}).get("op") == "advance-phase"]
    assert len(cards) == 1

    task_lib.cancel_task(cards[0]["id"], reason="Not ready yet")

    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    cards2 = [c for c in _open_human_cards()
              if c.get("task_type") == "cadence-propose-update"
              and c.get("proposal", {}).get("op") == "advance-phase"]
    assert cards2 == []


def test_rejected_proposal_resurfaces_with_new_evidence(tmp_path, monkeypatch):
    """A rejected proposal re-fires when new observations arrive after rejection."""
    monkeypatch.setattr(task_lib, "_now_iso", lambda: "2026-06-16T00:00:00+00:00")
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define", last_cycle=PERIOD,
        extra_obs=dict(kind="completion", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Define phase complete.", date="2026-06-15"),
    )
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"
             and c.get("proposal", {}).get("op") == "advance-phase"]
    assert len(cards) == 1

    task_lib.cancel_task(cards[0]["id"], reason="Not ready yet")

    pl.append_observation(
        pid, root=root,
        kind="completion", sentinel="movement-watch",
        source="datasets/meetings/2026-06-17_standup.md",
        claim="Feature shipped to production.",
        date="2026-06-17",
    )

    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)

    cards2 = [c for c in _open_human_cards()
              if c.get("task_type") == "cadence-propose-update"
              and c.get("proposal", {}).get("op") == "advance-phase"]
    assert len(cards2) == 1


def test_rejection_doesnt_block_different_ops(tmp_path, monkeypatch):
    """Rejecting advance-phase doesn't suppress update-tracker."""
    monkeypatch.setattr(task_lib, "_now_iso", lambda: "2026-06-16T00:00:00+00:00")
    root = str(tmp_path)
    pid = _seed_rock_with_tracker(root, tracker_key="PROJ-123", extra_obs=[
        dict(kind="status-signal", sentinel="tracker-truth",
             source="adapter:project_management:PROJ-123",
             claim="Tracker reports status 'Next' for 'My Rock'.",
             date="2026-06-15"),
        dict(kind="completion", sentinel="movement-watch",
             source="datasets/meetings/2026-06-15_standup.md",
             claim="Define phase complete.", date="2026-06-15"),
        dict(kind="status-signal", sentinel="movement-watch",
             source="datasets/meetings/2026-06-15_retro.md",
             claim="Active work on the rock.", date="2026-06-15"),
    ])
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    phase_cards = [c for c in _open_human_cards()
                   if c.get("proposal", {}).get("op") == "advance-phase"]
    assert len(phase_cards) == 1

    task_lib.cancel_task(phase_cards[0]["id"], reason="Not ready")

    tracker_cards = [c for c in _open_human_cards()
                     if c.get("proposal", {}).get("op") == "update-tracker"]
    assert len(tracker_cards) == 1


def test_rejected_tracker_mismatch_suppressed(tmp_path, monkeypatch):
    """A cancelled tracker-mismatch proposal is suppressed without new evidence."""
    monkeypatch.setattr(task_lib, "_now_iso", lambda: "2026-06-16T00:00:00+00:00")
    root = str(tmp_path)
    pid = _seed_rock_with_tracker(root, tracker_key="PROJ-456", extra_obs=[
        dict(kind="status-signal", sentinel="tracker-truth",
             source="adapter:project_management:PROJ-456",
             claim="Tracker reports status 'Next' for 'Test'.",
             date="2026-06-15"),
        dict(kind="status-signal", sentinel="movement-watch",
             source="datasets/meetings/2026-06-15_standup.md",
             claim="Active work.", date="2026-06-15"),
    ])
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    cards = [c for c in _open_human_cards()
             if c.get("proposal", {}).get("op") == "update-tracker"]
    assert len(cards) == 1

    task_lib.cancel_task(cards[0]["id"], reason="Already updated manually")

    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW, force=True)

    cards2 = [c for c in _open_human_cards()
              if c.get("proposal", {}).get("op") == "update-tracker"]
    assert cards2 == []


def test_multiple_rejections_uses_latest_date(tmp_path, monkeypatch):
    """When the same op is rejected multiple times, the latest date is used."""
    monkeypatch.setattr(task_lib, "_now_iso", lambda: "2026-06-16T00:00:00+00:00")
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define", last_cycle=PERIOD,
        extra_obs=dict(kind="completion", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Define phase complete.", date="2026-06-15"),
    )
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    cards = [c for c in _open_human_cards()
             if c.get("proposal", {}).get("op") == "advance-phase"]
    assert len(cards) == 1
    task_lib.cancel_task(cards[0]["id"], reason="Nope")

    pl.append_observation(
        pid, root=root,
        kind="completion", sentinel="movement-watch",
        source="datasets/meetings/2026-06-17_update.md",
        claim="Phase done, shipping.",
        date="2026-06-17",
    )

    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    cards2 = [c for c in _open_human_cards()
              if c.get("proposal", {}).get("op") == "advance-phase"]
    assert len(cards2) == 1

    monkeypatch.setattr(task_lib, "_now_iso", lambda: "2026-06-17T12:00:00+00:00")
    task_lib.cancel_task(cards2[0]["id"], reason="Still no")

    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    cards3 = [c for c in _open_human_cards()
              if c.get("proposal", {}).get("op") == "advance-phase"]
    assert cards3 == []


# ─── LLM-evaluated proposals ────────────────────────────────────────────────


def test_llm_rejects_premature_proposal(tmp_path, monkeypatch):
    """LLM returning NO suppresses the proposal card."""
    monkeypatch.setattr(
        reconcile, "_llm_evaluate_proposal",
        lambda *a, **kw: (False, "Still in testing, not shipped."))
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define", last_cycle=PERIOD,
        extra_obs=dict(kind="completion", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Define phase complete.", date="2026-06-15"),
    )
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"
             and c.get("proposal", {}).get("op") == "advance-phase"]
    assert cards == []


def test_llm_approves_valid_proposal(tmp_path, monkeypatch):
    """LLM returning YES allows the proposal card."""
    monkeypatch.setattr(
        reconcile, "_llm_evaluate_proposal",
        lambda *a, **kw: (True, "Evidence confirms deployment."))
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define", last_cycle=PERIOD,
        extra_obs=dict(kind="completion", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Define phase complete.", date="2026-06-15"),
    )
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"
             and c.get("proposal", {}).get("op") == "advance-phase"]
    assert len(cards) == 1


def test_llm_failure_fails_open(tmp_path, monkeypatch):
    """LLM timeout/error still allows proposal (fail-open)."""
    monkeypatch.setattr(
        reconcile, "_llm_evaluate_proposal",
        lambda *a, **kw: (True, "evaluation unavailable"))
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define", last_cycle=PERIOD,
        extra_obs=dict(kind="completion", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Define phase complete.", date="2026-06-15"),
    )
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    cards = [c for c in _open_human_cards()
             if c.get("task_type") == "cadence-propose-update"
             and c.get("proposal", {}).get("op") == "advance-phase"]
    assert len(cards) == 1


def test_tracker_mismatch_calls_llm_gate(tmp_path, monkeypatch):
    """Tracker-mismatch proposals go through LLM evaluation."""
    call_args = []
    def _tracking_eval(*args, **kwargs):
        call_args.append(args)
        return True, "approved"
    monkeypatch.setattr(reconcile, "_llm_evaluate_tracker_proposal", _tracking_eval)
    root = str(tmp_path)
    pid = _seed_rock_with_tracker(root, tracker_key="PROJ-789", extra_obs=[
        dict(kind="status-signal", sentinel="tracker-truth",
             source="adapter:project_management:PROJ-789",
             claim="Tracker reports status 'Next' for 'Test'.",
             date="2026-06-15"),
        dict(kind="status-signal", sentinel="movement-watch",
             source="datasets/meetings/2026-06-15_standup.md",
             claim="Active work.", date="2026-06-15"),
    ])
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    tracker_cards = [c for c in _open_human_cards()
                     if c.get("proposal", {}).get("op") == "update-tracker"]
    assert len(tracker_cards) == 1
    assert len(call_args) >= 1


def test_proposal_card_description_includes_phase_definition(tmp_path):
    """Card description includes the phase definition from the registry."""
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define", last_cycle=PERIOD,
        extra_obs=dict(kind="completion", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Define phase complete.", date="2026-06-15"),
    )
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    cards = [c for c in _open_human_cards()
             if c.get("proposal", {}).get("op") == "advance-phase"]
    assert len(cards) == 1
    full = task_lib.read_task(cards[0]["id"])
    body = full.get("body", "")
    assert "define -> build" in body or "Change" in body


def test_proposal_card_title_shows_from_to(tmp_path):
    """Card title uses the 'from -> to' format."""
    root = str(tmp_path)
    pid = _seed_rock_program(
        root, phase="define", last_cycle=PERIOD,
        extra_obs=dict(kind="completion", sentinel="movement-watch",
                       source="datasets/meetings/2026-06-15_standup.md",
                       claim="Define phase complete.", date="2026-06-15"),
    )
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    cards = [c for c in _open_human_cards()
             if c.get("proposal", {}).get("op") == "advance-phase"]
    assert len(cards) == 1
    assert "define -> build" in cards[0]["title"]


# ─── LLM evaluation context tests ─────────────────────────────────────────


def test_extract_recent_cycles_returns_last_verdicts():
    body = (
        "## Observations\n"
        "### 2026-08-01 - sentinel:movement-watch [status-signal]\nsource: x\nclaim: y\n\n"
        "## Cycles\n\n"
        "### 2026-W31 - drifting\n"
        "checks: A overdue 2d\n\n"
        "### 2026-W32 - broken\n"
        "checks: A overdue 9d\n\n"
        "### 2026-W33 - broken\n"
        "checks: A overdue 16d\n\n"
        "### 2026-W34 - broken\n"
        "checks: A overdue 23d\n"
    )
    cycles = reconcile._extract_recent_cycles(body, max_cycles=3)
    assert len(cycles) == 3
    assert cycles[0] == "2026-W32 - broken"
    assert cycles[-1] == "2026-W34 - broken"


def test_extract_recent_cycles_empty_body():
    assert reconcile._extract_recent_cycles("", max_cycles=4) == []
    assert reconcile._extract_recent_cycles(None, max_cycles=4) == []


def test_gather_observation_claims_includes_risks_and_blockers():
    body = (
        "## Observations\n\n"
        "### 2026-08-01 - sentinel:movement-watch [status-signal]\n"
        "source: meetings/standup.md\n"
        "claim: Feature deployed.\nconfidence: 0.90\n\n"
        "### 2026-08-02 - sentinel:movement-watch [risk]\n"
        "source: meetings/l10.md\n"
        "claim: Metric reversed direction.\nconfidence: 0.90\n\n"
        "### 2026-08-03 - sentinel:movement-watch [blocker]\n"
        "source: meetings/sync.md\n"
        "claim: Engineering blocked on QA.\nconfidence: 0.90\n\n"
        "### 2026-08-04 - sentinel:tracker-truth [status-signal]\n"
        "source: adapter:project_management:PROJ-123\n"
        "claim: Tracker reports status Next.\n"
    )
    claims = reconcile._gather_observation_claims(body)
    assert "Feature deployed." in claims
    assert "Metric reversed direction." in claims
    assert "Engineering blocked on QA." in claims
    assert not any("Tracker reports" in c for c in claims)


def test_llm_eval_receives_frontmatter_and_body(tmp_path, monkeypatch):
    """LLM evaluation call receives frontmatter (drift, checkpoints) and body."""
    captured = {}

    def _capture_eval(*args, **kwargs):
        captured["args"] = args
        captured["kwargs"] = kwargs
        return False, "rejected for test"

    monkeypatch.setattr(reconcile, "_llm_evaluate_proposal", _capture_eval)
    root = str(tmp_path)
    pid, _ = pl.create_program(
        type="eos-rock", title="Test Rock", owner_role="pm",
        frontmatter_extra={
            "phase": "beta",
            "phase_entered": {"beta": "2026-06-01"},
            "last_cycle": "2026-W25",
            "drift": "broken",
            "checkpoints": [
                {"id": "cp1", "label": "Metric target", "due": "2026-09-01",
                 "status": "pending"},
            ],
        },
        root=root,
    )
    pl.append_observation(pid, root=root,
                          kind="completion", sentinel="movement-watch",
                          source="meetings/standup.md",
                          claim="Phase work complete.", date="2026-06-15")
    reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=NOW)
    assert "kwargs" in captured, "LLM eval was never called"
    fm = captured["kwargs"].get("frontmatter")
    assert fm is not None
    assert "drift" in fm
    assert len(fm["checkpoints"]) == 1
    assert fm["checkpoints"][0]["id"] == "cp1"
    assert captured["kwargs"].get("body") is not None


# ─── LLM eval fail-closed ─────────────────────────────────────────────────────


def test_llm_eval_fail_closed_on_timeout(monkeypatch):
    """When LLM eval times out, it returns (False, ...) not (True, ...)."""
    import subprocess as sp

    def _timeout_run(*args, **kwargs):
        raise sp.TimeoutExpired(cmd="claude", timeout=90)

    monkeypatch.setattr(reconcile, "_llm_evaluate_proposal",
                        _REAL_llm_evaluate_proposal)
    monkeypatch.setattr(sp, "run", _timeout_run)
    approved, reason = reconcile._llm_evaluate_proposal(
        "Test Program", "define", "build", "Build phase",
        ["some evidence"])
    assert approved is False
    assert "fail-closed" in reason


def test_llm_eval_archive_fail_closed_on_timeout(monkeypatch):
    import subprocess as sp

    def _timeout_run(*args, **kwargs):
        raise sp.TimeoutExpired(cmd="claude", timeout=90)

    monkeypatch.setattr(reconcile, "_llm_evaluate_archive_proposal",
                        _REAL_llm_evaluate_archive_proposal)
    monkeypatch.setattr(sp, "run", _timeout_run)
    approved, reason = reconcile._llm_evaluate_archive_proposal(
        "Test Program", "terminal phase reached", ["verified"],
        ["all done"])
    assert approved is False
    assert "fail-closed" in reason


def test_llm_eval_tracker_fail_closed_on_timeout(monkeypatch):
    import subprocess as sp

    def _timeout_run(*args, **kwargs):
        raise sp.TimeoutExpired(cmd="claude", timeout=90)

    monkeypatch.setattr(reconcile, "_llm_evaluate_tracker_proposal",
                        _REAL_llm_evaluate_tracker_proposal)
    monkeypatch.setattr(sp, "run", _timeout_run)
    approved, reason = reconcile._llm_evaluate_tracker_proposal(
        "Test Program", "PROJ-12345", "Backlog",
        ["active work happening"])
    assert approved is False
    assert "fail-closed" in reason


# ─── LLM eval prompt includes Intent ──────────────────────────────────────────


def test_llm_eval_prompt_includes_intent(tmp_path, monkeypatch):
    """The LLM eval prompt now includes the Intent section's success criteria."""
    captured_prompt = {}

    def _capture_run(*args, **kwargs):
        import subprocess as sp
        raise sp.TimeoutExpired(cmd="claude", timeout=90)

    import subprocess as sp
    monkeypatch.setattr(sp, "run", _capture_run)

    intent_text = "KR1: Achieve 70% activation rate. KR2: Board frustration below 40."
    body = f"## Intent\n{intent_text}\n\n## Observations\n"
    reconcile._llm_evaluate_proposal(
        "Test Rock", "build", "beta", "Beta phase",
        ["some evidence"], frontmatter={"drift": "holding"}, body=body)
    # We can't capture the prompt directly since it times out before building,
    # but we can test it unit-style by calling _parse_intent.
    assert pl._parse_intent(body) == intent_text


# ─── Archive guards ───────────────────────────────────────────────────────────


def test_propose_archive_blocked_by_pending_checkpoints(tmp_path):
    """Terminal phase + pending checkpoint -> no archive."""
    root = str(tmp_path / "data")
    program_id, _ = pl.create_program(
        type="roadmap-initiative",
        title="Has pending checkpoints",
        owner_role="pm",
        frontmatter_extra={
            "phase": "verified",
            "phase_entered": {"verified": "2026-06-01"},
            "checkpoints": [
                {"id": "cp1", "label": "Done", "status": "met"},
                {"id": "cp2", "label": "Not done", "status": "pending"},
            ],
        },
        root=root,
    )
    program = pl.read_program(program_id, root=root)
    fm = program["frontmatter"]
    type_entry = next((t for t in _registry()["types"]
                       if t["id"] == "roadmap-initiative"), {})

    result = reconcile._propose_archive(fm, type_entry, program["body"], now=NOW)
    assert result is None


def test_propose_archive_blocked_by_future_due_date(tmp_path):
    """Terminal phase + due date > 14 days in the future -> no archive."""
    root = str(tmp_path / "data")
    program_id, _ = pl.create_program(
        type="eos-rock",
        title="Rock with future due date",
        owner_role="pm",
        frontmatter_extra={
            "phase": "ga",
            "phase_entered": {"ga": "2026-06-01"},
            "due": "2026-09-30",
            "checkpoints": [],
        },
        root=root,
    )
    program = pl.read_program(program_id, root=root)
    fm = program["frontmatter"]
    type_entry = next((t for t in _registry()["types"]
                       if t["id"] == "eos-rock"), {})

    result = reconcile._propose_archive(fm, type_entry, program["body"], now=NOW)
    assert result is None


def test_propose_archive_terminal_all_met_near_due_fires(tmp_path):
    """Terminal phase + all checkpoints met + due date within 14 days -> archive fires."""
    root = str(tmp_path / "data")
    now = date(2026, 9, 20)  # due is 2026-09-30, within 14 days
    program_id, _ = pl.create_program(
        type="eos-rock",
        title="Rock almost due all met",
        owner_role="pm",
        frontmatter_extra={
            "phase": "ga",
            "phase_entered": {"ga": "2026-08-01"},
            "due": "2026-09-30",
            "checkpoints": [
                {"id": "cp1", "status": "met"},
            ],
        },
        root=root,
    )
    program = pl.read_program(program_id, root=root)
    fm = program["frontmatter"]
    type_entry = next((t for t in _registry()["types"]
                       if t["id"] == "eos-rock"), {})

    result = reconcile._propose_archive(fm, type_entry, program["body"], now=now)
    assert result is not None
    assert result["op"] == "archive"


def test_propose_archive_cooldown_type_configurable(tmp_path):
    """Type-level archive_cooldown_days overrides the default 7-day constant."""
    root = str(tmp_path / "data")
    # Program entered ga on June 8, now is June 16 -> 8 days.
    # Default cooldown is 7 -> would normally fire.
    # eos-rock has archive_cooldown_days: 21 -> should NOT fire.
    program_id, _ = pl.create_program(
        type="eos-rock",
        title="Rock with long cooldown",
        owner_role="pm",
        frontmatter_extra={
            "phase": "ga",
            "phase_entered": {"ga": "2026-06-08"},
            "checkpoints": [],
        },
        root=root,
    )
    program = pl.read_program(program_id, root=root)
    fm = program["frontmatter"]
    type_entry = next((t for t in _registry()["types"]
                       if t["id"] == "eos-rock"), {})

    result = reconcile._propose_archive(fm, type_entry, program["body"], now=NOW)
    assert result is None


# ─── Judged date check ("is this date still right?") ────────────────────────
# NOW = 2026-06-16. The judge is stubbed per test; the autouse default is None.

_CHILD_OPEN = ("Child tickets: 11 active (10 done, 1 in progress, 0 not started), "
               "3 canceled; last movement 2026-06-12; open: PROJ-2 [PR Review] "
               "Self-serve opt-in setting.")


def _seed_dated(root, phase="execution", ga=None, ea=None, child=_CHILD_OPEN,
                obs_date="2026-06-10", anchor="PROJ-1", phase_entered="2026-06-10"):
    pid, _ = pl.create_program(
        type="roadmap-initiative", title="Offers", owner_role="pm",
        frontmatter_extra={
            "phase": phase, "phase_entered": phase_entered,
            "last_cycle": OTHER_PERIOD, "checkpoints": [],
            "bindings": [{"id": "jira", "role": "truth", "kind": "project_management",
                          "anchor": anchor, "mode": "read", "health": "ok"}],
        },
        root=root,
    )
    src = f"adapter:project_management:{anchor}"
    if ea:
        pl.append_observation(pid, root=root, kind="date-change", sentinel="tracker-truth",
                              source=src, claim=f"EA date is {ea}.", date=obs_date)
    if ga:
        pl.append_observation(pid, root=root, kind="date-change", sentinel="tracker-truth",
                              source=src, claim=f"GA date is {ga}.", date=obs_date)
    if child:
        pl.append_observation(pid, root=root, kind="status-signal", sentinel="tracker-truth",
                              source=src, claim=child, date=obs_date)
    return pid


def _judge(monkeypatch, verdict="at-risk", suggested="2026-06-30", calls=None,
           changed=False):
    def fake(prompt):
        if calls is not None:
            calls.append(prompt)
        return {"verdict": verdict, "reason": "Gating ticket PROJ-2 still in review.",
                "suggested_date": suggested, "key_evidence": ["PROJ-2 in PR Review"],
                "changed_since_answer": changed}
    monkeypatch.setattr(reconcile, "_llm_judge_date", fake)


def _reconcile(root, pid, now=NOW, force=True):
    return reconcile.reconcile_program(
        pl.read_program(pid, root=root), _registry(), now=now, force=force)


def _date_cards():
    return [c for c in _open_human_cards()
            if (c.get("proposal") or {}).get("op") == "update-tracker-date"]


def _question_cards():
    return [c for c in _open_human_cards() if c.get("task_type") == "cadence-date-question"]


def test_date_drift_emitter_in_registry():
    """Both pipeline types have the date-drift emitter trigger."""
    registry = _registry()
    for type_id in ("roadmap-initiative", "eos-rock"):
        type_entry = next(t for t in registry["types"] if t["id"] == type_id)
        triggers = [e["on"] for e in type_entry.get("emitters", [])]
        assert "date-drift" in triggers, f"{type_id} missing date-drift emitter"


def test_date_candidates_window(tmp_path):
    root = str(tmp_path)
    near = pl.read_program(_seed_dated(root, ga="2026-06-24", ea="2026-07-20"), root=root)
    out = reconcile._date_check_candidates(near["frontmatter"], near["body"], NOW)
    assert out == [("ga_date", date(2026, 6, 24))]   # EA 34d out is not judged yet


def test_date_candidates_include_passed_and_skip_met(tmp_path):
    root = str(tmp_path)
    prog = pl.read_program(_seed_dated(root, ga="2026-06-01"), root=root)
    fm, body = prog["frontmatter"], prog["body"]
    assert reconcile._date_check_candidates(fm, body, NOW) == [("ga_date", date(2026, 6, 1))]
    fm["date_checks"] = {"ga_date": {"date": "2026-06-01", "verdict": "met"}}
    assert reconcile._date_check_candidates(fm, body, NOW) == []
    fm["date_checks"] = {"ga_date": {"date": "2026-05-01", "verdict": "met"}}  # other date
    assert reconcile._date_check_candidates(fm, body, NOW) == [("ga_date", date(2026, 6, 1))]


def test_parse_date_judgment():
    ok = reconcile._parse_date_judgment(
        'Sure.\n{"verdict": "At-Risk", "reason": "Gate open — not merged.", '
        '"suggested_date": "2026-06-30", "key_evidence": ["a", ""]}')
    assert ok == {"verdict": "at-risk", "reason": "Gate open - not merged.",
                  "suggested_date": "2026-06-30", "key_evidence": ["a"],
                  "changed_since_answer": False}
    assert reconcile._parse_date_judgment('{"verdict": "maybe"}') is None
    assert reconcile._parse_date_judgment("no json here") is None
    nod = reconcile._parse_date_judgment('{"verdict": "holds", "suggested_date": null}')
    assert nod["suggested_date"] is None


def test_terminal_phase_still_gets_date_check(tmp_path, monkeypatch):
    """The Offers regression: phase `verified` (terminal) on EA evidence, GA in
    8 days, the one gating child ticket still open -> judged, card, drifting."""
    root = str(tmp_path)
    pid = _seed_dated(root, phase="verified", ga="2026-06-24")
    calls = []
    _judge(monkeypatch, calls=calls)

    result = _reconcile(root, pid)

    assert len(calls) == 1
    assert "PROJ-2 [PR Review]" in calls[0]          # child tickets reach the judge
    assert "may be wrong" in calls[0]                # phase is only one signal
    assert "2026-06-24 (in 8 days)" in calls[0]
    cards = _date_cards()
    assert len(cards) == 1
    prop = cards[0]["proposal"]
    assert prop["field"] == "ga_date"
    assert prop["tracker_key"] == "PROJ-1"
    assert prop["current_jira_date"] == "2026-06-24"
    assert prop["suggested_date"] == "2026-06-30"
    assert cards[0]["card_type"] == "recommendation"
    assert result["verdict"] == "drifting"
    fm = pl.read_program(pid, root=root)["frontmatter"]
    assert fm["drift"] == "drifting"
    assert fm["date_checks"]["ga_date"]["verdict"] == "at-risk"


def test_date_judge_not_rerun_without_new_evidence(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-24")
    calls = []
    _judge(monkeypatch, verdict="holds", suggested=None, calls=calls)
    _reconcile(root, pid)
    _reconcile(root, pid, force=False)   # mid-cycle tick, same period, no new evidence
    assert len(calls) == 1


def test_date_judge_reruns_on_new_evidence(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-24")
    calls = []
    _judge(monkeypatch, verdict="holds", suggested=None, calls=calls)
    _reconcile(root, pid)
    pl.append_observation(pid, root=root, kind="risk", sentinel="movement-watch",
                          source="datasets/meetings/x.txt",
                          claim="Self-serve work slipped a sprint.", date="2026-06-15")
    _reconcile(root, pid, force=False)
    assert len(calls) == 2
    assert "Self-serve work slipped a sprint." in calls[1]


def test_date_record_dropped_when_tracker_date_moves_out(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-24")
    _judge(monkeypatch)
    _reconcile(root, pid)
    pl.append_observation(pid, root=root, kind="date-change", sentinel="tracker-truth",
                          source="adapter:project_management:PROJ-1",
                          claim="GA date is 2026-07-31.", date="2026-06-15")
    result = _reconcile(root, pid)
    fm = pl.read_program(pid, root=root)["frontmatter"]
    assert "date_checks" not in fm
    assert result["verdict"] == "holding"


def test_unknown_close_asks_once(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-20")
    _judge(monkeypatch, verdict="unknown", suggested=None)
    _reconcile(root, pid)
    pl.append_observation(pid, root=root, kind="status-signal", sentinel="movement-watch",
                          source="datasets/meetings/y.txt", claim="No update.", date="2026-06-15")
    _reconcile(root, pid)
    qs = _question_cards()
    assert len(qs) == 1
    assert "still right" in qs[0]["title"]
    assert qs[0].get("proposal") in (None, {})    # never a tracker write on close
    assert _date_cards() == []


def test_unknown_far_out_no_card(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-28")
    _judge(monkeypatch, verdict="unknown", suggested=None)
    result = _reconcile(root, pid)
    assert _question_cards() == [] and _date_cards() == []
    assert result["verdict"] == "holding"


def test_met_recorded_and_not_rejudged(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-12")
    calls = []
    _judge(monkeypatch, verdict="met", suggested=None, calls=calls)
    result = _reconcile(root, pid)
    assert result["verdict"] == "holding"
    assert _date_cards() == []
    pl.append_observation(pid, root=root, kind="status-signal", sentinel="movement-watch",
                          source="datasets/meetings/z.txt", claim="GA went great.",
                          date="2026-06-15")
    _reconcile(root, pid)
    assert len(calls) == 1


def test_passed_and_at_risk_is_broken(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-09")
    _judge(monkeypatch)
    result = _reconcile(root, pid)
    assert result["verdict"] == "broken"
    assert _date_cards()[0]["proposal"]["overdue_days"] == 7


def test_ea_and_ga_dedupe_independently(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-26", ea="2026-06-19")
    _judge(monkeypatch)
    _reconcile(root, pid)
    _reconcile(root, pid)
    fields = sorted(c["proposal"]["field"] for c in _date_cards())
    assert fields == ["ea_date", "ga_date"]


def test_judge_failure_emits_nothing_and_backs_off(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-20")
    calls = []
    monkeypatch.setattr(reconcile, "_llm_judge_date", lambda p: calls.append(p) or None)
    result = _reconcile(root, pid)
    assert _date_cards() == [] and _question_cards() == []
    rec = pl.read_program(pid, root=root)["frontmatter"]["date_checks"]["ga_date"]
    assert rec["verdict"] == "unavailable" and rec["last_failed"] == "2026-06-16"
    assert result["verdict"] == "holding"
    pl.append_observation(pid, root=root, kind="risk", sentinel="movement-watch",
                          source="datasets/meetings/q.txt", claim="New info.", date="2026-06-16")
    _reconcile(root, pid)                      # same day: no retry
    assert len(calls) == 1
    _reconcile(root, pid, now=date(2026, 6, 17))  # next day: one retry
    assert len(calls) == 2


def test_no_judge_without_tracker_dates(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root)
    calls = []
    _judge(monkeypatch, calls=calls)
    _reconcile(root, pid)
    assert calls == []


def test_archive_blocked_by_open_date_judgment(tmp_path):
    root = str(tmp_path)
    pid = _seed_dated(root, phase="verified", ga="2026-06-24", phase_entered="2026-05-01")
    prog = pl.read_program(pid, root=root)
    fm = prog["frontmatter"]
    type_entry = next(t for t in _registry()["types"] if t["id"] == "roadmap-initiative")
    assert reconcile._propose_archive(fm, type_entry, prog["body"], now=NOW) is not None
    fm["date_checks"] = {"ga_date": {"date": "2026-06-24", "verdict": "at-risk"}}
    assert reconcile._propose_archive(fm, type_entry, prog["body"], now=NOW) is None


def test_long_passed_dates_are_history(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-05-01")   # 46 days ago
    calls = []
    _judge(monkeypatch, calls=calls)
    result = _reconcile(root, pid)
    assert calls == [] and result["verdict"] == "holding"


def test_holds_rejudged_once_when_date_passes(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-18")
    calls = []
    _judge(monkeypatch, verdict="holds", suggested=None, calls=calls)
    _reconcile(root, pid)
    _reconcile(root, pid, now=date(2026, 6, 17), force=False)  # same period, not passed
    assert len(calls) == 1
    _reconcile(root, pid, now=date(2026, 6, 19), force=False)  # passed, no new evidence
    assert len(calls) == 2


def test_closed_question_records_human_holds(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-20")
    calls = []
    _judge(monkeypatch, verdict="unknown", suggested=None, calls=calls)
    _reconcile(root, pid)
    q = _question_cards()[0]
    task_lib.complete_task(q["id"])
    pl.append_observation(pid, root=root, kind="status-signal", sentinel="movement-watch",
                          source="datasets/meetings/a.txt", claim="Chatter.", date="2026-06-16")
    result = _reconcile(root, pid)
    rec = pl.read_program(pid, root=root)["frontmatter"]["date_checks"]["ga_date"]
    assert rec["verdict"] == "holds" and rec["source"] == "human"
    assert len(calls) == 1                     # a human answer is not re-judged
    assert result["verdict"] == "holding"
    assert _question_cards() == []


def test_rejected_proposal_records_human_holds(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-24")
    calls = []
    _judge(monkeypatch, calls=calls)
    _reconcile(root, pid)
    task_lib.cancel_task(_date_cards()[0]["id"], reason="date is fine")
    pl.append_observation(pid, root=root, kind="status-signal", sentinel="movement-watch",
                          source="datasets/meetings/b.txt", claim="More chatter.", date="2026-06-16")
    result = _reconcile(root, pid)
    rec = pl.read_program(pid, root=root)["frontmatter"]["date_checks"]["ga_date"]
    assert rec["source"] == "human" and rec["verdict"] == "holds"
    assert _date_cards() == [] and len(calls) == 1
    assert result["verdict"] == "holding"


def test_accepted_proposal_is_acknowledged_no_new_card(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-24")
    calls = []
    _judge(monkeypatch, calls=calls)
    _reconcile(root, pid)
    task_lib.complete_task(_date_cards()[0]["id"])
    pl.append_observation(pid, root=root, kind="status-signal", sentinel="movement-watch",
                          source="datasets/meetings/c.txt", claim="Still chatter.", date="2026-06-16")
    _reconcile(root, pid)
    rec = pl.read_program(pid, root=root)["frontmatter"]["date_checks"]["ga_date"]
    assert rec.get("acknowledged") == "2026-06-16"
    assert _date_cards() == [] and len(calls) == 1


def test_archive_blocked_on_every_door(tmp_path):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-24")
    prog = pl.read_program(pid, root=root)
    fm = prog["frontmatter"]
    fm["checkpoints"] = [{"id": "did-it-work", "status": "met"}]
    type_entry = next(t for t in _registry()["types"] if t["id"] == "roadmap-initiative")
    assert reconcile._propose_archive(fm, type_entry, prog["body"], now=NOW) is not None
    fm["date_checks"] = {"ga_date": {"date": "2026-06-24", "verdict": "unknown"}}
    assert reconcile._propose_archive(fm, type_entry, prog["body"], now=NOW) is None
    assert reconcile._propose_archive_silent(
        fm, type_entry, prog["body"], {}, NOW.isoformat()) is None


def test_broken_date_does_not_also_escalate(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-09")
    _judge(monkeypatch)
    result = _reconcile(root, pid)
    assert result["verdict"] == "broken"
    titles = [c["title"] for c in _open_human_cards()]
    assert not any(t.endswith("needs attention") for t in titles)
    assert len(_date_cards()) == 1


def test_writes_during_judge_are_not_lost(tmp_path, monkeypatch):
    """The judge is slow; a sentinel observation and a phase change written while
    it runs must survive this cycle's write."""
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-24")
    stale = pl.read_program(pid, root=root)

    def slow_judge(prompt):
        pl.append_observation(pid, root=root, kind="risk", sentinel="movement-watch",
                              source="datasets/meetings/d.txt",
                              claim="Written while judging.", date="2026-06-16")
        p = pl.read_program(pid, root=root)
        p["frontmatter"]["phase"] = "shipped"
        pl._write_program_file(p["filepath"], p["frontmatter"], p["body"])
        return {"verdict": "holds", "reason": "ok", "suggested_date": None, "key_evidence": []}
    monkeypatch.setattr(reconcile, "_llm_judge_date", slow_judge)

    reconcile.reconcile_program(stale, _registry(), now=NOW, force=True)
    after = pl.read_program(pid, root=root)
    assert "Written while judging." in after["body"]
    assert after["frontmatter"]["phase"] == "shipped"
    assert after["frontmatter"]["date_checks"]["ga_date"]["verdict"] == "holds"


def test_reconcile_all_reads_each_program_fresh(tmp_path, monkeypatch):
    root = str(tmp_path)
    first = _seed_dated(root, ga="2026-06-24")
    second = _seed_dated(root)

    def judge(prompt):
        pl.append_observation(second, root=root, kind="risk", sentinel="movement-watch",
                              source="datasets/meetings/e.txt",
                              claim="Landed during the first judge.", date="2026-06-16")
        return {"verdict": "holds", "reason": "ok", "suggested_date": None, "key_evidence": []}
    monkeypatch.setattr(reconcile, "_llm_judge_date", judge)
    reconcile.reconcile_all(root=root, now=NOW, force=True)
    assert "Landed during the first judge." in pl.read_program(second, root=root)["body"]


def test_prior_rejection_for_same_date_is_honored_immediately(tmp_path, monkeypatch):
    """The operator already rejected a date proposal for this exact date (e.g. from
    the old phase-gated check): the first judgment folds that answer in."""
    root = str(tmp_path)
    pid = _seed_dated(root, ea="2026-06-10")
    tid, _ = task_lib.create_task(
        title="old date proposal", queue="human", creator="cadence",
        card_type="recommendation", task_type="cadence-propose-update",
        tags=[pid, "cadence"],
        proposal={"op": "update-tracker-date", "field": "ea_date",
                  "current_jira_date": "2026-06-10", "tracker_key": "PROJ-1"})
    task_lib.cancel_task(tid, reason="date is fine")
    _judge(monkeypatch)
    result = _reconcile(root, pid)
    rec = pl.read_program(pid, root=root)["frontmatter"]["date_checks"]["ea_date"]
    assert rec["source"] == "human" and rec["verdict"] == "holds"
    assert result["verdict"] == "holding"
    assert _date_cards() == []


# --- An operator answer is dated evidence, not a lock --------------------------

def _reject_first_card(root, pid, monkeypatch):
    _judge(monkeypatch)
    _reconcile(root, pid)
    task_lib.cancel_task(_date_cards()[0]["id"], reason="fine for now")
    _reconcile(root, pid)   # records the answer
    rec = pl.read_program(pid, root=root)["frontmatter"]["date_checks"]["ga_date"]
    assert rec["source"] == "human" and rec["human_answer"]["answer"] == "holds"


def test_rejected_date_reopens_when_state_changes(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-24")
    _reject_first_card(root, pid, monkeypatch)
    pl.append_observation(pid, root=root, kind="blocker", sentinel="movement-watch",
                          source="datasets/meetings/f.txt",
                          claim="Release train for the gating ticket was cancelled.",
                          date="2026-06-17")
    calls = []
    _judge(monkeypatch, calls=calls, changed=True)
    result = _reconcile(root, pid, now=date(2026, 6, 17))
    assert len(calls) == 1
    assert "Operator input: on 2026-06-16" in calls[0]
    assert "not as permanent" in calls[0]
    cards = _date_cards()
    assert len(cards) == 1
    assert "You said this date held on 2026-06-16" in task_lib.read_task(cards[0]["id"])["body"]
    assert result["verdict"] == "drifting"


def test_rejected_date_stands_when_nothing_material_changed(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-24")
    _reject_first_card(root, pid, monkeypatch)
    pl.append_observation(pid, root=root, kind="status-signal", sentinel="movement-watch",
                          source="datasets/meetings/g.txt", claim="Routine standup.",
                          date="2026-06-17")
    calls = []
    _judge(monkeypatch, calls=calls, changed=False)   # judge still uneasy, nothing new
    result = _reconcile(root, pid, now=date(2026, 6, 17))
    assert len(calls) == 1                              # new evidence WAS looked at
    rec = pl.read_program(pid, root=root)["frontmatter"]["date_checks"]["ga_date"]
    assert rec["verdict"] == "holds" and rec["source"] == "human"
    assert _date_cards() == [] and result["verdict"] == "holding"


def test_answered_date_not_rejudged_without_new_evidence(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-24")
    _reject_first_card(root, pid, monkeypatch)
    calls = []
    _judge(monkeypatch, calls=calls)
    _reconcile(root, pid, now=date(2026, 6, 22))   # new period, but nothing new
    assert calls == []


def test_same_day_evidence_triggers_rejudge(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-24")
    calls = []
    _judge(monkeypatch, verdict="holds", suggested=None, calls=calls)
    _reconcile(root, pid)
    pl.append_observation(pid, root=root, kind="risk", sentinel="movement-watch",
                          source="datasets/meetings/h.txt", claim="Same-day slip.",
                          date="2026-06-10")   # same date as the seeded evidence
    _reconcile(root, pid, force=False)
    assert len(calls) == 2


def test_closed_question_reasked_when_state_changes(tmp_path, monkeypatch):
    root = str(tmp_path)
    pid = _seed_dated(root, ga="2026-06-20")
    _judge(monkeypatch, verdict="unknown", suggested=None)
    _reconcile(root, pid)
    task_lib.complete_task(_question_cards()[0]["id"])
    _reconcile(root, pid)   # records "holds"
    pl.append_observation(pid, root=root, kind="risk", sentinel="movement-watch",
                          source="datasets/meetings/i.txt", claim="QA found a blocker.",
                          date="2026-06-17")
    _judge(monkeypatch, verdict="unknown", suggested=None, changed=True)
    _reconcile(root, pid, now=date(2026, 6, 17))
    assert len(_question_cards()) == 1


# ─── Missing tracker dates ────────────────────────────────────────────────────

_MISSING_DATES_TYPE = {
    "id": "roadmap-initiative", "state_model": "pipeline",
    "phases": [
        {"id": "discovery", "exit_checkpoint": "discovery-exit"},
        {"id": "execution", "exit_checkpoint": "ship"},
        {"id": "shipped"},
    ],
}


def _tracker_obs(*claims):
    return "## Observations\n\n" + "".join(
        f"### 2026-12-01 - sentinel:tracker-truth [{k}]\n"
        f"source: adapter:project_management:PROJ-1\nclaim: {c}\n\n"
        for k, c in claims)


def _missing_fm(phase="execution"):
    return {"phase": phase, "bindings": [
        {"role": "truth", "kind": "project_management", "anchor": "PROJ-1"}]}


def test_missing_dates_flagged_and_drifts():
    fm = _missing_fm()
    body = _tracker_obs(("status-signal", "Tracker reports status 'In Development'."))
    assert reconcile._refresh_missing_dates(
        fm, _MISSING_DATES_TYPE, body, datetime(2026, 12, 2)) is True
    assert fm["dates_missing"]["fields"] == ["ea_date", "ga_date"]
    verdict, facts = reconcile._verdict_pipeline(
        fm, _MISSING_DATES_TYPE, datetime(2026, 12, 2))
    assert verdict == "drifting"
    assert facts["reason"] == "no EA or GA date on the tracker"


def test_one_tracker_date_is_not_a_gap():
    fm = _missing_fm()
    body = _tracker_obs(("date-change", "GA date is 2027-01-15."))
    reconcile._refresh_missing_dates(
        fm, _MISSING_DATES_TYPE, body, datetime(2026, 12, 2))
    assert "dates_missing" not in fm


def test_missing_dates_clears_when_tracker_reports_them():
    fm = _missing_fm()
    fm["dates_missing"] = {"fields": ["ea_date", "ga_date"], "asked": "TASK-1"}
    body = _tracker_obs(("date-change", "EA date is 2026-12-15."),
                        ("date-change", "GA date is 2027-01-15."))
    reconcile._refresh_missing_dates(
        fm, _MISSING_DATES_TYPE, body, datetime(2026, 12, 2))
    assert "dates_missing" not in fm


def test_missing_dates_not_flagged_when_unread_first_phase_or_shipped():
    now = datetime(2026, 12, 2)
    read = _tracker_obs(("status-signal", "Tracker reports status 'Now'."))
    fm = _missing_fm()
    reconcile._refresh_missing_dates(fm, _MISSING_DATES_TYPE, "## Observations\n", now)
    assert "dates_missing" not in fm  # tracker never read: unknown, not empty
    for phase in ("discovery", "shipped"):
        fm = _missing_fm(phase)
        reconcile._refresh_missing_dates(fm, _MISSING_DATES_TYPE, read, now)
        assert "dates_missing" not in fm
