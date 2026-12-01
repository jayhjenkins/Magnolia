"""The v2 judge verdict: outcome / fixes / question, house style in the prompt,
and a rubric version that tells old and new scores apart."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import judge


# ── parse_verdict ────────────────────────────────────────────────────────────

def test_parse_contract_revise():
    raw = ('{"score": 5, "dimensions": {"premise": 8, "accuracy": 7, "fit": 4, "clarity": 6}, '
           '"outcome": "revise", "fixes": ["Cut to one page.", "  "], "question": "ignored", '
           '"why": "Runs long for a quick read."}')
    v = judge.parse_verdict(raw, "document")
    assert v["score"] == 5
    assert v["dimensions"] == {"premise": 8, "accuracy": 7, "fit": 4, "clarity": 6}
    assert v["outcome"] == "revise"
    assert v["fixes"] == ["Cut to one page."]
    assert v["question"] == ""  # a question only travels with outcome "ask"


def test_parse_contract_ask_keeps_question_drops_fixes():
    raw = ('{"score": 3, "dimensions": {}, "outcome": "ask", "fixes": ["guess harder"], '
           '"question": "Which list did you mean? Paste it in.", "why": "The named list was not found."}')
    v = judge.parse_verdict(raw, "document")
    assert v["outcome"] == "ask"
    assert v["question"].startswith("Which list")
    assert v["fixes"] == []


def test_parse_contract_pass_has_no_fixes():
    raw = '{"score": 8, "outcome": "pass", "fixes": ["polish the intro"], "why": "Fine."}'
    v = judge.parse_verdict(raw, "document")
    assert v["outcome"] == "pass" and v["fixes"] == []


def test_parse_outcome_aliases():
    assert judge.parse_verdict('{"score": 3, "outcome": "ask_operator", "question": "q"}', "document")["outcome"] == "ask"
    assert judge.parse_verdict('{"score": 3, "outcome": "Needs input", "question": "q"}', "document")["outcome"] == "ask"


def test_parse_legacy_verdict_has_no_outcome():
    v = judge.parse_verdict('{"score": 6, "why": "old rubric"}', "document")
    assert v["outcome"] is None and v["fixes"] == [] and v["question"] == ""


def test_parse_fixes_as_string_and_capped():
    v = judge.parse_verdict('{"score": 4, "outcome": "revise", "fixes": "Fix the date."}', "document")
    assert v["fixes"] == ["Fix the date."]
    many = ", ".join(f'"f{i}"' for i in range(9))
    v = judge.parse_verdict('{"score": 4, "outcome": "revise", "fixes": [' + many + ']}', "document")
    assert len(v["fixes"]) == judge.MAX_FIXES


def test_parse_unscored_is_none():
    assert judge.parse_verdict('{"outcome": "pass"}', "document") is None


# ── rubric ───────────────────────────────────────────────────────────────────

def test_document_dimensions_follow_the_ask_not_fixed_evidence_format():
    assert judge.DIMENSIONS_BY_KIND["document"] == ["premise", "accuracy", "fit", "clarity"]


def test_every_rubric_carries_the_verdict_contract():
    for kind, (_, text) in judge.RUBRICS.items():
        assert '"outcome"' in text and '"fixes"' in text and '"question"' in text, kind
        for dim in judge.DIMENSIONS_BY_KIND[kind]:
            assert f'"{dim}"' in text, (kind, dim)


def test_inline_rubric_version_is_labelled(monkeypatch):
    import builtins
    real_import = builtins.__import__

    def no_langfuse(name, *a, **k):
        if name == "langfuse_client":
            raise ImportError("not configured")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", no_langfuse)
    _, version = judge.fetch_rubric("document")
    assert version == f"inline:document:{judge.RUBRIC_VERSION}"
    assert version != "inline:document"  # distinguishable from v1 scores


# ── house style ──────────────────────────────────────────────────────────────

def test_load_house_style_absent_is_none(tmp_path):
    assert judge.load_house_style(str(tmp_path / "missing.md")) is None


def test_load_house_style_empty_is_none(tmp_path):
    p = tmp_path / "house-style.md"
    p.write_text("   \n", encoding="utf-8")
    assert judge.load_house_style(str(p)) is None


def test_load_house_style_reads_file(tmp_path):
    p = tmp_path / "house-style.md"
    p.write_text("Lead with the answer.\n", encoding="utf-8")
    assert judge.load_house_style(str(p)) == "Lead with the answer."


def _prompt(kind, house_style):
    return judge.build_prompt(kind, "RUBRIC", {"title": "T"}, "do the thing", "OUTPUT", "",
                              house_style=house_style)


def test_build_prompt_includes_house_style_for_documents():
    p = _prompt("document", "Lead with the answer.")
    assert "HOUSE STYLE" in p and "Lead with the answer." in p
    assert p.index("HOUSE STYLE") < p.index("OUTPUT DOCUMENT")


def test_build_prompt_without_house_style_degrades():
    p = _prompt("document", None)
    assert "HOUSE STYLE" not in p and "OUTPUT" in p


def test_build_prompt_meeting_skips_house_style():
    assert "HOUSE STYLE" not in _prompt("meeting", "Lead with the answer.")


# ── write-back ───────────────────────────────────────────────────────────────

def test_write_back_keeps_consumer_fields_and_adds_outcome(monkeypatch):
    seen = {}
    monkeypatch.setattr(judge.task_lib, "update_task",
                        lambda tid, changes=None, comment=None, actor=None: seen.update(changes=changes, comment=comment))
    v = {"score": 4, "dimensions": {"premise": 3}, "why": "Built on a guessed list.",
         "outcome": "ask", "fixes": [], "question": "Which list did you mean?"}
    assert judge.write_back("T-1", v, "inline:document:v2", "document") is True
    ch = seen["changes"]
    for key in ("judge_score", "judge_why", "judge_dimensions", "judge_kind",
                "judge_rubric_version", "judge_scored_at"):
        assert key in ch
    assert ch["judge_outcome"] == "ask" and ch["judge_question"] == "Which list did you mean?"
    assert ch["judge_fixes"] == []
    assert seen["comment"].startswith("Judge scored: 4/10 (ask)")
    assert "Question for the operator: Which list did you mean?" in seen["comment"]


def test_judge_comment_lists_fixes_on_revise():
    c = judge.judge_comment({"score": 5, "why": "Runs long.", "outcome": "revise",
                             "fixes": ["Cut to one page.", "Drop the methods section."]})
    assert "(1) Cut to one page." in c and "(2) Drop the methods section." in c


def test_judge_comment_legacy_verdict():
    assert judge.judge_comment({"score": 7, "why": "ok"}) == "Judge scored: 7/10 — ok"
