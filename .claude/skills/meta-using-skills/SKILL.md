---
name: meta-using-skills
description: Use when unsure whether a skill applies to the task at hand - explains what this repo's skills hold and when to open one
---

# Using Skills

The skills in `.claude/skills/` hold what you can't know on your own: this operator's conventions and formats, file locations and data contracts (draft blocks, frontmatter, profile keys), and the team's named processes.

- Open a skill when the task touches its area (Jira issues, meeting transcripts, Pendo queries, PRDs, a product package) or when the task or command names it. Its `description` says when it applies.
- A named team process (for example `/ship-it` or `/prep`) is followed faithfully: its phases, outputs and file locations are the contract other steps and people rely on.
- Otherwise skills are reference, not ritual. Use your judgement on method, take the specifics (paths, formats, field names, preferences) from the skill, and skip parts that don't fit the task.
- Where a skill and the operator's current instruction disagree, the instruction wins; mention the conflict.
- Identity and team values come from `profile/` via `scripts/profile_lib.py`, never from a skill.
