---
name: quality-product-strategy-validation
description: Use when creating or reviewing product strategies - enforces 8-point rubric ensuring strategies have evidenced problems, market context, competitive synthesis, decisive strategy, clear vision, defined investment areas, value-creating metrics, and actionable roadmap
---

# Product Strategy Validation

The 8-point rubric for strategies built on `datasets/product/templates/product-strategy-fillable.md`. A strategy becomes **Final** only when all eight pass. Otherwise it stays **Draft**; warnings are fine in a Draft. A Draft needs at least a product name, a problem statement and one investment area.

## The rubric

| # | Criterion (template section) | Passes when | Fails when |
|---|---|---|---|
| 1 | Problem evidenced and material (1.1) | C1 and C2 framed with unmet jobs, friction and workarounds; qualitative and quantitative evidence; severity (frequency, impact, strategic importance) | Solution-shaped ("users need a dashboard"), anecdote only, no business impact |
| 2 | Market context with Why Now (1.2) | Each trend tied to a product implication; a timing rationale | Trend list with no implications; no Why Now |
| 3 | Competitive assessment with synthesis (1.3) | Direct, indirect and alternative competitors; their intent and investment signals; user sentiment | Feature comparison only |
| 4 | Decisive synthesis (1.4) | 5-7 insights that drive choices; SWOT feeds a Lead/Match/Avoid posture | Repeats earlier sections; SWOT as a list |
| 5 | Vision enables decisions (2.1) | Vision and mission a team can use to say no; explicit non-goals and tradeoffs | Buzzword vision; no non-goals |
| 6 | Investment areas are clear bets (2.4) | 3-5 areas, each with problem, why it matters, why we can win, in/out of scope, success measure | More than 5; vague or overlapping; no scope |
| 7 | Metrics reflect value creation (2.6) | North Star with formula; leading indicators; business outcomes; guardrails with breach actions | Output metrics; no hierarchy; no guardrails |
| 8 | Roadmap and asks drive action (2.7-2.9) | Roadmap by theme with discovery points; risks with mitigation and owners; 30/60/90; explicit asks with owners | Feature list with dates; ends in "discussion"; asks without owners |

A criterion whose content is present but rests on TBD baselines or proposed targets is a **WARN**: fine for Draft, blocks Final.

## Output

Write `validation.md` in the strategy folder:

```markdown
# Validation — strategy_{slug} (8-point rubric, YYYY-MM-DD)

| # | Criterion | Result | Notes |
|---|---|---|---|
| 1 | Problem evidenced & material | PASS / WARN / FAIL | what supports it, or what's missing |
...

**Overall:** PASS / PASS with warnings / FAIL → status **Draft|Final** (Final blocked on: ...)
```

Record the same result in `status.json` (`validation`, `strategy_status`). For a FAIL or WARN, the notes say specifically what would fix it.
