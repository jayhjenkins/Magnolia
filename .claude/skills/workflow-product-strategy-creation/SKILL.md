---
name: workflow-product-strategy-creation
description: Use when creating a full product strategy document for a product or area - assembles evidence from meetings, usage and support data, fills the operator's product-strategy template, validates it with quality-product-strategy-validation, and writes it to the strategies folder
---

# Product Strategy Creation

A full product strategy for a product or area (assessment plus strategy), written into the team's fillable template. For a single decision, use `workflow-strategy-memo` instead.

## Template and output

- Template: `datasets/product/templates/product-strategy-fillable.md`. Section 0 Executive Summary; Part 1 Assessment (1.1 Problem with primary user C1 and secondary user C2, company framing, evidence and severity; 1.2 Market and Why Now; 1.3 Competitive; 1.4 Synthesis, SWOT and Lead/Match/Avoid posture; 1.5 Current experience); Part 2 Strategy (2.1 Vision, mission, non-goals, tradeoffs; 2.2 Future experience; 2.3 Themed user stories; 2.4 Investment areas, 3-5; 2.5 Differentiation; 2.6 North Star, leading indicators, outcomes, guardrails; 2.7 Themed roadmap; 2.8 Risks and dependencies; 2.9 Decisions, 30/60/90, asks); Changelog. Keep its section numbering so strategies stay comparable.
- Folder: `datasets/product/strategies/{YYYY}/strategy_{slug}/`
  - `strategy_{slug}.md`: the strategy.
  - `context.md`: the assembled evidence.
  - `validation.md`: the 8-point rubric result.
  - `progress.md`: what was done, assumptions, open items and pending data.
  - `status.json`: `{"status", "mode", "started", "completed", "validation", "strategy_status", "task", "pending_data": [...]}`.
- Status is **Draft** until all eight rubric criteria pass; then **Final**. Add a Changelog row for each revision. Iterating edits these files in place.

## Building it

1. **Scope.** Product or area, time horizon, audience. Take them from the task; if absent, choose sensible values and state them in `progress.md`.
2. **Evidence into `context.md`.** Meetings over a window that fits the horizon (`context-search`, `context-meeting-synthesis`, keeping customer and internal voices separate); existing strategies, PRDs and memos (qmd `product_artifacts`, `datasets/strategy/memos/`); usage, adoption, session-replay friction and Listen feedback (`context-pendo-analytics`); support volume and sales-call themes (`context-databricks-analytics`); market and competitor context from the web where the task needs it.
3. **Fill the template** from the evidence. Synthesis (1.4) draws conclusions rather than repeating 1.1-1.3. Metrics (2.6): see `metric-north-star-alignment`; give formulas and baselines from real data or mark them TBD.
4. **Validate** with `quality-product-strategy-validation`; write `validation.md`; set Draft/Final.
5. Offer (or, if the task asks, write) a memo via `workflow-strategy-memo`.

## Missing information

Never fabricate. A section without evidence is marked `TBD: <what's needed>` and listed in `progress.md` and `status.json` `pending_data`. With the operator present, ask about gaps that would change the strategy's direction (the core problem, the bets); otherwise proceed on stated assumptions.

## Principles the template encodes

Strategy is choosing: 3-5 investment areas at most, explicit non-goals, a vision a team can use to say no, a roadmap by theme rather than a feature list, and an ending of decisions and asks with owners.
