---
description: Run phases 1-3 of the product package (context brief, press releases and one-pager, living FAQ and fleet skill drafts), then stop for review
argument-hint: [--topic "..."] [--from-transcript <path>] [--package <path>]
---

# /prep

Run phases 1-3 of `/ship-it` (Discovery, Vision, FAQ and agent work) exactly as `.claude/commands/ship-it.md` describes them: same setup, gates, run-mode handling and `run-decisions.md`. Arguments are ship-it's `--topic`, `--from-transcript` and `--package`. An existing context brief that passes Gate 1 is kept, so discovery is not redone.

Stop after phase 3. Interactive: list the files written and the open questions, and suggest `/build` when the PM is happy with them. Background: finish on the task card as ship-it describes, with `--output "{package}/context-brief.md"`.

$ARGUMENTS
