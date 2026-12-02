---
description: Run phase 1 of the product package - the discovery conversation and cited evidence, written to context-brief.md
argument-hint: [--topic "..."] [--from-transcript <path>] [--package <path>]
---

# /context-brief

Run the `workflow-context-brief` skill (`.claude/skills/workflow-context-brief/SKILL.md`) in this session. It is phase 1 of `/ship-it`; package location, labels and run-mode handling are in `datasets/product/templates/README.md`.

- **Arguments:** `--topic "..."`, `--from-transcript <path>`, `--package <path>` (otherwise the package is found or set up by the conventions file's rules).
- **Reads:** the topic or transcript, and whatever evidence sources the setup has.
- **Writes:** `{package}/context-brief.md`, revised in place if it exists.
- **Next:** `/prep` continues with vision and the FAQ; it keeps a brief that passes Gate 1.

$ARGUMENTS
