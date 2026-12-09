---
name: quality-prd-validation
description: Use when reviewing a PRD, or self-reviewing one just drafted - checks substance against the PRD template (evidenced problem, use cases with agent coverage and jobs to be done design and engineering can build from, testable requirements, thin vertical-slice milestones, measurable metrics with instrumentation) and gates the move from Drafting to Actionable
---

# PRD validation

Two uses. While a PRD is 🚧 Drafting, this is the author's self-review: failures are a to-do list, not a block, except Length, where the author cuts any padding before finishing. Before a PRD moves to 🏃 Actionable, it is the gate: every criterion passes, or the PRD stays Drafting.

The criteria check substance, not presence. A section that exists but says nothing a reader can act on fails: a requirements table of TBDs with team names, a metric with no formula, a Milestone 1 that is really the whole project. Criteria use the exact headings of `datasets/product/templates/prd-template.md`. Labels and IDs follow `datasets/product/templates/README.md`.

## Criteria

**1. Problem and objectives are evidenced** (Background, Discovery, Why). The problem is specific and cites `[E#]`; weight is honest (one customer is not a market). Value to the Management Company says what the buyer gains. Each persona's column in the Objectives table names a narrow customer and a real barrier; feelings come from evidence or are TBD. Fail: an uncited claim presented as fact, invented sizing or feelings, or an internal brainstorm presented as customer need.

**2. Use cases are clear** (Use Cases). Each in-scope use case is a short name and two or three plain sentences a reader new to the product can picture. The Agent coverage table answers, for every use case, who the agent would act on behalf of, what its version of the job is and whether the product can support it. The few jobs to be done that put distinct demands on the product (typically three or four) are complete enough to design from: who has the job, the job, trigger, what they need to know, steps, what can go wrong, how an agent does it for them, and what it asks of the product and its API. A near-repeat is a few lines on what differs. Out of scope and Non-goals give reasons, and later milestones are not listed as out of scope. Fail: no agent coverage, jobs that state an outcome without the context to design from, a job with no named person or no agent version, a job per use case or one that adds a control the gatekeeping rule forbids, use cases written as clipped fragments, or a persona table.

**3. Requirements are testable and appear once** (Requirements). Each requirement has an ID, one or two sentences, and an Accepted-when check that a person or query can see pass or fail. No requirement is repeated under another heading. Agent capabilities read "Agent can [verb] [object] to [outcome]", one line pointing to the job to be done, with no endpoints or payloads. Every requirement traces to customer evidence or a PM decision, and every item of the brief's PM direction lands as a requirement, a milestone placement or a closed question, or departs only through a parked decision. A requirement that hides a large or uncertain piece of work says so and names the open question; a Milestone 1 requirement that needs another team or new infrastructure carries a size note and an open question naming the owner. Fail: acceptance that restates the requirement, duplicates, a row with stacked parentheses or past two sentences, API shapes, code identifiers or flags outside Measurement Requirements, a requirement whose only source is an internal discussion or unshipped code, a policy rule enforced between a customer and their own residents on one customer's say-so, or a new control between a customer and an individual message or action that no customer or PM asked for (No new gatekeeping in `templates/README.md`).

**4. Milestones are real vertical slices** (Milestones). Each milestone is something a user can see working end to end, lists the R and I IDs it delivers, and names dependencies. Milestone 1 is thin: it delivers value on its own and an engineering lead could estimate it in a sitting. Every requirement is assigned to exactly one milestone. Fail: a horizontal layer as a milestone ("backend", "foundations"), a Milestone 1 that carries most of the requirements, unassigned requirements, or a milestone that depends on deploying or enabling unshipped or old code.

**5. Success is measurable** (Metrics and Learning Agenda, Measurement Requirements). Check each of these:
- exactly one primary metric (M-1), up to two supporting, one or two counter-metrics
- every metric has a formula (numerator / denominator, period) and a named source
- every baseline is a value with its window, or says how and when it will be captured
- every target has a value and a relative date ("90 days after Milestone 1"), never a calendar date
- every counter-metric has an acceptable range and an act-if threshold
- every "Needs: I-n" points to an I-row with an owner and a Must-exist-by
- each I-row lands in Milestone 1 or no later than the milestone whose metric it feeds
- the Measurement plan names the first read, an owner role, and the decision it informs

Fail: a precise target on an unvalidated or estimated baseline (set a direction against the first full period instead); a metric nobody can measure (no event, page, feature or table, and no I-row to build one); a metric that rests on an open question; a metric measuring a population the feature does not touch.

**6. Length fits the content.** The PRD is as long as its content needs. Around 3,000 words for the body, counted without the Jobs to be done section, and about 1,500 for that section are typical, not caps. Fail only for padding: repeated explanation, later-milestone detail written out in full, open questions that do not matter yet, or near-duplicate jobs. A word count on its own is never a failure. Padding is cut in this order: later-milestone requirements to one line each, open questions that do not block Milestone 1 moved to a short "Later" list or dropped, then repeated explanation. A note that the PRD is long is not a fix.

**Launch Size (warning only).** The size is Light, Medium or Heavy (a trailing *(proposed)* is fine), the reason is filled, and each add-on answer starts with Yes, No, TBD or N/A. Note gaps under Warnings; they never change the result.

## Applying it

Read the PRD in full. For each criterion, decide pass or fail on substance and name the specific gap in a line. A TBD fails a criterion when it sits where the criterion needs an answer; a TBD that is honestly tracked as an open question with an owner is acceptable while Drafting but still fails the Actionable gate.

## Report

```markdown
## PRD validation: {PASS | FAIL} - {PRD title} ({status})

1. Problem and objectives: {pass | fail - the gap}
2. Use cases: {pass | fail - the gap}
3. Requirements: {pass | fail - the gap}
4. Milestones: {pass | fail - the gap}
5. Metrics: {pass | fail - the gap}
6. Length: {pass | fail - the padding; body words, jobs to be done words}

Warnings: {Launch Size gaps, or none}
Fixes: {one line per failure, the smallest change that would pass it}
```

PASS means all six pass. When reviewing for the Actionable move, a FAIL keeps the PRD in Drafting.
