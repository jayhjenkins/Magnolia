# Context Brief: {Initiative Name}

| Field | Value |
|-------|-------|
| **PM** | {PM name} |
| **Date** | {YYYY-MM-DD} |
| **Package** | `datasets/product/packages/{YYYY}/{slug}/` |
| **Status** | Draft / Ready for Vision |
| **Gate 1** | PASS / FAIL — {one line: which problem, backed by which data} |

<!--
Phase 1 of the product package. Every later artifact reads this file in full, so it carries facts, not prose: what the problem is, who has it, the evidence, and what customers can do in the product today.
A great brief lets the next phase write a press release without asking anything the evidence could answer. An adequate one lists sources but leaves the reader to work out what they show.
Length: under about 1,500 words. Facts cite [E#] rows in the Evidence table; labels and the no-fabrication rule are in templates/README.md. Italic notes are guidance and do not appear in the finished brief.
-->

## 1. Problem Statement

**Problem**: {One to three sentences. Specific and observable, in the customer's words, not engineering's.}

**Customer statement**:
- I am: {a narrow description of the customer, with motivations}
- I'm trying to: {desired outcome}
- But: {problem or barrier}
- Because: {root cause, if known}
- Which makes me feel: {from customer voice [E#], or TBD}

**Backed by**: {the strongest one to three evidence IDs}

## 2. Who Has It

**Primary segment**: {a named segment with its characteristics, not "everyone"}

**Reach**: {how many customers, users or accounts, cited or labelled *(estimate)*}

### Personas

*The distinct people affected, usually two to five. The red-team persona lens and the internal press release draw on this list.*

| Persona | Role / context | Technical literacy | What they need | Evidence |
|---------|----------------|--------------------|----------------|----------|
| {name} | {role} | {low / medium / high} | {goal} | [E#] |

### Named customers

| Customer | How it shows up for them | Evidence |
|----------|--------------------------|----------|
| {customer} | {symptom} | [E#] |

## 3. Evidence

*One row per finding. A source that ran and found nothing is still a row ("0 matches for {terms}"); a source that could not run goes under Sources not available. An internal discussion or brainstorm has the type "Internal option": it is not customer evidence, and it reaches the PRD only as an open question until the PM confirms it.*

| ID | Type | Source | Date | What it shows |
|----|------|--------|------|---------------|
| E1 | Meeting | `{path/to/transcript}` | {YYYY-MM-DD} | {finding} |
| E2 | Usage data | {analytics source + query or report} | {date range} | {metric and value} |
| E3 | Support | {ticket source + query or ticket IDs} | {date range} | {count / theme} |
| E4 | Sales | {call source + call IDs} | {date range} | {theme} |
| E5 | Listen feedback | {feedback tool + search terms or feedback IDs} | {date range} | {insight, topic count or verbatim; account; any alert} |
| E6 | Listen idea | {idea title + ID} | {created date} | {status; N votes from M accounts} |

### Customer voice

> "{verbatim quote}" — {speaker role}, {customer} [E#]

### Behavioral baselines

*Numbers that exist today and that a later metric may move from. "Not measured" is a valid answer; say so.*

| Metric | Current value | Source |
|--------|---------------|--------|
| {metric} | {value + window} | [E#] |

### Sources not available

{Each source that was not connected or failed, so readers know what was not checked.}

### PM direction

*Decisions the PM has already stated, in a meeting or on a task: what is in the first milestone, what is deferred, how something should work, what was rejected. One line each with the date and source; when two conflict, the newest wins. Later phases follow these. Ideas raised by others or left undecided are internal options and belong in the evidence table, not here.*

| Date | Direction | Source |
|---|---|---|
| {YYYY-MM-DD} | {what the PM decided, in their words where possible} | [E#] |

## 4. Current Workaround

**How they solve it today**: {the workaround, tool or manual process}

**Why it hurts**: {time, cost, errors, risk; quantified where the evidence allows} [E#]

## 5. In the Product Today

*What customers can and cannot do in the shipped product today that bears on this problem, in customer terms: who can post, send, approve or see what, and the settings the management company already has. Unshipped, flagged-off or old code is not listed as something to build on; at most one line says an earlier unshipped attempt exists and that whether any of it is reusable is engineering's call.*

| Customers can or cannot | Who and where | Evidence |
|-------------------------|---------------|----------|
| {what a customer can or cannot do today} | {role; screen or setting} | [E#] |

## 6. Use Cases / Jobs to Be Done

*Concrete jobs the customer is trying to get done. The PRD's use cases and its Jobs to be done section build on these.*

1. **{Job}** — {who, trigger, desired outcome} [E#]

## 7. Why Now

{What changed, what waiting costs, what shift makes this the right time.} [E#]

## 8. Market & Competitive Context

- **Alternatives customers use or compare against**: {competitors, adjacent tools, in-house builds} [E#]
- **Market signal**: {counts or pricing signals a business case could use} [E#], or *(not researched)*

## 9. Constraints

*Delete bullets that do not apply.*

- **Data boundaries**: {what data exists and what does not}
- **Technical / platform**: {known limits or dependencies}
- **Commercial / contractual**: {commitments, pricing, packaging, any contractual deadline}
- **Compliance / access**: {who can see what}

## 10. Success Signal

**What a customer would say or do if this worked**: {one or two sentences, from evidence where possible}

**Baselines that exist today**: {point at rows in Behavioral baselines, or "none measured"}. Targets are set in the PRD, not here.

## 11. Open Questions

| # | Question | Why it matters | Owner |
|---|----------|----------------|-------|
| 1 | {question} | {what it blocks} | {role, or PM} |
