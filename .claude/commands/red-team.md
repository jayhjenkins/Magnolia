---
description: Run phase 6 of the product package - an adversarial review of the PRD with findings checked against product facts, then a heat check on which fixes to apply
argument-hint: [package path or slug] [what to focus on]
---

# /red-team

Run the `workflow-red-team-reviewer` skill (`.claude/skills/workflow-red-team-reviewer/SKILL.md`). It is phase 6 of `/ship-it`; package conventions, run-mode handling and the heat check are in `datasets/product/templates/README.md`.

- **Arguments:** the package (path or slug), plus any focus, such as one job to be done or cross-document consistency.
- **Reads:** the whole package and the product's source code.
- **Writes:** `{package}/red-team-report.md` only.
- **Then, in this session:** decide each finding with the heat check, apply the fixes that pass to the PRD in place, and ask the PM about critical findings (in the background, apply them marked *(proposed)* and park them). Log applied and not-applied findings in `run-decisions.md` and add one PRD changelog line.

$ARGUMENTS
