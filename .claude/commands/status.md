---
description: Show where each product package stands - which manifest files exist, what is incomplete, what the PM still has to decide, and the next command to run
argument-hint: [package path or slug]
---

# /status

Report the state of one product package (from the argument) or, with no argument, every package under `datasets/product/packages/*/`, newest first. Read-only.

For each package, check the files in the manifest in `datasets/product/templates/README.md`, in phase order, and mark each one:

- **done:** exists and has no TBD gaps that matter
- **gaps:** exists, with TBD sections or unanswered items (say how many)
- **missing:** not written yet
- **not needed:** a file the manifest makes conditional (`metrics_{slug}.md` and `business-case-swag.md` outside Heavy launches)
- **published / not published:** `notion-publish.md`; when it exists, show its last published date, otherwise "not published" (publish with `/publish-notion`)

Also list launch-monitor files if present (`rollout-monitor_{slug}.json`/`.html`, `adoption-scorecard_{slug}.json`/`.html`) and any file in the folder that the manifest does not name (often left from an older run) as "not in the manifest".

Then report what is waiting on the PM:

- the PRD's status line, launch size and whether Milestone 1 is set
- `run-decisions.md` Decide First rows still Parked
- FAQ Open Questions for PM still UNANSWERED, and the PRD's open questions
- expansion proposals still Proposed
- critical red-team findings not yet applied or rejected

End with one suggested next step: `/ship-it` or `/prep` when phase 1-3 files are missing, `/build` when the PRD or later phases are missing, `/ship-it --resume {package}` when decisions are parked or the Jira draft has not been made, `/update-package` when new input has arrived, or a single-phase command for one gap.

Keep the output short: one block per package, one line per file.

$ARGUMENTS
