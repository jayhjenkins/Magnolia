# Product package conventions

This file is the single reference for how a product package is laid out, named, labelled and run. The templates in this folder own each artifact's structure; skills and commands link here instead of restating any of it.

## Package location

Every artifact for one initiative lives in one folder: `datasets/product/packages/{YYYY}/{slug}/`.

- `{YYYY}` is the year the package was started. It does not change when the work runs into the next year.
- `{slug}` is the feature's name in lowercase words joined by hyphens, two to five words, no dates or version numbers (`board-approval-queue`, not `board-approvals-v2-2026`).
- Before creating a folder, look for an existing package on the same initiative (by slug and by meaning, since the same work is often named differently). If one exists, resume it and update it in place.
- If the existing package is a broader parent initiative and this work is one part of it, give this initiative its own package folder and cite the parent's files from it. Never move aside, rename or overwrite the parent's files.
- On a rerun, an existing file counts as done only if it covers the same scope and follows the current template. An older or off-template PRD is rebuilt on the current template, carrying forward what still holds (see Weighing evidence).

## Manifest

| File | Template | Written in | Read by |
|---|---|---|---|
| `context-brief.md` | `context-brief.md` | 1 Discovery | Every later phase |
| `press-release-external.md` | `press-release-external.md` | 2 Vision | PM, go-to-market, red team |
| `press-release-internal.md` | `press-release-internal.md` | 2 Vision | Sales, services, success, support, PM |
| `one-pager.md` | `one-pager.md` | 2 Vision | Leadership, PM; the Jira Feature card opens with its outcome |
| `living-faq.md` | `living-faq.md` | 3 FAQ and agent work | Customer-facing teams; PRD takes its open questions |
| `fleet-skill-drafts.md` | `fleet-skill-drafts.md` | 3 FAQ and agent work | The agent team that builds production skills; PRD |
| `PRD_{slug}.md` | `prd-template.md` | 4 PRD | Engineering, design, PM, go-to-market; canonical |
| `metrics_{slug}.md` | none (supporting work) | 4 PRD, Heavy launches or on request only | PM, analytics |
| `expansion-proposals.md` | `expansion-proposals.md` | 5 Expansion | PM |
| `red-team-report.md` | `red-team-report.md` | 6 Red team | Orchestrator, PM |
| `business-case-swag.md` | `business-case-swag.md` | 7 Business case, Heavy launches only | PM, leadership |
| `run-decisions.md` | `run-decisions.md` | Orchestrator, every phase, both run modes | PM first, then anyone resuming the run |
| `notion-publish.md` | `notion-publish.md` | 9 Publish, interactive only | The PM and any later sync |

Phase 8 (Jira draft) writes a draft task outside the package, never in the background; the Feature's description follows `jira-feature-card.md`, a self-contained summary for executives, customer teams and engineering. Phase 9 (Publish to Notion) copies the package to the team's Notion hub when the PM asks, never in the background, and records what it published in `notion-publish.md` (see Publishing to Notion). The PRD is the canonical document: when two package files disagree, the PRD wins and the other file is corrected. `fleet-skill-drafts.md` is written in phase 3 from the brief and vision, with the full jobs to be done (each a person's job with its agent version) in their own section. Phase 4 moves that section into the PRD's Jobs to be done, trimmed of any padding, leaves a one-line pointer behind, and builds the Agent coverage table and "Agent can..." requirements from it; the drafts then cite the PRD's requirement IDs.

## Using the templates

- Text in `{braces}` is a placeholder. The HTML comment at the top of a template and the italic notes under its headings say who reads the artifact, what belongs there and how much; they never appear in the finished artifact.
- Each template states its reader and a length target. Treat the target as a soft ceiling; the PRD's is a guide, not a cap: it is as long as its content needs, and padding is cut at any length. Shorter is better when the content is complete.
- Write full, plain sentences in the customer's language, one idea per sentence, with tables only for lists of like items and cells short enough to read; no telegraphic fragments, semicolon chains, stacked parentheticals or internal code names in prose.
- A section with nothing real to say gets `TBD` or a one-line reason, never filler. Delete a section only where its note says it is optional.
- Each fact lives in one place: metric targets only in the PRD, launch size only in the PRD (the internal press release restates it in prose), open questions in the PRD once it exists.

## No fabrication

Unknowns are written as `TBD` or as an explicit, labelled assumption. Do not invent dates, numbers, quotes, customer names, personas' feelings or market sizes. A guess that helps the reader is fine when it is labelled *(estimate)* or *(assumption)* and says what it rests on. The one exception is the quote in a press release, which is illustrative by nature and always labelled *(simulated quote)*.

## Evidence labels

| Label | Meaning |
|---|---|
| `[E#]` | A fact from a real source, listed in the context brief's Evidence table (`E1`, `E2`, ...). Later artifacts cite the same IDs. |
| *(PM assertion)* | The PM said it; no data source backs it yet. |
| *(assumption)* | The agent inferred it. Add the basis: *(assumption: from E3)*. |
| *(estimate)* | A number reasoned from evidence, not measured. Say how it was reached. |
| *(proposed)* | A PM-owned decision the agent filled in during a background run; it waits in `run-decisions.md` for the PM. |
| *(internal option)* | An idea from an internal discussion or brainstorm. Not customer evidence: it enters the PRD only as an open question with its options until the PM confirms it, and never appears in a press release or FAQ answer. |

## Weighing evidence

- Requirements come from customer evidence and PM decisions.
- **PM direction is binding.** A decision the PM (the operator) stated in a meeting or on a task (what is in Milestone 1, what is deferred, how something works, what was rejected) is direction. It differs from an *(internal option)*, which someone else raised or nobody decided. The brief lists each with its date, in the PM's own words; the agent's reading of what one statement means for another does not go in that list. When two plainly conflict, the newer wins; when it is only a reading that a later remark replaced an earlier decision, the earlier decision stands and the question is parked. The PRD turns each into a requirement, a milestone placement or a closed question. Moving one to another milestone, reopening it or dropping it is allowed only as a parked decision under Decide First (never as a logged assumption) that quotes the direction and says why.
- One customer's preference about policy (who may send, who is blocked, what needs approval) is recorded as that customer's view. A policy choice defaults to a setting the management company already has, or to an open question, never a new hard rule the product enforces between a customer and their own residents.
- **No new gatekeeping.** Add no control that puts the vendor or the management company between a customer and an individual message or action (approval, cancel, content review, automatic copies, redirecting) unless a customer asked for it in evidence or the PM directed it. Oversight means the management company can see what happened and can change who has permission. This holds for jobs to be done and their agent versions too.
- An older brief or PRD is not confirmed by having been written. On a rerun or resume, carry forward only what the evidence and the PM's direction still support, and list what was dropped or questioned in `run-decisions.md`.
- Product source code has two uses only: knowing what customers can and cannot do in the shipped product today, and getting instrument names right in Measurement Requirements. Code that is unshipped, behind a flag, abandoned or old is not evidence of what to build, a design to inherit, a dependency, a requirement source, a baseline or an acceptance criterion. The capabilities, settings or scope of such a feature are not a source of scope, and no milestone may depend on deploying or enabling old code. Mention it at most in one line: "an earlier unshipped attempt exists; whether any of it is reusable is engineering's call."

## Vocabulary

| Term | Values |
|---|---|
| Launch size | **Light**: customers will see a change; needs release notes and demo environments enabled. **Medium**: changes a customer workflow and is worth demoing; adds a sneak peek, talk track, in-app tour and troubleshooting FAQ. **Heavy**: customers need help or setup to use it; adds everything in Medium, plus a sell sheet if it is a real differentiator and updated demo or discovery questions if it changes the sales conversation. At any size, needed setup means an implementation guide. Size by customer impact, not engineering effort. |
| Red-team severity | critical, major, minor, question |
| Confidence | High, Medium, Low |
| FAQ status | UNANSWERED, ANSWERED |
| Proposal status | Proposed, Accepted, Rejected |
| PRD status | 🚧 Drafting, 🏃 Actionable, 🔒 Closed, ❗ Abandoned (meanings in the PRD template) |

## IDs

IDs are stable: never renumber, never reuse. A dropped item is struck through or marked "dropped" so references elsewhere stay valid.

| Prefix | What | Where defined |
|---|---|---|
| `E1` | Evidence | Context brief |
| `UC-1` | Use case | PRD |
| `R-1` | Requirement, including agent capabilities | PRD Requirements |
| `I-1` | Measurement requirement (an instrument to build or confirm) | PRD Requirements |
| Milestone 1, 2, ... | A vertical slice, named in full (no short code) | PRD Milestones |
| `M-1` / `C-1` | Primary or supporting metric / counter-metric | PRD Metrics |
| `OQ-1` / `TA-1` | Open question / tracked assumption | PRD |
| `FAQ-1` / `OPEN-1` | FAQ question / open question for the PM | Living FAQ |
| `EX-1` | Expansion proposal | Expansion proposals |
| `RT-1` | Red-team finding | Red-team report |
| `A-1` | Business-case assumption | Business case |
| `D-1` | Parked decision | Run decisions |

## Run modes

One contract, used by every command and skill in the pipeline.

**Deciding the mode.** The top-level session decides once. It is a background run if its prompt carries a `## Your assignment: TASK-NNNN` block; otherwise it is interactive. The session starts every sub-agent brief with one line, `Run mode: interactive` or `Run mode: background`, because sub-agents cannot see the conversation.

**Where each phase runs.** Discovery, vision and the PRD run in the main session in both modes, so an interactive run can really ask the PM. FAQ and agent work, expansion, red team and business case run as sub-agents. Sub-agents never ask the PM, in either mode. They end their report with a **Questions for PM** list, each question with a recommended answer; the orchestrator asks the PM (interactive) or parks the question (background).

**PM-owned decisions.** When interactive, ask the PM. In the background, write the agent's proposal in place marked *(proposed)* and park it in `run-decisions.md` under Decide first:

- whether the evidence backs the problem (Gate 1). This is the one hard stop in the background: leave the brief in place, raise what evidence is missing and where you looked on the task (`agent:ask`), and stop.
- target segment and framing
- FAQ open questions
- launch size
- Milestone 1 scope
- metric targets
- expansion proposals, accept or reject
- red-team critical findings
- anything that writes outside the repo (Jira, Notion, Word, the backlog): never in the background; one plain-language confirm when interactive.

**Agent decisions.** Everything else the agent decides and logs in `run-decisions.md`: slug, evidence sources, wording, structure, which FAQ questions to include, major and minor red-team findings, and labelled business-case assumptions. Park only real PM calls, normally no more than six; the rest are decided and logged. A question lives in one place, the PRD's Open Questions once it exists; `run-decisions.md` links to its OQ-n instead of repeating it.

**Red-team fixes.** The orchestrator, not the red-team sub-agent, decides each finding with a heat check: is this a real problem for this product at this stage, and would the reviewer defend it? Apply the fixes that pass, concisely, in place. Reject over-engineering, speculative hardening and findings about unshipped code. A fix may not settle an open question or contradict the PM's recorded direction; that finding becomes an open question. Log both lists in `run-decisions.md` and add one PRD changelog line naming the findings applied.

**Gates.** A gate means the phase's skill met its own success criteria. If not, redo the phase once with the specific problem named. Gates do not restate skill rules.

**The decisions file.** `run-decisions.md` is written in both modes and revised in place on every run. It holds, in order: decisions for the PM to make first, assumptions taken, red-team fixes applied and not applied, and PM answers given during an interactive run.

**Resuming.** `/ship-it --resume {package}` walks the parked decisions in phase order with the recommendations pre-filled, applies each answer in place across the package, marks the decision decided, and finishes with the Jira draft phase. After the Jira draft phase, the publish phase is offered.

## Publishing to Notion

Engineers and go-to-market staff read the package in the team's Notion hub, by hand or through an MCP. The `workflow-notion-publish` skill (phase 9 of `/ship-it`, or `/publish-notion`) copies it there when the PM decides it is ready to share. The hub's pages come from the profile (`python3 scripts/profile_lib.py --notion-config`).

- **Published by default:** the PRD, `one-pager.md`, `press-release-internal.md`, `press-release-external.md`, `living-faq.md`, `fleet-skill-drafts.md`, `context-brief.md`, and `metrics_{slug}.md` when it exists.
- **Never published:** `expansion-proposals.md`, `red-team-report.md` and `run-decisions.md`. They are the PM's working papers and stay out of Notion.
- **Kept local by default:** `business-case-swag.md`, the Jira draft, `notion-publish.md`, and anything under `_research/` or `_archive/`. The PM can add these, or remove files from the published set, when confirming.
- **Recorded locally:** `notion-publish.md` lists each published file with its Notion page and date, and the PRD gets one line under its status line: `**Published:** [Notion]({PRD page URL}), {YYYY-MM-DD}`. Published is a separate fact from the PRD's status, which publishing does not change.
- **After publishing, the Notion copy is what engineering reads.** Later edits to local files do not reach Notion until the PM publishes again. There is no automatic sync in either direction.

## Updating a package

The pipeline always sets up the package and a PRD, even when discovery is thin; thin sections say so plainly and the PRD stays 🚧 Drafting. New input (a meeting, a data pull, a decision) is folded in with the `workflow-package-update` skill: edit the PRD in place, touch other files only where they would now be wrong, close or add open questions and tracked assumptions, and add one changelog line. Never rewrite wholesale or start a new copy. A background worker starts a new PRD only when its task asks for one.
