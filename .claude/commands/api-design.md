---
description: Agent work for a product package - draft the fleet skills an AI agent would run, and/or write the PRD's agent coverage, jobs to be done and "Agent can..." requirements
argument-hint: [package path or slug] [drafts | prd | both]
---

# /api-design

Run the `workflow-agentic-api-designer` skill (`.claude/skills/workflow-agentic-api-designer/SKILL.md`). It defines what an AI agent must be able to do with the feature, as capabilities, never API shapes, endpoints or schemas; engineering owns those. Package conventions and run-mode handling are in `datasets/product/templates/README.md`.

It has two outputs; the argument picks one, and the default is whichever the package lacks:

- **drafts:** `{package}/fleet-skill-drafts.md`, the pre-build draft skills (phase 3b of `/ship-it`). Reads the context brief, press releases and one-pager, and the PRD's requirement IDs if it exists.
- **prd:** the Agent coverage table, the jobs to be done design and engineering build from (each a person's job with its agent version), and "Agent can [verb] [object] to [outcome]" requirements inside `{package}/PRD_{slug}.md`, edited in place (normally done in phase 4 by the PRD skill).

$ARGUMENTS
