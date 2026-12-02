# Business Case (SWAG): {Feature name}

**PRD:** [`PRD_{slug}.md`](PRD_{slug}.md)
**Date:** {YYYY-MM-DD}
**Launch size:** Enable

<!--
Written only for Enable launches. Reader: the PM and leadership deciding whether, and how much, to invest. The value is not precision; it is making the assumptions visible so they can be tested.
Most features are included in the product rather than priced, so value usually shows up as retention, expansion, or a lower cost to serve, not new revenue. Decide which lever applies and what decision the case informs before modelling anything.
Great: a reader sees in one minute which lever moves, how big it might be, and the one or two assumptions everything rests on. Adequate: a full model whose answer nobody can trace.
Length: about one page. Every number traces to an assumption below; the no-fabrication rule and labels are in templates/README.md.
Italic notes are guidance and do not appear in the finished case.
-->

## Decision This Informs

{One or two sentences: the decision, e.g. whether to build past Milestone 1, include it or price it, or rank it above other work.}

## Value Lever

*Pick the primary lever and say why. Name a second only if it is material.*

**Primary:** {Retention / Expansion / Cost to serve / New revenue} — {why this is where the value shows up}

## Summary

{One paragraph a non-financial reader follows in a minute: the lever, the rough size of the value against the cost, the assumptions it is most sensitive to, and the main risk.}

## Assumptions

| ID | Assumption | Value | Basis | Confidence |
|----|------------|-------|-------|------------|
| A-1 | {assumption} | {value} | {[E#], or *(estimate)* with how it was reached} | High / Medium / Low |

## Model

*The arithmetic as a short chain, one step per row, rounded to avoid false precision.*

| Step | Calculation | Result | Uses |
|------|-------------|--------|------|
| 1 | {e.g. accounts affected × share likely to adopt} | | A-1, A-2 |

## Cost

| Item | Estimate | Uses |
|------|----------|------|
| Build | {from engineering, or TBD} | |
| Run cost | {infrastructure, usage or credits} | |
| Support and services | {tickets, setup time} | |

## Sensitivity

*Only the two or three assumptions that move the answer most.*

| Assumption | Low | Base | High | Result at low / high |
|------------|-----|------|------|----------------------|
| A-n | | | | |

**What would have to be true:** {the break-even condition, in one sentence}

## Risks to the Case

- {risk, and what it would change}

## Changelog

| Date | Change | By |
|------|--------|----|
| {YYYY-MM-DD} | Initial SWAG | |
