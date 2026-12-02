---
description: Run phase 3a of the product package - the living FAQ of questions customer-facing colleagues and customers will really ask
argument-hint: [package path or slug] [what to focus on]
---

# /devils-advocate

Run the `workflow-devils-advocate` skill (`.claude/skills/workflow-devils-advocate/SKILL.md`). It is phase 3a of `/ship-it`; package conventions and run-mode handling are in `datasets/product/templates/README.md`. Run on its own, this session handles the skill's Questions for PM: ask them when interactive, or leave them UNANSWERED with a proposed answer in the background.

- **Arguments:** the package (path or slug), plus any focus, such as one audience or a refresh after upstream changes.
- **Reads:** the context brief, both press releases and the one-pager.
- **Writes:** `{package}/living-faq.md`, revised in place if it exists. To add or answer a single entry, use `/update-faq`.

$ARGUMENTS
