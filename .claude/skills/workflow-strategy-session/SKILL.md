---
name: workflow-strategy-session
description: Use when working through a strategic decision with the operator before writing it up - assembles context, compares options and records the session in a dated folder that workflow-strategy-memo turns into a memo
---

# Strategy Session

A working session on one strategic decision. Its job is to get to a recommendation with the evidence and options written down, so `workflow-strategy-memo` can produce the memo. Without the operator present (a background task), don't simulate a dialogue: do the analysis in one pass and go straight to the memo, keeping the session folder only if the task asks for it.

## Session folder

`datasets/strategy/sessions/{YYYY}/{MM-DD}_{topic}/`:

- `context.md`: the evidence: meeting signals with speaker, customer and date (`context-meeting-synthesis`), related memos, PRDs, strategies and open tasks (qmd `product_artifacts`, `tasks`), and usage, support or sales data where relevant (`context-pendo-analytics`, `context-databricks-analytics`). Note gaps that matter to the decision.
- `framework.md`: the analysis lens, if one helps. Pick a framework only when it sharpens this decision (stakeholder map for an org change, value-based pricing for a pricing call, jobs-to-be-done for a product bet); record findings, not a filled-in template.
- `session-log.md`: the decision question, time horizon, options (2-4) with concrete scenarios, pros and cons, expected impact, risk and reversibility, and the trade-offs between them.
- `recommendations.md`: the recommendation and rationale, success metrics (baseline, target, timeline), main risks with mitigation, dependencies and decision gates.

## With the operator

Start by confirming the decision question and horizon if they're not stated. Bring the evidence and a proposed framing rather than open questions; let the operator steer the options and the call. Record their reasoning in the session log in their words. When the recommendation is settled, offer the memo.

## Rules

- Evidence is attributed and dated; nothing invented. Unknowns are written as gaps, not filled with estimates presented as fact.
- Strategy, not implementation planning.
- Iterating on a session edits its files in place.
