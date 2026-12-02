---
description: Run phase 5 of the product package - a few strong expansion proposals for the PRD, each with evidence and a user outcome, for the PM to accept or reject
argument-hint: [package path or slug] [what to focus on]
---

# /expand

Run the `workflow-ambition-expander` skill (`.claude/skills/workflow-ambition-expander/SKILL.md`). It is phase 5 of `/ship-it`; package conventions and run-mode handling are in `datasets/product/templates/README.md`.

- **Arguments:** the package (path or slug), plus any focus, such as alternatives for one capability.
- **Reads:** the PRD, context brief, press releases and living FAQ. Without a PRD, suggest `/create-prd` first.
- **Writes:** `{package}/expansion-proposals.md`.
- **Then:** the PM decides each proposal in its Decision column (interactive). Accepted ones are folded into the PRD as new requirements placed in a milestone, with one changelog line. In the background, decisions stay Proposed and are parked in `run-decisions.md`.

$ARGUMENTS
