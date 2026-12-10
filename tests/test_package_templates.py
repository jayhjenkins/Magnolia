"""Guards for the product-package templates and the skills/commands that use them.

These are cheap text checks that catch drift the pipeline has suffered before:
a removed section creeping back, a manifest naming a template that is gone,
a retired artifact still referenced, or old vocabulary surviving an edit.
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES = os.path.join(ROOT, "datasets", "product", "templates")
SKILLS = os.path.join(ROOT, ".claude", "skills")
COMMANDS = os.path.join(ROOT, ".claude", "commands")
CONVENTIONS = os.path.join(TEMPLATES, "README.md")
PRD_TEMPLATE = os.path.join(TEMPLATES, "prd-template.md")


def _text_files(*dirs):
    for d in dirs:
        for dirpath, _dirs, files in os.walk(d):
            for name in files:
                if name.endswith((".md", ".yaml", ".yml", ".txt", ".json")):
                    path = os.path.join(dirpath, name)
                    with open(path, encoding="utf-8", errors="replace") as f:
                        yield os.path.relpath(path, ROOT), f.read()


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def test_key_resources_section_never_returns():
    offenders = [rel for rel, text in _text_files(TEMPLATES, SKILLS, COMMANDS)
                 if re.search(r"key\s+resources", text, re.IGNORECASE)]
    assert not offenders, (
        "The 'Key Resources' section was removed from product packages on purpose "
        "and must not come back. Remove it from: " + ", ".join(sorted(offenders)))


def test_every_manifest_template_exists():
    # Manifest rows look like: | `file.md` | `template.md` | phase | readers |
    rows = re.findall(r"^\|\s*`[^`]+`\s*\|\s*`([^`]+\.md)`\s*\|", _read(CONVENTIONS), re.MULTILINE)
    assert rows, "No manifest rows found in templates/README.md"
    missing = [t for t in rows if not os.path.isfile(os.path.join(TEMPLATES, t))]
    assert not missing, "Templates named in the README manifest are missing: " + ", ".join(missing)


def test_retired_ai_agent_scenarios_not_referenced():
    offenders = sorted(rel for rel, text in _text_files(TEMPLATES, SKILLS, COMMANDS)
                       if "ai-agent-scenarios" in text)
    assert not offenders, (
        "ai-agent-scenarios.md was retired (agent scenarios live in the PRD); "
        "still referenced in: " + ", ".join(offenders))


def test_prd_template_headings():
    headings = [h.strip() for h in re.findall(r"^#{1,6} .*$", _read(PRD_TEMPLATE), re.MULTILINE)]
    assert "## Metrics and Learning Agenda" in headings, (
        "PRD template must keep the exact heading '## Metrics and Learning Agenda'; other skills look for it")
    assert any(h.startswith("## Milestones") for h in headings), "PRD template needs a '## Milestones' section"
    timeline = [h for h in headings if re.search(r"\btimeline\b", h, re.IGNORECASE)]
    assert not timeline, "PRD template must not have a Timeline section (milestone order replaces it): " + ", ".join(timeline)


def test_no_tier_vocabulary_in_templates():
    offenders = sorted(rel for rel, text in _text_files(TEMPLATES)
                       if re.search(r"\bTier [123]\b", text))
    assert not offenders, (
        "Launch size is Light / Medium / Heavy; 'Tier 1/2/3' must not appear in templates: "
        + ", ".join(offenders))


def test_no_retired_launch_size_names_in_templates():
    offenders = sorted(rel for rel, text in _text_files(TEMPLATES)
                       if re.search(r"\b(Notify|Show|Enable)\b\s*(/|,|launch|-size)", text))
    assert not offenders, (
        "Launch size is Light / Medium / Heavy; the retired names Notify / Show / Enable "
        "must not appear in templates: " + ", ".join(offenders))


def test_notion_publish_wired_in():
    conventions = _read(CONVENTIONS)
    assert re.search(r"^\|\s*`notion-publish\.md`\s*\|\s*`notion-publish\.md`\s*\|", conventions, re.MULTILINE), (
        "templates/README.md manifest must list notion-publish.md (written in phase 9)")
    assert os.path.isfile(os.path.join(SKILLS, "workflow-notion-publish", "SKILL.md"))
    assert "workflow-notion-publish" in _read(os.path.join(COMMANDS, "ship-it.md")), (
        "ship-it.md phase 9 must point at the workflow-notion-publish skill")
