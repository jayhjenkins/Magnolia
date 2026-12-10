---
description: List the Word Online links for a product package's documents that already have a Word copy (read-only; never creates or syncs Word docs)
argument-hint: [package path or slug]
---

# /publish-package

Run the `workflow-publish-package` skill (`.claude/skills/workflow-publish-package/SKILL.md`) for the package given as a path or slug (for example `dynamic-forms` or `datasets/product/packages/2026/dynamic-forms/`).

It runs the read-only lookup `python3 scripts/doc_sync.py urls <package> --json` and lists which documents have a Word copy and which do not. It never creates or syncs a Word doc: that happens only from the board's markdown editor 3-dot menu (**Publish to Word** / **Sync with Word**).

This is about Word only. To publish the package to the team's Notion hub, use `/publish-notion`.

$ARGUMENTS
