---
name: workflow-context-brief
description: Use when starting a product package (Phase 1 of /project:ship-it or /project:prep, or /context-brief) - runs the PM discovery conversation, gathers cited evidence, and writes context-brief.md
---

# Context Brief

## Purpose

Phase 1 of the product package. Turn a topic, transcript, or hunch into `{package}/context-brief.md`: a cited, evidence-backed statement of the customer problem that every downstream phase reads. **Core principle: no problem without evidence.** Every fact carries a citation; anything uncited is labeled as a PM assertion or assumption.

## When to Use

- Phase 1 of `/project:ship-it` or `/project:prep`
- `/context-brief` invoked directly
- A PM says "I want to build X" and no `context-brief.md` exists for it yet

**When NOT to use:** a brief already exists and the PM only wants vision work (go to `workflow-vision-clarifier`); the work is a bug fix.

## Inputs

- Package folder `datasets/product/packages/{YYYY}/{slug}/` (created by the calling command; create it if invoked standalone)
- Optional `--topic "..."` and/or `--from-transcript <path>`
- The PM, for the conversation
- Operator identity from the profile, never a literal: `python3 -c "import sys; sys.path.insert(0, 'scripts'); import profile_lib as p; print(p.display_name(), '|', p.company())"`

## Output

`{package}/context-brief.md`, following `datasets/product/templates/context-brief.md`. If a brief already exists, revise it in place.

## Workflow

### Step 1: Seed

Read the topic and/or transcript. Draft a one-sentence working problem statement and a short list of search terms (the customer's words, not ours). If a transcript was given, pull its quotes and named customers as the first evidence rows.

### Step 2: Gather evidence (all sources optional)

Run what is available; record each finding as an `E#` row with source, date, and what it shows. If a source is unavailable (tool missing, not connected, auth error), note it under **Sources not available** and continue. A source that ran and returned nothing is not unavailable: record it as an `E#` row whose "What it shows" says `0 matches for {terms}`, so later phases can see it was checked. Never stall on a missing source.

| Source | How | Feeds |
|--------|-----|-------|
| Meetings, research, prior artifacts | `context-search` skill (qmd), concept queries in customer language; grep for exact customer names | Customer voice, named customers, personas, workaround |
| Product usage | `context-pendo-analytics` skill | Behavioral baselines, reach |
| Pendo Listen: Feedback and Ideas | `context-pendo-analytics` skill, Patterns 5 and 5b (see below) | Customer voice, named customers, demand, reach |
| Support tickets / sales calls / eng work items | `context-databricks-analytics` skill | Evidence counts, themes, reach |
| Research library | `context-research-gathering` skill | Market & competitive context |

**Pendo Listen (always run both areas when Pendo is connected).** Get the subscription ID with `python3 scripts/profile_lib.py --pendo-subid`; if it returns nothing, list Pendo Listen under **Sources not available**, continue, and raise it in the Step 3 conversation. For Feedback, pass the Step 1 search terms as `filters.similaritySearchTerms`; Ideas need a different approach (below).

- **Listen Feedback** (what customers submitted): `getFeedbackInsights` for distilled insights with quotes, then `generateFeedbackTopics` for theme counts, then `getFeedbackItems` for verbatim feedback. Record the account name, date, feedback type, and any alert (Churn Risk, High Frustration, Blocker to Sale). Verbatim feedback can go in Customer voice and Named customers.
- **Listen Ideas** (product ideas customers vote on): `getIdeas`. Semantic search does not narrow ideas (`similaritySearchTerms` returns the newest ideas regardless of topic), so find them two ways: (a) `filters.exactMatchSearchTerms` with short word stems from Step 1 (e.g. `approv`, `invoice`), optionally narrowed by `productAreaIds` or `labels`; (b) collect the `linkedIdeas` IDs from the feedback items above and fetch them with `filters.ideaIds`. Record each relevant idea's title, status, `voteCount`, and `accountVoteCount`. An existing idea with votes is demand evidence. If it is already in progress or shipped, tell the PM. For the top ideas, pull their `linkedFeedbackItems` with `getFeedbackItems` (`filters.feedbackIds`) for the quotes behind the votes.

Results are capped; read the cap and the total match count from the response rather than assuming a number. Record the total, not just what came back. If either area returns nothing, record an `E#` row (Type `Listen feedback` or `Listen idea`, "What it shows": `0 matches for {terms}`) and say so in the evidence summary. An empty result is a finding, not a missing source.

Check for an existing package or PRD on the same topic (`context-search` over product artifacts). If one exists, tell the PM and link it.

### Step 3: Discovery conversation

Present a short evidence summary, then ask only what the evidence did not answer. One question at a time; follow up on vague answers.

1. Who exactly has this problem? (named segment, 3–5 personas)
2. What do they do today, and what does it cost them?
3. Why now? What changes if we wait a quarter?
4. What jobs are they trying to get done?
5. What constraints are fixed (data, platform, commercial, compliance, dates)?
6. What signal would tell us this worked, and from what baseline?
7. What do we not know yet?

Record PM answers that have no evidence as *(PM assertion)*.

### Step 4: Write the brief

Fill every template section. Use `[E#]` citations inline. Keep it under ~1,500 words; downstream agents read it in full.

### Step 5: Gate 1 self-check

PASS requires **at least one clearly stated customer problem backed by data**: the Problem Statement cites at least one `E#` that is a real source (meeting, usage, ticket, call, Listen feedback or idea, research), not a PM assertion. A `0 matches` row shows a source was checked; it does not back a problem. Write the result in the header's Gate 1 field. On FAIL, tell the PM what evidence is missing and ask for it before the caller proceeds.

## Running without a PM

When this runs inside a background task (dispatched from a task, no PM in the conversation), Steps 1, 2, 4, and 5 run in full. In Step 3, answer each discovery question from the evidence and the task text and label each answer *(assumption: from {source})*, not *(PM assertion)*. Do not ask the questions. Gate 1 still needs a real data source: on FAIL, leave the brief in place, run `./scripts/task.sh agent:ask <TASK-ID> "<what evidence is missing and where you looked>"`, and stop. With a PM present, nothing here applies.

## Downstream Consumers

| Consumer | Reads |
|----------|-------|
| `workflow-vision-clarifier` | Problem, who has it, workaround, customer voice |
| `workflow-devils-advocate` | Problem, evidence, personas |
| `workflow-agentic-api-designer` | Problem, use cases / jobs |
| `workflow-prd-creation` | Problem, evidence, behavioral baselines, open questions |
| `workflow-ambition-expander` | Evidence, competitive context |
| `workflow-red-team-reviewer` | Personas (3–5) |
| `workflow-swag-modeler` | Evidence, reach, market context |

## Common Mistakes

| Mistake | Fix |
|---------|-----|
| Writing a solution as the problem | Restate as the customer's barrier; solutions go to Phase 2 |
| Uncited claims stated as fact | Add `[E#]` or label *(PM assertion)* / *(assumption)* |
| Blocking because analytics is not connected | Note it under Sources not available; continue |
| Checking Listen Feedback but skipping Listen Ideas (or the reverse) | Run both; they are separate areas with separate tools |
| Passing Gate 1 on PM assertion alone | Gate 1 needs at least one real data source |
| Writing `context-brief-v2.md` | Revise the existing `context-brief.md` in place |
| Hardcoding a person, team, or company name | Read it from the profile |

## Success Criteria

- `{package}/context-brief.md` exists with all template sections filled or explicitly marked n/a
- Every evidence row has a resolvable source
- Gate 1 field reads PASS, or the PM was told exactly what is missing

## Related Skills

- **context-search**, **context-pendo-analytics**, **context-databricks-analytics**, **context-research-gathering** — evidence sources
- **context-meeting-synthesis** — for deeper multi-transcript signal extraction
- **workflow-vision-clarifier** — the next phase
