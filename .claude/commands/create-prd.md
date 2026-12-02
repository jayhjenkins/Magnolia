---
description: Write or revise a product package's PRD (phase 4 of /ship-it) - requirements, thin milestones, use cases with agent coverage and jobs to be done, metrics and measurement requirements, launch size
argument-hint: [package path or slug, or a topic] [section or change to focus on]
---

# /create-prd

Run the `workflow-prd-creation` skill (`.claude/skills/workflow-prd-creation/SKILL.md`) in this session; it self-reviews with `quality-prd-validation`. Package conventions and run-mode handling are in `datasets/product/templates/README.md`.

- **Arguments:** the package (path or slug) or a topic, plus any section or change to focus on.
- **Reads:** everything upstream in the package (context brief, press releases, one-pager, living FAQ, fleet skill drafts), the product's source code and the analytics tool. Missing upstream files are fine: the PRD is written from what exists and marks the gaps TBD.
- **Writes:** `{package}/PRD_{slug}.md`, revised in place if it exists, and `metrics_{slug}.md` for an Enable launch or on request.

To fold new input into a PRD that already exists, `/update-package` is usually the better fit. To run the rest of the pipeline after the PRD, use `/build`.

$ARGUMENTS
