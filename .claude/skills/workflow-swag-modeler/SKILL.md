---
name: workflow-swag-modeler
description: Use when an Enable-size launch needs a business case (Phase 7 of /ship-it or /build, or /swag) - names the decision the case informs, picks the value lever that fits a feature included in a B2B subscription (retention, expansion, cost to serve, win rate), and builds a short model with labelled assumptions, three scenarios, sensitivity and break-even
---

# SWAG Modeler

Phase 7 of the product package, run as a sub-agent and only for Enable launches; on a direct `/swag` request, run it whatever the size. Fill the template `datasets/product/templates/business-case-swag.md`; it sets the shape and the one-page length. Package location, labels, the no-fabrication rule and the run-mode contract are in `datasets/product/templates/README.md`.

## Purpose and reader

A SWAG is a simple model that makes the assumptions visible so they can be tested. Its value is not precision. The readers are the PM and leadership deciding whether, and how much, to invest. The case exposes the arithmetic; it does not make a go or no-go call.

Great: a reader sees in a minute which lever moves, roughly how far, and the one or two assumptions everything rests on. Adequate: a full model whose answer nobody can trace.

## Decide two things first

1. **The decision this informs.** For example: whether to build past Milestone 1, whether to include it or price it, or where to rank it against other work. If no answer the model could give would change a decision, say so and keep the case very short.
2. **The value lever.** Most features in a B2B product are included in the subscription rather than priced, so value seldom shows up as new revenue. Pick the lever that applies and say why:
   - **Retention**: fewer customers leave, or fewer are at risk at renewal.
   - **Expansion**: more units, a higher tier or an add-on at renewal.
   - **Cost to serve**: fewer support tickets, less implementation or services time.
   - **Win rate**: deals won against named alternatives.
   - **New revenue**: only when the feature is actually priced.

   Name a second lever only if it is material.

## Build the model

- Take reach and baselines from the context brief, scope and milestones from the PRD, and risks from the red-team report.
- Every number is an A-n assumption with its basis (`[E#]`, or *(estimate)* with how it was reached) and a confidence. When the evidence gives no number, do not reach for a plausible one: use a wide range with Low confidence, or TBD with the data that would set it.
- Keep the arithmetic to a short chain, one step per row, rounded.
- Cost covers build (from engineering, or TBD), run cost, and support and services time.
- Sensitivity covers only the two or three assumptions that move the answer most. The low, base and high columns are the pessimistic, baseline and optimistic scenarios. State the break-even as one sentence: what would have to be true.

Leave out what does not fit an included B2B feature: top-down market sizing (unless the decision is about entering a new market), consumer funnels, virality, search and content acquisition, paid acquisition, content moderation.

On a rerun or an adjusted assumption, change it in place, recompute what depends on it, and add a changelog line.

## Hand-off

Return the file path, the decision and lever, the summary paragraph, the two most sensitive assumptions, and a **Questions for PM** list: assumptions only the PM or leadership can confirm (for example whether the feature will be priced), each with your recommended answer. Do not ask the PM yourself.
