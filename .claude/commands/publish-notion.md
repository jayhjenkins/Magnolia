---
description: Publish a product package to the team's Notion hub (phase 9 of /ship-it) - creates or updates the PRD and supporting pages, then records what was published in the package
argument-hint: [package path or slug]
---

# /publish-notion

Run the `workflow-notion-publish` skill (`.claude/skills/workflow-notion-publish/SKILL.md`) for the package given as a path or slug (for example `dynamic-forms` or `datasets/product/packages/2026/dynamic-forms/`). A bare slug is looked up under `datasets/product/packages/*/`; if more than one package could be meant, ask the PM.

This needs the PM: the skill asks one plain-language confirm before it writes anything to Notion. If it is dispatched from a task, raise it on the task (`./scripts/task.sh agent:ask <TASK-ID> "..."`) and stop.

For the Word links of a package's documents, use `/publish-package` instead.

$ARGUMENTS
