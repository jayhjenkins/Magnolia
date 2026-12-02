---
description: Run phase 2 of the product package - external and internal press releases and the one-pager, from the context brief
argument-hint: [package path or slug] [what to focus on or revise]
---

# /press-release

Run the `workflow-vision-clarifier` skill (`.claude/skills/workflow-vision-clarifier/SKILL.md`) in this session. It is phase 2 of `/ship-it`; package conventions and run-mode handling are in `datasets/product/templates/README.md`.

- **Arguments:** the package (path or slug), plus anything to focus on, such as revising one release with new input.
- **Reads:** `{package}/context-brief.md`. Without a brief, suggest `/context-brief` first.
- **Writes:** `{package}/press-release-external.md`, `{package}/press-release-internal.md`, `{package}/one-pager.md`, revised in place if they exist.

$ARGUMENTS
