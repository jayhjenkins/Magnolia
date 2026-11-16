#!/usr/bin/env python3
"""
scheduler.py - Background clock for the deterministic Cadence reconciler.

Runs as a daemon thread inside task_server.py, mirroring cron_scheduler.py. On
each tick it calls reconcile.reconcile_all() in-process - deterministic, Tier-1,
NEVER spawning an agent. This is deliberately a SEPARATE scheduler from
CronScheduler: the cron path is create-task -> dispatch-an-LLM-agent, whereas
cadence reconcile must stay in-process and write nothing externally beyond the
existing local escalate card.

The reconciler ticks hourly and persists drift + last_run on every tick so the
Cadence tab always shows current state. Emitters (nudges, worker dispatches)
remain cycle-gated so they only fire once per period.

Sentinels (the read-only observers that feed the reconciler) are dispatched as
background subprocesses twice daily on workdays (9am and 1pm LOCAL time). They
run outside this thread so a slow LLM call never blocks the reconcile loop.

Slots are catch-up, not exact-hour: on each tick the latest slot at or before
now is "due" for any sentinel whose persisted last_run (sentinel-runs.json)
predates it. A slot no tick landed in (laptop asleep, server restarted, DST
shift) therefore runs on the next tick instead of being silently skipped.
(Regression fixed 2026-11-16: an exact-UTC-hour gate stopped every sentinel
run after the 2026-11-01 DST change moved 13:00 UTC to 8am local.)

All runtime/log strings are ASCII-safe (hyphen, never em-dash) per invariant #8.
"""

import os
import json
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cadence import reconcile

# ─── Logging ─────────────────────────────────────────────────────────────────

def _log(msg):
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    sys.stderr.write(f"[{ts}] [cadence-scheduler] {msg}\n")
    sys.stderr.flush()


# ─── Scheduler ───────────────────────────────────────────────────────────────

SENTINEL_HOURS = (9, 13)  # local wall-clock hours
SENTINEL_NAMES = ["movement-watch", "tracker-truth"]

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _now_local():
    """Current time as an aware datetime in the machine's local timezone."""
    return datetime.now().astimezone()


def _is_workday(now):
    return now.weekday() < 5


def _due_slot(now_local):
    """The latest sentinel slot today at or before now_local, or None (weekend,
    or before the first slot hour)."""
    if not _is_workday(now_local):
        return None
    past = [h for h in SENTINEL_HOURS if now_local.hour >= h]
    if not past:
        return None
    return now_local.replace(hour=max(past), minute=0, second=0, microsecond=0)


def _parse_utc(value):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def _sentinels_due(now_local, runs, last_dispatched_slot):
    """Return (slot, [sentinel names due]) for this tick.

    A sentinel is due when a slot has started today and its persisted last_run
    is missing, unparseable, or earlier than that slot. last_dispatched_slot
    (the in-process guard) stops a still-running or crashing sentinel being
    re-spawned on every hourly tick within the same slot.
    """
    slot = _due_slot(now_local)
    if slot is None or last_dispatched_slot == slot.isoformat():
        return slot, []
    due = []
    for name in SENTINEL_NAMES:
        last = _parse_utc((runs.get(name) or {}).get("last_run"))
        if last is None or last.tzinfo is None or last < slot:
            due.append(name)
    return slot, due


def _read_sentinel_runs():
    """Persisted sentinel telemetry (the same file sentinel_runner writes)."""
    path = os.path.join(_REPO_ROOT, "datasets", "cadence", "sentinel-runs.json")
    try:
        with open(path) as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _dispatch_sentinel(name):
    """Fire sentinel_runner.py in the background (fire-and-forget)."""
    script = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "sentinel_runner.py",
    )
    try:
        subprocess.Popen(
            [sys.executable, script, name],
            cwd=_REPO_ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception as e:
        _log(f"Failed to dispatch sentinel {name}: {e}")


class CadenceScheduler:
    """Background reconcile + sentinel scheduler that ticks hourly by default."""

    def __init__(self, tick_interval=3600):
        self.tick_interval = tick_interval
        self._thread = None
        self._running = False
        self._last_sentinel_slot = None

    def start(self):
        """Start the scheduler as a daemon thread."""
        if self._thread and self._thread.is_alive():
            return
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True, name="cadence-scheduler")
        self._thread.start()
        _log(f"Started (tick every {self.tick_interval}s)")

    def stop(self):
        """Stop the scheduler."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        _log("Stopped")

    def _loop(self):
        """Main loop: tick, sleep, repeat."""
        self.tick()
        while self._running:
            time.sleep(self.tick_interval)
            if self._running:
                self.tick()

    def tick(self):
        """Reconcile every active program, dispatch sentinels when due."""
        try:
            slot, due = _sentinels_due(_now_local(), _read_sentinel_runs(),
                                       self._last_sentinel_slot)
            if due:
                self._last_sentinel_slot = slot.isoformat()
                for name in due:
                    _dispatch_sentinel(name)
                _log(f"Dispatched sentinels: {', '.join(due)} "
                     f"(slot {slot.strftime('%Y-%m-%d %H:00 %Z')})")
        except Exception as e:
            _log(f"Error scheduling sentinels: {e}")

        try:
            results = reconcile.reconcile_all()
        except Exception as e:
            _log(f"Error during reconcile: {e}")
            return

        total = len(results)
        emitted = sum(
            1
            for r in results
            for e in (r.get("emitted") or [])
            if isinstance(e, str) and e.startswith("TASK-")
        )
        broke = sum(1 for r in results if r.get("verdict") == "broken")
        errored = sum(1 for r in results if "error" in r)
        if emitted or errored:
            _log(
                f"Tick complete: {total} program(s) reconciled, "
                f"{broke} broken, {emitted} card(s) emitted, {errored} error(s)"
            )


# ─── Standalone testing ──────────────────────────────────────────────────────

if __name__ == "__main__":
    _log("Running standalone - press Ctrl+C to stop")
    scheduler = CadenceScheduler(tick_interval=10)
    scheduler.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        scheduler.stop()
