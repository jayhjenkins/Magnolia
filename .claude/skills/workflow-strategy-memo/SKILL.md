---
name: workflow-strategy-memo
description: Use when writing a strategy or decision memo for leadership - from a strategy session folder, a product strategy, or the task's own question and evidence - in the operator's memo structure and location
---

# Strategy Memo

A decision memo for readers who weren't in the room. Written from a strategy session folder (`datasets/strategy/sessions/{YYYY}/{MM-DD}_{topic}/`), a product strategy folder, or standalone from the task's question plus your own evidence gathering.

## Inputs

- **From a session or strategy folder:** use its `context.md`, `framework.md`, `session-log.md` and `recommendations.md` (whichever exist). Carry numbers, examples and options over faithfully; don't add claims the evidence doesn't support.
- **Standalone:** take the decision question from the task. Gather evidence yourself: meetings (`context-search`, `context-meeting-synthesis`), earlier memos and product docs (qmd `product_artifacts`, `datasets/strategy/memos/`), usage data (`context-pendo-analytics`), support and sales data (`context-databricks-analytics`).
- No one to ask: proceed on the task's framing and state assumptions in one line at the top or in the card comment. Stop and ask only when the decision question itself is unclear or a named input can't be found.
- The operator's current direction beats older memos and agent output; treat those as dated background.

## Structure

The operator's standing preference for memos to leadership: open with what we're doing, the problem, a tight executive summary and the ask, before any findings. A findings dump with no framing is not usable.

```markdown
---
title: "<title that states the answer or decision>"
date: "YYYY-MM-DD"
author: "<profile display_name>"
decision_type: "strategic|tactical|operational"
topic: "<topic>"
status: "draft|final"
stakeholders: ["..."]
context_session: "<session or strategy folder, if any>"
---

# <Title that states the answer>

## Purpose
What we're deciding or proposing and why it matters now. 1-3 sentences.

## Problem Statement
The problem requiring a decision, for a reader who knows nothing yet. 1-2 sentences, plus background only if needed.

## Executive Summary
3-4 numbered points that carry the argument, then **The ask:** the decision or support needed, from whom, by when.

## Key Evidence & Analysis
Findings, each under a one-line claim heading. Brief note on how we looked where it affects trust in the findings.

## Options Considered
Each option: what it is, pros, cons, expected impact (quantified where the evidence allows).

## Recommendation
What we should do and why, with confidence and what would change it.

## Implementation Considerations
Dependencies, decision points, high-level phasing. Not a project plan.

## Risk Management
Key risks, likelihood/impact, mitigation.

## Sources & Citations
One line per source: meetings by date, title and attendees; documents; queries.
```

Include topic-specific sections only when they bear on the decision: economic impact (pricing, investment), customer scenarios (user-facing), competitive implications (positioning), technical requirements (platform). Drop sections that would be empty (e.g. Options for a memo that explains rather than decides). Keep it concise: every section earns its place.

Before finishing, run the `quality-citation-compliance` check: every claim traceable, nothing invented, quotes verbatim and correctly attributed, no `(source needed)` left.

## Output

`datasets/strategy/memos/{YYYY}/{MM-DD}_{decision-slug}.md`. Iterating edits that file in place. When the operator asks for the memo as a presented page, follow `context-html-artifact` and `profile/voice/html.md` instead.
