# /strategy:memo

Use the **workflow-strategy-memo** skill (`.claude/skills/workflow-strategy-memo/SKILL.md`). It holds the memo structure and output path.

Arguments (all optional):
- none: use the most recent folder in `datasets/strategy/sessions/{YYYY}/`.
- `--session="<session folder>"`: write from that session.
- `--standalone --topic="..."`: no session; gather evidence and write directly.
- `--title="..."`, `--stakeholders="..."`: override those frontmatter fields.
