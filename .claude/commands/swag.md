---
description: Build a product package's business case - which value lever applies (retention, expansion, cost to serve), what decision it informs, labelled assumptions and sensitivity
argument-hint: [package path or slug] [what to focus on or change]
---

# /swag

Run the `workflow-swag-modeler` skill (`.claude/skills/workflow-swag-modeler/SKILL.md`). In `/ship-it` it is phase 7 and runs only for Enable launches; this command runs it on request for a launch of any size. Package conventions and run-mode handling are in `datasets/product/templates/README.md`.

- **Arguments:** the package (path or slug), plus any focus, such as changing one assumption and rerunning the sensitivity.
- **Reads:** the PRD, context brief, press releases and red-team report if present.
- **Writes:** `{package}/business-case-swag.md`, revised in place if it exists.

$ARGUMENTS
