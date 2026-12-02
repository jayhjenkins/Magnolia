---
description: Add, answer or edit one entry in a product package's living FAQ
argument-hint: [package path or slug] [the question, answer or change]
---

# /update-faq

Make one change to `{package}/living-faq.md`: add a question, answer an existing one, edit an entry, or add an open question for the PM. Use the `workflow-devils-advocate` skill (`.claude/skills/workflow-devils-advocate/SKILL.md`) for its in-place edit rules and its judgment on what belongs in the FAQ, narrowed to this one change. The template (`datasets/product/templates/living-faq.md`) owns the structure, the audience tags and the length guidance; IDs and status values are in `datasets/product/templates/README.md`.

1. Find the package from the argument; if it is ambiguous, list the candidates and ask. Without a FAQ, suggest `/devils-advocate` or `/prep`.
2. Take the change from the argument, or ask for what is missing: the question, its tag, and a short answer; or the ID and the new answer.
3. Write it in place. New questions get the next unused ID; answering an `OPEN-n` sets it ANSWERED. Keep the FAQ to questions customer-facing colleagues and customers would ask: engineering questions belong in the tech spec, misuse and harm in the red-team report. If the FAQ is already at its soft ceiling of about 20 questions, suggest which question the new one could replace.
4. If the package has a PRD and the change answers an `OPEN-n` it carries as an open question, close that question in the PRD too, and add a PRD changelog line.
5. Add one FAQ changelog line.

In a background run, take every detail from the task; if the package or entry is unclear, raise it with `./scripts/task.sh agent:ask <TASK-ID> "..."` and stop.

$ARGUMENTS
