import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import enforce_lib


def _setup(monkeypatch, *, tier, flag, action="send-message", revs=0):
    fm = {"task_type": action, "revision_count": revs, "id": "T-1", "status": "open"}
    state = {"revised": [], "shipped": [], "fixes": []}
    monkeypatch.setattr(enforce_lib, "tier_of", lambda k, path=None: tier)
    monkeypatch.setattr(enforce_lib, "autonomy_enabled", lambda root=None: flag)
    monkeypatch.setattr(enforce_lib, "_read_fm", lambda tid: fm)
    monkeypatch.setattr(enforce_lib, "_trigger_revision", lambda tid, fixes, n: (state["revised"].append(tid), state["fixes"].append(fixes)))
    monkeypatch.setattr(enforce_lib, "_autoship", lambda tid, at: (state["shipped"].append(tid), "shipped")[1])
    return state


def V(score):
    """A legacy verdict (no outcome) — routes on score alone, `why` is the fix text."""
    return {"score": score, "why": "because"}


def C(score, outcome, fixes=(), question="", why="note for the operator"):
    """A verdict under the v2 contract."""
    return {"score": score, "why": why, "outcome": outcome,
            "fixes": list(fixes), "question": question}


def test_shadow_parks(monkeypatch):
    _setup(monkeypatch, tier="shadow", flag=True)
    assert enforce_lib.apply_post_judge("T-1", V(3)) == "park"


def test_supervised_below_bar_revises(monkeypatch):
    s = _setup(monkeypatch, tier="supervised", flag=True)
    assert enforce_lib.apply_post_judge("T-1", V(4)) == "revise"
    assert s["revised"] == ["T-1"]


def test_supervised_below_bar_exhausted_parks(monkeypatch):
    _setup(monkeypatch, tier="supervised", flag=True, revs=99)
    assert enforce_lib.apply_post_judge("T-1", V(4)) == "park"


def test_supervised_pass_parks_for_human(monkeypatch):
    _setup(monkeypatch, tier="supervised", flag=True)
    assert enforce_lib.apply_post_judge("T-1", V(9)) == "park"


def test_autonomous_pass_action_flag_on_ships(monkeypatch):
    s = _setup(monkeypatch, tier="autonomous", flag=True)
    assert enforce_lib.apply_post_judge("T-1", V(9)) == "shipped"
    assert s["shipped"] == ["T-1"]


def test_autonomous_pass_flag_off_parks(monkeypatch):
    _setup(monkeypatch, tier="autonomous", flag=False)
    assert enforce_lib.apply_post_judge("T-1", V(9)) == "park"


def test_autonomous_pass_artifact_hard_stop_parks(monkeypatch):
    _setup(monkeypatch, tier="autonomous", flag=True, action="prd")
    assert enforce_lib.apply_post_judge("T-1", V(9)) == "park"


def test_autonomous_below_bar_revises(monkeypatch):
    s = _setup(monkeypatch, tier="autonomous", flag=True)
    assert enforce_lib.apply_post_judge("T-1", V(4)) == "revise"
    assert s["revised"] == ["T-1"]


def test_no_score_parks(monkeypatch):
    _setup(monkeypatch, tier="autonomous", flag=True)
    assert enforce_lib.apply_post_judge("T-1", {"score": None, "why": ""}) == "park"


def test_legacy_verdict_revises_with_why(monkeypatch):
    s = _setup(monkeypatch, tier="supervised", flag=True)
    assert enforce_lib.apply_post_judge("T-1", V(4)) == "revise"
    assert s["fixes"] == [["because"]]


# ── v2 verdict contract: outcome / fixes / question ─────────────────────────

def test_revise_outcome_sends_only_the_fixes(monkeypatch):
    s = _setup(monkeypatch, tier="supervised", flag=True)
    v = C(5, "revise", fixes=["Cut section 3 to two lines."], why="Good structure, strong opening. Runs long.")
    assert enforce_lib.apply_post_judge("T-1", v) == "revise"
    assert s["fixes"] == [["Cut section 3 to two lines."]]


def test_revise_outcome_without_fixes_parks(monkeypatch):
    s = _setup(monkeypatch, tier="supervised", flag=True)
    assert enforce_lib.apply_post_judge("T-1", C(5, "revise")) == "park"
    assert s["revised"] == []


def test_ask_outcome_parks_even_with_revisions_left(monkeypatch):
    s = _setup(monkeypatch, tier="supervised", flag=True)
    v = C(3, "ask", question="Which list did you mean?")
    assert enforce_lib.apply_post_judge("T-1", v) == "park"
    assert s["revised"] == []


def test_ask_outcome_never_ships(monkeypatch):
    s = _setup(monkeypatch, tier="autonomous", flag=True)
    assert enforce_lib.apply_post_judge("T-1", C(9, "ask", question="Who is this for?")) == "park"
    assert s["shipped"] == []


def test_below_bar_pass_outcome_parks_without_rerun(monkeypatch):
    # Mediocre but not wrong: the operator decides; polish is not worth a rerun.
    s = _setup(monkeypatch, tier="supervised", flag=True)
    assert enforce_lib.apply_post_judge("T-1", C(6, "pass")) == "park"
    assert s["revised"] == []


def test_pass_outcome_above_bar_ships_when_autonomous(monkeypatch):
    s = _setup(monkeypatch, tier="autonomous", flag=True)
    assert enforce_lib.apply_post_judge("T-1", C(9, "pass")) == "shipped"
    assert s["shipped"] == ["T-1"]


def test_revise_outcome_above_bar_never_ships(monkeypatch):
    s = _setup(monkeypatch, tier="autonomous", flag=True)
    assert enforce_lib.apply_post_judge("T-1", C(8, "revise", fixes=["Fix the date."])) == "park"
    assert s["shipped"] == [] and s["revised"] == []


def test_revise_outcome_exhausted_parks(monkeypatch):
    s = _setup(monkeypatch, tier="supervised", flag=True, revs=1)
    assert enforce_lib.apply_post_judge("T-1", C(4, "revise", fixes=["x"])) == "park"
    assert s["revised"] == []


def test_shadow_never_revises_contract_verdict(monkeypatch):
    s = _setup(monkeypatch, tier="shadow", flag=True)
    assert enforce_lib.apply_post_judge("T-1", C(3, "revise", fixes=["x"])) == "park"
    assert s["revised"] == []


def test_enforcement_error_parks(monkeypatch):
    _setup(monkeypatch, tier="supervised", flag=True)
    def boom(tid):
        raise RuntimeError("disk gone")
    monkeypatch.setattr(enforce_lib, "_read_fm", boom)
    assert enforce_lib.apply_post_judge("T-1", C(3, "revise", fixes=["x"])) == "park"


def test_revision_comment_lists_only_fixes():
    one = enforce_lib.revision_comment(["Shorten to five bullets."])
    assert one.startswith("[revision]") and "Shorten to five bullets." in one
    many = enforce_lib.revision_comment(["Fix the date.", "Drop the methods section."])
    assert "1. Fix the date." in many and "2. Drop the methods section." in many


def test_trigger_revision_carries_fixes_not_why(monkeypatch):
    import types
    calls = []
    fake_task_lib = types.SimpleNamespace(
        update_task=lambda tid, changes=None, comment=None, actor=None: calls.append((changes, comment)))
    fake_dispatch = types.SimpleNamespace(respawn=lambda tid, rerun=True: object())
    monkeypatch.setitem(sys.modules, "task_lib", fake_task_lib)
    monkeypatch.setitem(sys.modules, "task_dispatch", fake_dispatch)
    enforce_lib._trigger_revision("T-1", ["Use the operator's list, not the October one."], 0)
    changes, comment = calls[0]
    assert changes["revision_count"] == 1 and changes["status"] == "open"
    assert "Use the operator's list" in comment
