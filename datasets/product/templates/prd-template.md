# {Feature name}

**Product Requirements Document**

**Status:** 🚧 Drafting

> {One to three lines: what this is, who it is for, and the outcome it delivers.}

<!--
Readers: engineers and designers build from it, the PM steers with it, go-to-market staff read Why, Use Cases, Milestones and Launch Size.
A great PRD lets an engineer start Milestone 1 without a meeting: each requirement appears once, every milestone is a slice someone can see working, and the numbers are readable the day Milestone 1 ships. An adequate one is complete but makes the reader assemble that picture.
Length: as long as the content needs and no longer. Around 3,000 words without the Jobs to be done section is typical, and that section usually takes about 1,500 more; a small feature needs far less. These are guides, not caps: a few hundred words over is fine when every part earns its place, and padding is cut at any length. Write in full, plain sentences in the customer's language; clipped fragments, stacked qualifiers and internal jargon make a PRD hard to read. Milestones cover the whole initiative as it is understood today, including later channels or phases the vision documents describe, with later ones written more briefly. Cite the context brief's [E#] ids; follow the labels and ID rules in templates/README.md. Italic notes below are guidance and do not appear in the finished PRD.
-->

## Background

*Why this exists and what problem it solves, in two or three short paragraphs. Plain language; no requirements here.*

## Discovery

*The evidence, compact: the four to eight strongest findings as short bullets, each citing `[E#]`. End with what customers can and cannot do in the shipped product today.*

- {Finding} [E#]
- **In the product today:** {what customers can and cannot do now that bears on this} [E#]

## Why

### Value to the Management Company

*One or two sentences on what our buyer gains: staff time, retention or expansion, the satisfaction of the boards and residents they answer to, or an edge in winning new associations. When the main user is a resident or board member, state the management-company benefit outright.*

### Objectives

*One customer statement for each primary persona, side by side in one table: a column per persona, read top to bottom as that person's story. Feelings come from customer voice in the evidence, or are left TBD.*

| | {Persona, e.g. Board member} | {Persona, e.g. Community manager} |
|---|---|---|
| **I am** | {a narrow description of this person} | |
| **I'm trying to** | {the outcome they want} | |
| **But** | {the problem or barrier} | |
| **Because** | {the root cause} | |
| **Which makes me feel** | {from customer voice [E#], or TBD} | |

### Opportunity

*Who and how many are affected, from evidence or labelled (estimate). Then one line pointing at the primary metric.*

{Reach and opportunity.} Success is measured by **M-1** (see Metrics and Learning Agenda).

## Use Cases

*Written in the customer's language, in full sentences. A reader who has never seen the product should understand each one. The customer statements under Objectives already say who the people are; do not add a persona table.*

### In scope

*Each use case gets a short name and two or three sentences: who does what, in what situation, and what they get from it.*

| ID | Use case |
|---|---|
| UC-1 | **{Short name}:** {Who does what, in what situation, and the outcome, in plain sentences.} |

### Agent coverage

*Every use case is also considered for an AI agent acting for one of the people it serves. This table makes the team answer, in one short line each, who the agent would be acting for, what its version of the job is, and whether the product can support it today. "No agent version" is a valid answer when it is true; say why.*

| Use case | On behalf of | What the person does | What an agent does for them | Can the product support the agent today? |
|---|---|---|---|---|
| UC-1 | {resident, board member, community manager, ...} | {the human path} | {the agent's version of the job, or "No agent version: {why}"} | Yes / Partly / No, built here (R-n) |

### Jobs to be done

*The product narrative: the few jobs that matter most, each walked step by step for the person who has it. Every job is a real person's job first (a resident, a board member, a community manager) and each also says how an agent would do it for that person. Engineering designs the screens and the APIs from this section, so it shows what has to be known, decided and done, not screen clicks. About 1,500 words in total is typical. Write in full the jobs that put distinct demands on the product, usually three or four; the use case and agent coverage tables already cover everything else. A job that mostly repeats another is a few lines on what differs; a speculative one becomes an open question. No job adds a control between a customer and their own message or action that nobody asked for (templates/README.md, No new gatekeeping). Describe capabilities, never API shapes: no endpoints, payloads or schemas; engineering owns those.*

#### {Job name}

*Use case: UC-n. Requirements: R-n, R-n.*

- **Who has this job:** {the person: resident, board member, community manager, ...}
- **Job to be done:** {the outcome they want, in their situation, and why it matters to them}
- **Trigger:** {what starts it: a need, a request, an event or a schedule}
- **What they need to know:** {the information the person, or an agent acting for them, must be able to get, in plain language}
- **Steps:**
  1. {what happens first}
  2. {next}
  3. {how it finishes and what the person sees or is told}
- **What can go wrong:** {the failures that matter, and what should happen in each}
- **With an agent:** {how an agent does this job for that person: the authority it acts with, what it may do alone, where it hands back, and anything it does differently from the person, such as doing steps in one go}
- **What this asks of the product and its API:** {the capabilities this job depends on, as R-n references, plus anything about speed, volume or audit the design must respect}

### Out of scope

*Things this initiative will not do, with the reason. Later milestones are not out of scope; they belong in Milestones.*

| Item | Reason |
|---|---|
| | |

### Non-goals

*What this product does not aim to do even though someone might expect it to.*

| Non-goal | Why |
|---|---|
| | |

## Requirements

*Each requirement listed once, with a stable ID, grouped by capability, in one or two sentences with no stacked parentheses. Say what must be true for the customer, not how to build it. Detail goes on Milestone 1; a later milestone's requirements are one line each until it is next. A requirement comes from customer evidence or a PM decision, including the brief's PM direction. An idea from an internal discussion, or the way existing or unfinished code works, is not a requirement: record it as an open question until the PM confirms it. The No new gatekeeping rule in templates/README.md applies. Keep code identifiers, flags and file names out of this section, apart from Measurement Requirements. When a requirement hides a large or uncertain piece of work, say so in the row and carry the unknown as an open question; a Milestone 1 requirement that needs another team or new infrastructure also gets a short size note and an open question naming the owner. Milestones decide the order; this section does not.*

### {Capability}

| ID | Requirement | Accepted when |
|---|---|---|
| R-1 | {what the product must do, for whom} | {observable check} |

### Agent capabilities

*What the product must let an agent do, drawn from the jobs to be done above. One line each, "Agent can [verb] [object] to [outcome]", pointing to its scenario rather than restating it. Capabilities, not API shapes or endpoints.*

| ID | Requirement | Accepted when |
|---|---|---|
| R-{n} | Agent can {verb} {object} to {outcome}. | {observable check} |

### Measurement Requirements (ship in Milestone 1, or before the slice they measure)

*Check the product source code and the analytics tool first, so names match what exists and each row says whether it is built or only confirmed. A baseline that must be captured on the old flow before cutover is its own row.*

| ID | Instrument | Type | Properties | Feeds | Owner | Must exist by | Accepted when |
|---|---|---|---|---|---|---|---|
| I-1 | {event, page, feature or table name} | {track event / page / feature / backend record / baseline capture} | {properties carried} | {M-1, C-1} | {role} | {Milestone 1, or before cutover} | {query returns data in the analytics tool} |

## Milestones

*Milestones are how the work is sliced, and their order is the build order. Each one is something a user can see working end to end, lists the requirement IDs it delivers, and is self-contained enough to translate directly into the units that engineering's spec system creates and runs. Milestone 1 is the thinnest slice that delivers real value on its own; a horizontal layer ("backend first") is not a milestone.*

### Milestone 1: {name}

- **A user can:** {the end-to-end outcome, in one or two sentences}
- **First audience:** {internal / design partners / early adopters / everyone}
- **Delivers:** R-1, R-2, I-1
- **Depends on:** {other teams or existing pieces, or none}
- **Learn before widening:** {what we check before Milestone 2}

### Milestone 2: {name}

- **A user can:**
- **First audience:**
- **Delivers:**
- **Depends on:**
- **Learn before widening:**

## Metrics and Learning Agenda

*Start from the outcome we want to drive. Exactly one primary metric, up to two supporting, one or two counter-metrics, each one interpretable on its own. Targets use relative dates ("90 days after Milestone 1"), never calendar dates.*

**Why these metrics:** {feature metric} -> {intermediate} -> {North Star}. {One sentence.}

| ID | Role | Metric | Formula | Baseline | Target | Source | Instrumented? |
|----|------|--------|---------|----------|--------|--------|---------------|
| M-1 | Primary | | numerator / denominator, period | value + window, or how and when we get it | value by relative date | named event, page, feature or table | Yes / Needs: I-n |
| M-2 | Supporting | | | | | | |
| C-1 | Counter | what could get worse | | | acceptable range; act if {threshold} | | |

### Measurement plan
- **First read:** when, then how often, until when. Owner: {role}.
- **Decision it informs:** what we do if M-1 hits target, falls short, or a counter-metric breaches.

## Launch Size

*How much the go-to-market teams need to prepare, sized by customer impact (definitions in templates/README.md). Keep cells short: the size alone; a reason of ten words or fewer; each add-on answer starts with Yes, No, TBD or N/A, then at most ten words and the source in brackets, e.g. `Yes - admins must turn on roles (R-4)`.*

| Question | Answer |
|----------|--------|
| Launch size (Light / Medium / Heavy) | |
| Why this size (one line, in customer terms) | |
| Do customers need setup? (yes = implementation guide, any size) | |
| Is it a real differentiator? (yes = sell sheet; `N/A (not Heavy)` for Light/Medium) | |
| Does it change the sales/discovery conversation? (yes = updated demo or discovery questions; `N/A (not Heavy)` for Light/Medium) | |

## Open Questions / Tracked Assumptions

*Open questions start with the FAQ's UNANSWERED items and grow during the PRD. The table holds what blocks Milestone 1; the rest go in a short "Later" list below it, one line each, or are dropped. A question the PM's direction already answers is closed, not reopened. Close a question by recording its answer and applying it where it lands.*

### Open Questions

| ID | Question | Why it matters | Source | Owner | Needed before | Status |
|----|----------|----------------|--------|-------|---------------|--------|
| OQ-1 | | | {OPEN-n, E#, RT-n} | {role} | {Milestone n} | Open |

**Later:** {OQ-n: one line per question a later milestone needs, naming that milestone}

### Tracked Assumptions

*What we are proceeding on without proof. If one proves false, revisit the requirements and milestones it touches.*

| ID | Assumption | Risk if wrong | How we check | Status |
|----|------------|---------------|--------------|--------|
| TA-1 | | | | Unvalidated |

## Appendix: package files

*Only files that exist in the package.*

| File | What it holds |
|------|---------------|
| [`context-brief.md`](context-brief.md) | Problem, evidence `[E#]`, what customers can do in the product today |

## Changelog

| Date | Change | By |
|------|--------|----|
| {YYYY-MM-DD} | Initial draft | |

## PRD Status Reference

| Status | Meaning |
|--------|---------|
| 🚧 Drafting | Known to be incomplete as it starts to come together. Do not rely on content at this point. |
| 🏃 Actionable | While it will continue to evolve with discovery through the process, Eng partners have agreed that there is enough to get going. |
| 🔒 Closed | The PRD represents what was finally delivered. Comments have been closed with outcomes incorporated in the document. |
| ❗ Abandoned | It shouldn't happen often, but when it does, flag a PRD this way so others will know the content may not represent a current state. |

Publishing to Notion does not change the status. It is recorded on its own `**Published:**` line under the status line, added when the package is first published.
