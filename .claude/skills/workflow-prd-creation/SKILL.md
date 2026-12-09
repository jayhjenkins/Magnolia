---
name: workflow-prd-creation
description: Use when writing or filling a PRD, alone or as phase 4 of /ship-it - fills the PRD template from the package's upstream files, customer evidence and PM direction, asks the PM only about the calls that are theirs (launch size, Milestone 1 scope, metric targets, real gaps), writes use cases with their agent coverage, the jobs to be done, testable requirements, milestones for the whole initiative and the metrics block, and self-reviews with quality-prd-validation
---

# PRD creation

The PRD is the package's canonical document. Engineers and designers build from it, the PM steers with it, and go-to-market staff read Why, Use Cases, Milestones and Launch Size. A great PRD lets an engineering lead start Milestone 1 without a meeting: every requirement appears once with a check anyone can run, Milestone 1 is small enough to estimate and still worth shipping, the agent is designed in rather than bolted on, and the numbers are readable the day Milestone 1 ships. An adequate PRD is complete but long, makes the reader assemble that picture, and leaves measurement for later.

Fill `datasets/product/templates/prd-template.md`; it owns the structure, the italic notes under each heading, and the length target. Package location, IDs, evidence labels, the no-fabrication rule and the run-mode contract are in `datasets/product/templates/README.md`; follow it rather than restating it. This skill runs in the main session in both run modes.

## How it reads

Write full, plain sentences in the customer's language, one idea per sentence, so a reader who has never seen the product can follow, to the writing standard in the conventions file's Using the templates: no telegraphic fragments, semicolon chains, stacked parentheticals or internal code names in prose. There is no separate persona table; the customer statements under Objectives, one column per persona, say who the people are.

## Where the content comes from

Work in the package folder the caller gives you. With none, set one up following the conventions file's Package location rule. If a PRD already exists there, revise it in place; never start a second copy. If it is older or off the current template, rebuild it on the template; its requirements are not confirmed by having been written, so carry forward only what still holds, as the conventions file's Weighing evidence says.

Read what the package has: `context-brief.md` (problem, evidence `[E#]`, PM direction, what customers can do in the product today), the two press releases and `one-pager.md` (the promise and who it is for), `living-faq.md` (its UNANSWERED Open Questions for PM become PRD open questions, citing `OPEN-n`; answered items shape requirements), and `fleet-skill-drafts.md` (the jobs to be done and the skills an agent would run). Read any vision documents for the wider initiative too; they set the later milestones. Most of the PRD should come from these files. Do not ask the PM for anything they already answer.

Requirements come from customer evidence and PM decisions. The brief's PM direction list is binding: each item becomes a requirement, a milestone placement or a closed question, and departs from that only as a parked decision under Decide First that quotes the direction and says why. Moving a PM-placed item to another milestone, changing how it works, or leaving it out are all departures; logging one as an assumption is not enough. Product source code tells you only what the shipped product does today and what instruments are called. Unshipped or old code is at most one line in Discovery; its features are not scope and no milestone depends on enabling it (Weighing evidence in the conventions file).

## Judgment calls, section by section

**Discovery and Why.** Cite evidence and weigh it honestly: one customer is one customer, and an *(internal option)* is an open question until the PM confirms it. Leave feelings and sizes TBD when the evidence does not hold them.

**Use Cases.** Plain, recognisable use cases a reader would nod at, each a short name and two or three sentences, as the template asks. Then the agent content, following `workflow-agentic-api-designer`: the Agent coverage table, one short line per use case naming who the agent acts on behalf of, and the Jobs to be done, usually about 1,500 words in total. Phase 3 wrote the jobs in the "Jobs to be done" section of `fleet-skill-drafts.md`. Move them into the PRD, trimming padding as that skill describes. Map them to UC and R IDs, turn their "Agent can..." lines into Agent capabilities requirements, and leave the one-line pointer the drafts template gives. With no drafts file, write the jobs to be done here using that skill.

**Requirements.** Each requirement once, grouped by capability, saying what must be true rather than how to build it, in one or two sentences with no stacked parentheses. "Accepted when" is an observable check (a person or a query can see it pass or fail), not a restatement of the requirement. Detail goes on Milestone 1; a later milestone's requirements are one line each until that milestone is next, and a later milestone's agent capabilities are named in its Delivers line rather than written as requirement rows with TBD acceptance. An "Agent can..." row is one line and points to its job to be done instead of restating it. A policy choice defaults to a setting the management company already has, or to an open question, and no requirement adds a control the conventions file's No new gatekeeping rule forbids. A requirement that hides a large or uncertain piece of work says so in its row, names the unknown as an open question, and sits in a milestone after the unknown is resolved, or in one that includes the spike explicitly. Each Milestone 1 requirement that needs another team or new infrastructure carries a short size note in its row and an open question naming who owns that work. Fewer, sharper requirements beat a long list; a capability the evidence does not call for is left out, not hedged in.

**Hidden work.** A Milestone 1 requirement that needs another team, new infrastructure, a new data store or a link between two existing features carries a short size note in its row and an open question naming who owns it.

**Milestones.** This is the part engineering uses most: each milestone becomes the units their spec system creates and runs. Milestones cover the whole initiative as the vision documents, the brief and the PM's direction describe it, including later channels and phases. What the PM placed in Milestone 1 stays there unless a parked decision says otherwise. Milestone 1 is the thinnest slice that delivers real value on its own, written in full detail: often a handful of requirements, not a dozen. If it grows past what one team could estimate in a sitting, split it. Later milestones are written briefly (what a user can do, what it depends on) and marked as less certain. "Backend first" or "foundations" is a layer, not a milestone. Every requirement belongs to exactly one milestone. Out of scope is for what the initiative will not do, not for later milestones.

**Metrics and Learning Agenda, and Measurement Requirements.** Follow `workflow-metrics-definition` in package mode: run its method as reasoning, then write only the template's metrics block and the I-rows. Check the shipped product's code and the analytics tool before naming an instrument, so names match and each row says whether it is built or only confirmed. Each I-row lands in Milestone 1 or no later than the slice whose metric it feeds; a baseline that must be captured on the old flow before cutover is its own row. No target rests on an unanswered question or an unmeasured baseline: until the baseline exists, the target is a direction relative to the first full period.

**Launch Size.** Propose Light, Medium or Heavy by customer impact (definitions in the conventions file), with the short answers the template asks for. Size by what customers must learn or set up, not by engineering effort; do not over-call it.

**Open Questions and Tracked Assumptions.** Start from the FAQ's UNANSWERED items, then add what drafting surfaced. Each open question says what it blocks and which milestone needs the answer; those that do not block Milestone 1 go in a short "Later" list of one line each, or are dropped. A question the PM's direction already answers is closed, not reopened. An assumption you proceed on goes in Tracked Assumptions with how you will check it.

**Appendix and Changelog.** List only package files that exist. Add one changelog line for this draft.

## Asking the PM

When every section has its first draft, collect the real gaps and ask about them together, once. Ask only about decisions that are the PM's: launch size, Milestone 1 scope, metric targets, a contested scope item, or a fact the evidence cannot settle. Normally no more than six. Offer your recommendation with each question so the PM can just agree. Apply the answers in place and record them in `run-decisions.md` under PM Answers. Anything you can reasonably decide, decide and log yourself.

In a background run, follow the run-mode contract: write your proposal in place marked *(proposed)*, and return each one under **Parked decisions** (decision, recommendation, one-line reason, where in the PRD) so the orchestrator records it under Decide First. A question that lives in Open Questions is parked as a link to its OQ-n, not restated. With no orchestrator, add them to `run-decisions.md` yourself.

## When discovery is thin

Still write the PRD. A section the evidence cannot fill says `TBD` with what is missing, or carries an open question; it is never padded. A thin PRD that is honest about its gaps is the useful starting point the pipeline needs, and new input is folded in later with `workflow-package-update`. Status stays 🚧 Drafting.

## Finish

Self-review against `quality-prd-validation`; where its wording and the template disagree, follow the template. Length is part of that review: the PRD is as long as its content needs, and padding is cut at any length before you finish, but substance is never cut to hit a number. Around 3,000 words for the body without the Jobs to be done is typical, not a cap. Cut padding in this order: later-milestone requirements down to one line each, open questions that do not block Milestone 1, then repeated explanation and near-duplicate jobs. Also check the writing standard above, and that no requirement rests on an internal option, a single customer's policy preference or unshipped code. Fix every failure you can from the evidence; turn the rest into open questions. The PRD stays 🚧 Drafting; only the PM, with engineering's agreement, moves it to 🏃 Actionable, and the rubric is the gate for that move.

Return to the caller:
- the PRD path and status
- the validation result, one line per criterion, plus any warnings
- what came from upstream, what you decided, and what the PM answered
- **Parked decisions** (background runs) and the sections left TBD
