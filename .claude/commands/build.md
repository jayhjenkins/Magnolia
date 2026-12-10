---
description: Run phases 4-9 of the product package (PRD with metrics, expansion, red team, business case for Heavy launches, Jira draft, publish to Notion) on an existing package
argument-hint: [--package <path>] [--skip-expand] [--skip-swag] [--skip-jira] [--skip-publish]
---

# /build

Run phases 4-9 of `/ship-it` (PRD, Expansion, Red team, Business case, Jira draft, Publish to Notion) exactly as `.claude/commands/ship-it.md` describes them: same setup, gates, run-mode handling and `run-decisions.md`. Arguments are ship-it's `--package`, `--skip-expand`, `--skip-swag`, `--skip-jira` and `--skip-publish`.

It needs an existing package whose context brief passes Gate 1; without one, suggest `/prep` or `/ship-it` and stop (in the background, raise it on the task with `agent:ask`). If more than one package could be meant, ask the PM; in the background, use the one the task names, or raise it on the task and stop. If other phase 1-3 files are missing, say which; the PRD is still written from what exists, with the gaps marked.

$ARGUMENTS
