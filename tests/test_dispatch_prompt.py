"""Dispatch prompt assembly: the task, rerun feedback, output path and lifecycle
are injected by code; worker bodies are templates over a few placeholders."""
import os
import re

import pytest

import task_dispatch as td
import task_lib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REWRITTEN = ["_default", "researcher", "product-analyst", "message-writer",
             "ticket-creator", "scheduler"]


@pytest.fixture(autouse=True)
def _quiet(monkeypatch):
    monkeypatch.setattr(td, "log", lambda *a, **k: None)


def _worker(name):
    fm, _ = td._parse_worker_frontmatter(os.path.join(ROOT, "scripts", "workers", f"{name}.md"))
    return fm


def test_house_style_file_is_plain_and_loads():
    text = td.load_house_style()
    assert text.startswith("# House style")
    assert "{" not in text  # no template variables: the judge reads it too


@pytest.mark.parametrize("name", REWRITTEN)
def test_rewritten_workers_render_without_leftover_placeholders(tasks_root, name):
    tid, _ = task_lib.create_task("Summarize the review", queue="agent",
                                  description="Give me something quick to read.")
    prompt = td.build_prompt_for_worker(tid, _worker(name))
    assert not re.search(r"\{(task_id|skills_catalog|rerun_block|house_style|assignment)\}", prompt)
    assert "# House style" in prompt
    assert f"## Your assignment: {tid}" in prompt
    assert "Give me something quick to read." in prompt
    assert f"agent:ask {tid}" in prompt
    assert "agent:start" not in prompt          # dispatch marks the task running
    assert "Read CLAUDE.md" not in prompt       # auto-loaded by the session


def test_card_workers_complete_without_output_and_file_workers_get_a_path(tasks_root):
    tid, _ = task_lib.create_task("Ping the team", queue="agent")
    card = td.build_prompt_for_worker(tid, _worker("message-writer"))
    assert f"agent:complete {tid}` (no `--output`" in card
    assert "agent-output/" not in card
    doc = td.build_prompt_for_worker(tid, _worker("researcher"))
    assert f"agent:complete {tid} --output" in doc
    assert re.search(r"datasets/product/agent-output/\d{4}-\d{2}-\d{2}_<slug>\.md", doc)
    assert "misrouted" in doc and "misrouted" not in card


def test_cadence_note_only_when_task_references_programs(tasks_root):
    plain, _ = task_lib.create_task("Draft a memo", queue="agent")
    prog, _ = task_lib.create_task("Update PROG-0078 intent", queue="agent")
    w = _worker("_default")
    assert "program:create" not in td.build_prompt_for_worker(plain, w)
    assert "program:create" in td.build_prompt_for_worker(prog, w)


def test_rerun_injects_fixes_and_human_comment_not_judge_why(tasks_root):
    tid, _ = task_lib.create_task("Short list", queue="agent")
    task_lib.update_task(tid, changes={"agent_status": "complete",
                                       "agent_output": "datasets/product/agent-output/2026-11-30_x.md"},
                         comment="Agent work complete. Output: datasets/product/agent-output/2026-11-30_x.md Awaiting human review.",
                         actor="agent")
    task_lib.update_task(tid, changes={"judge_why": "SECRET-WHY lovely format",
                                       "judge_fixes": ["Cut to 15 items", "Name the source list"]},
                         comment="Judge scored: 6/10 — SECRET-WHY lovely format", actor="judge")
    task_lib.update_task(tid, comment="Use my October list, not the roadmap doc", actor="human")
    task_lib.update_task(tid, changes={"agent_status": "", "agent_output": ""},
                         comment="Task reset for agent rerun.", actor="human")
    prompt = td.build_prompt_for_worker(tid, _worker("researcher"), rerun=True)
    assert "### This is a rerun" in prompt
    assert "Use my October list" in prompt
    assert "1. Cut to 15 items" in prompt and "2. Name the source list" in prompt
    assert "SECRET-WHY" not in prompt
    assert "Judge scored: 6/10" in prompt
    # agent_output was reset; the previous path is recovered from the log
    assert "Revise `datasets/product/agent-output/2026-11-30_x.md` in place" in prompt
    assert prompt.count("### This is a rerun") == 1


def test_rerun_falls_back_to_revision_comment(tasks_root):
    tid, _ = task_lib.create_task("Short list", queue="agent")
    task_lib.update_task(tid, comment="Agent work complete. Awaiting human review.", actor="agent")
    task_lib.update_task(tid, comment="[revision] 1. Trim the intro", actor="judge")
    block = td.build_rerun_block(task_lib.read_task(tid)["frontmatter"],
                                 task_lib.parse_activity_log(task_lib.read_task(tid)["body"]),
                                 None)
    assert "1. Trim the intro" in block


def test_legacy_rerun_block_placeholder_still_filled(tasks_root):
    tid, _ = task_lib.create_task("x", queue="agent")
    w = {"name": "legacy", "prompt_body": "Task {task_id}.\n{rerun_block}Rules.", "skills": []}
    assert td.build_prompt_for_worker(tid, w) == f"Task {tid}.\nRules."
    assert "### This is a rerun" in td.build_prompt_for_worker(tid, w, rerun=True)


def test_empty_body_uses_fallback_template(tasks_root):
    tid, _ = task_lib.create_task("x", queue="agent")
    prompt = td.build_prompt_for_worker(tid, {"name": "empty", "prompt_body": "", "skills": []})
    assert f"## Your assignment: {tid}" in prompt


def test_source_meeting_resolves_moved_transcript(tmp_path, monkeypatch):
    target = tmp_path / "datasets" / "meetings" / "product" / "2026-11"
    target.mkdir(parents=True)
    (target / "2026-11-30_12-54_Retro.txt").write_text("hi")
    monkeypatch.setattr(td, "PM_OS_DIR", str(tmp_path))
    monkeypatch.setattr(td.profile_lib, "transcript_config",
                        lambda root=None: {"target": "datasets/meetings/"})
    # stale location (pre-classifier) still resolves by basename
    got = td.resolve_source_meeting("datasets/meetings/2026-11-30_12-54_Retro.txt", root=str(tmp_path))
    assert got == "datasets/meetings/product/2026-11/2026-11-30_12-54_Retro.txt"
    # target-relative form
    assert td.resolve_source_meeting("product/2026-11/2026-11-30_12-54_Retro.txt",
                                     root=str(tmp_path)) == got
    assert td.resolve_source_meeting("nope.txt", root=str(tmp_path)) is None


def test_minutes_label():
    assert td._minutes(600) == "10 minutes"
    assert td._minutes(3600) == "60 minutes"
    assert td._minutes(60) == "1 minute"


def test_empty_skill_list_means_no_catalog_and_no_lead_in(tasks_root):
    """skills: [] shows the worker no skills: no catalog, and not the sentence
    that would introduce one."""
    assert td.build_skills_catalog_filtered([]) == ""
    tid, _ = task_lib.create_task("Ping the team", queue="agent")
    w = dict(_worker("_default"), skills=[])
    prompt = td.build_prompt_for_worker(tid, w)
    assert "- **" not in prompt.split("# House style")[0]
    assert "These are available" not in prompt
    assert "{skills_catalog}" not in prompt and "\n\n\n" not in prompt
    heading = {"name": "h", "skills": [],
               "prompt_body": "Intro.\n\n## Available Skills\n\n{skills_catalog}\n\n## Next\n\n{assignment}"}
    out = td.build_prompt_for_worker(tid, heading)
    assert "Available Skills" not in out and out.startswith("Intro.\n\n## Next\n\n")


def test_declared_skills_render_only_those(tasks_root):
    tid, _ = task_lib.create_task("Ping the team", queue="agent")
    prompt = td.build_prompt_for_worker(tid, dict(_worker("_default"), skills=["context-search"]))
    lines = [l for l in prompt.splitlines() if l.startswith("- **")]
    assert len(lines) == 1 and lines[0].startswith("- **context-search**")
    assert "These are available" in prompt


def test_unresolved_skills_warn_and_never_widen_to_full_catalog(monkeypatch):
    logged = []
    monkeypatch.setattr(td, "log", lambda msg, **k: logged.append(msg))
    assert td.build_skills_catalog_filtered(["no-such-skill"]) == ""
    assert any("no-such-skill" in m for m in logged)
    mixed = td.build_skills_catalog_filtered(["no-such-skill", "context-search"])
    assert mixed.startswith("- **context-search**") and "\n" not in mixed


def test_dispatch_never_inherits_stdin():
    """A rerun spawned from a worker's shell can inherit a socket as stdin, and
    `script` then exits at once (tcgetattr on a socket). Both spawn sites must
    pass stdin=DEVNULL."""
    import inspect
    import task_dispatch
    assert "stdin=subprocess.DEVNULL" in inspect.getsource(task_dispatch.dispatch_task)
    assert "stdin=subprocess.DEVNULL" in inspect.getsource(task_dispatch.respawn)
