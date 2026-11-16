#!/usr/bin/env python3
"""
test_cadence_scheduler.py - Unit tests for the CadenceScheduler daemon (Task 5).

These tests NEVER start a real daemon thread and NEVER sleep. They call tick()
directly and monkeypatch reconcile.reconcile_all, mirroring how the cron path is
exercised. The task_server.py wiring is verified by import-ability + the live
e2e (a later controller step), not here.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

import pytest

from cadence.scheduler import CadenceScheduler
from cadence import reconcile
from cadence import scheduler as _sched


@pytest.fixture(autouse=True)
def _never_spawn_real_sentinels(monkeypatch):
    """No test may launch a real sentinel subprocess or read live telemetry.
    (Catch-up scheduling makes almost any real tick 'due', so an unpatched
    start()/tick() would spawn real LLM sentinel runs against the live repo.)"""
    monkeypatch.setattr(_sched, "_dispatch_sentinel", lambda name: None)
    monkeypatch.setattr(_sched, "_read_sentinel_runs", lambda: {})


def test_tick_calls_reconcile_all_once(monkeypatch):
    """tick() invokes reconcile.reconcile_all exactly once."""
    calls = []

    def fake_reconcile_all(*args, **kwargs):
        calls.append((args, kwargs))
        return [
            {"program_id": "PROG-0001", "verdict": "broken", "new_cycle": True, "emitted": ["TASK-0001"]},
            {"program_id": "PROG-0002", "verdict": "holding", "new_cycle": False, "emitted": []},
        ]

    monkeypatch.setattr(reconcile, "reconcile_all", fake_reconcile_all)

    scheduler = CadenceScheduler()
    scheduler.tick()

    assert len(calls) == 1


def test_tick_swallows_reconcile_errors(monkeypatch):
    """A reconcile_all that raises must NOT propagate out of tick()."""
    def boom(*args, **kwargs):
        raise RuntimeError("reconcile blew up")

    monkeypatch.setattr(reconcile, "reconcile_all", boom)

    scheduler = CadenceScheduler()
    # Must not raise.
    scheduler.tick()

    # State stays usable: a subsequent good tick still runs.
    calls = []
    monkeypatch.setattr(reconcile, "reconcile_all", lambda *a, **k: calls.append(1) or [])
    scheduler.tick()
    assert len(calls) == 1


def test_double_start_guard(monkeypatch):
    """start() twice does not spawn a second thread; stop() cleans up."""
    # Keep tick() inert so the daemon's startup tick does no real work.
    monkeypatch.setattr(reconcile, "reconcile_all", lambda *a, **k: [])

    scheduler = CadenceScheduler()
    try:
        scheduler.start()
        first_thread = scheduler._thread
        scheduler.start()  # guarded - same thread, no second spawn
        assert scheduler._thread is first_thread
    finally:
        scheduler.stop()
    assert scheduler._running is False


# ─── Sentinel scheduling ─────────────────────────────────────────────────────
#
# Slots are LOCAL wall-clock hours (9am / 1pm). A slot that no tick landed in
# (laptop asleep, server down, DST shift) catches up on the next tick, and
# "already ran" is read from the persisted sentinel-runs.json telemetry so a
# server restart neither skips nor double-fires a slot. Regression: the old
# exact-UTC-hour gate silently stopped all sentinel runs on 2026-10-30 after
# the US DST change moved 13:00 UTC to 8am local.

from datetime import datetime, timedelta, timezone

from cadence import scheduler as sched_mod
from cadence.scheduler import _due_slot, _sentinels_due, _is_workday, SENTINEL_HOURS

EST = timezone(timedelta(hours=-5))


def _iso_utc(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def test_sentinel_hours_are_local_9_and_13():
    assert tuple(SENTINEL_HOURS) == (9, 13)


def test_no_slot_before_first_hour_or_on_weekend():
    assert _due_slot(datetime(2026, 11, 16, 8, 59, tzinfo=EST)) is None
    sat = datetime(2026, 11, 14, 15, 0, tzinfo=EST)
    assert not _is_workday(sat)
    assert _due_slot(sat) is None


def test_due_slot_is_latest_slot_at_or_before_now():
    assert _due_slot(datetime(2026, 11, 16, 9, 40, tzinfo=EST)).hour == 9
    assert _due_slot(datetime(2026, 11, 16, 12, 59, tzinfo=EST)).hour == 9
    assert _due_slot(datetime(2026, 11, 16, 17, 5, tzinfo=EST)).hour == 13


def test_missed_slot_catches_up_on_later_tick():
    """The DST regression: first tick of the day at 9:37am local still fires."""
    now = datetime(2026, 11, 16, 9, 37, tzinfo=EST)
    runs = {n: {"last_run": "2026-10-30T13:43:26Z"} for n in sched_mod.SENTINEL_NAMES}
    slot, due = _sentinels_due(now, runs, last_dispatched_slot=None)
    assert slot is not None and slot.hour == 9
    assert sorted(due) == sorted(sched_mod.SENTINEL_NAMES)


def test_not_due_when_telemetry_shows_run_since_slot():
    now = datetime(2026, 11, 16, 11, 0, tzinfo=EST)
    ran = _iso_utc(datetime(2026, 11, 16, 9, 5, tzinfo=EST))
    runs = {n: {"last_run": ran} for n in sched_mod.SENTINEL_NAMES}
    _, due = _sentinels_due(now, runs, last_dispatched_slot=None)
    assert due == []


def test_only_the_stale_sentinel_is_due():
    now = datetime(2026, 11, 16, 14, 0, tzinfo=EST)
    fresh = _iso_utc(datetime(2026, 11, 16, 13, 10, tzinfo=EST))
    runs = {"movement-watch": {"last_run": fresh}, "tracker-truth": {"last_run": "2026-11-13T18:00:00Z"}}
    _, due = _sentinels_due(now, runs, last_dispatched_slot=None)
    assert due == ["tracker-truth"]


def test_missing_or_garbled_telemetry_counts_as_due():
    now = datetime(2026, 11, 16, 9, 30, tzinfo=EST)
    _, due = _sentinels_due(now, {"movement-watch": {"last_run": "not-a-date"}}, last_dispatched_slot=None)
    assert sorted(due) == sorted(sched_mod.SENTINEL_NAMES)


def test_in_process_guard_blocks_redispatch_within_same_slot():
    """A sentinel still running (telemetry not yet written) is not re-spawned hourly."""
    now = datetime(2026, 11, 16, 10, 30, tzinfo=EST)
    slot = _due_slot(now)
    _, due = _sentinels_due(now, {}, last_dispatched_slot=slot.isoformat())
    assert due == []


def _patch_clock_and_dispatch(monkeypatch, now, runs):
    dispatched = []
    monkeypatch.setattr(reconcile, "reconcile_all", lambda *a, **k: [])
    monkeypatch.setattr(sched_mod, "_dispatch_sentinel", lambda name: dispatched.append(name))
    monkeypatch.setattr(sched_mod, "_now_local", lambda: now)
    monkeypatch.setattr(sched_mod, "_read_sentinel_runs", lambda: runs)
    return dispatched


def test_tick_dispatches_stale_sentinels_once_per_slot(monkeypatch):
    now = datetime(2026, 11, 16, 9, 37, tzinfo=EST)
    dispatched = _patch_clock_and_dispatch(monkeypatch, now, {})
    scheduler = CadenceScheduler()
    scheduler.tick()
    assert sorted(dispatched) == sorted(sched_mod.SENTINEL_NAMES)
    scheduler.tick()  # same slot, telemetry not written yet -> no re-spawn
    assert len(dispatched) == len(sched_mod.SENTINEL_NAMES)


def test_tick_skips_sentinels_before_first_slot(monkeypatch):
    now = datetime(2026, 11, 16, 7, 0, tzinfo=EST)
    dispatched = _patch_clock_and_dispatch(monkeypatch, now, {})
    CadenceScheduler().tick()
    assert dispatched == []
