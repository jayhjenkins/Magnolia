---
name: workflow-vision-clarifier
description: Use when articulating product vision (Phase 2 of /ship-it or /prep, or /press-release) - writes the external and internal press releases and the one-pager from the context brief, asking the PM only what the brief leaves open about segment, framing and positioning
---

# Vision Clarifier

Phase 2 of the product package. Writing the press release before any code is a test: if the value cannot be said simply, the idea is not clear yet, and that is worth telling the PM rather than writing around it. It runs in the main session in both run modes. Package location, labels, the no-fabrication rule and the run-mode contract are in `datasets/product/templates/README.md`.

## The three documents

| File | Reader | What they do with it |
|---|---|---|
| `press-release-external.md` | A customer who has never seen the product | Decide whether this matters to them |
| `press-release-internal.md` | Sales, services and implementation, customer success, support, marketing | Learn what changes for their team and how big the launch is, and prepare |
| `one-pager.md` | A leader deciding in ten minutes whether to back it | Explain the feature, who it is for and why it matters |

Each has a template of the same name in `datasets/product/templates/` that sets its shape and length. Both press releases read as real press releases: a headline, a dateline and lead, body paragraphs, quotes labelled *(simulated quote)*, and a close. The output has no section headers, tables or fill-in bullet lists. The one-pager is the structured pitch, condensed from the releases; if it will not fit on a printed page, the vision is not clear yet.

None of the three sets targets, dates or metrics; at most one sentence on the outcome we expect. The PRD owns targets.

## What they need, and where it comes from

Most of it is already in the context brief: the segment and personas, the problem in the customer's words, the workaround and its cost, the customer voice, and what customers can do in the product today. Read the brief and any rough vision from the PM or the task first, then list what is still open. Usually that is only:

- **Segment**: the brief names several candidates, or none narrowly enough.
- **Framing**: the outcome as the customer would experience it (not a feature list), and why it lasts beyond launch.
- **Positioning**: how it sits against what customers use today and within the existing product story.
- **Value to the management company**, when the user is a resident or board member.
- **Launch size** (Light, Medium or Heavy, sized by customer impact), which the internal release states in prose.

In an interactive run, ask the PM about those gaps only, one at a time; do not re-ask what the brief answers, and push back on a vague answer ("everyone", a list of features). Segment, framing and launch size are PM-owned: in a background run, write your proposal from the brief, mark it *(proposed)* with its basis, and list it in your hand-off so the orchestrator can park it. If the brief cannot support a segment or a problem at all, say so instead of inventing one.

## Writing

- **External.** In the customer's language. The first paragraph says what changed for them and why it matters; the rest reads like news. Every claim traces to the brief or the PM.
- **Internal.** For colleagues: direct, specific, no marketing gloss. Each team learns what changes for it and what to do. When nothing changes for a team, one sentence says so; that is a useful answer, not a gap. Unknowns are stated in the sentence ("setup steps are TBD until Milestone 1 is scoped").
- **One-pager.** Condensed from the releases, not new material.
- Quotes are attributed to a role, never an invented person or company. No invented cities, dates, customer names or feelings.
- An *(internal option)* from the brief is not promised in either release or the one-pager; the PM has not chosen it yet.

Great: the external release reads like news, and a salesperson, an implementer and a support lead each find their part of the internal one in a single read. Adequate: accurate but generic, or reads like release notes.

## Refining

When asked for one document or to refine drafts, edit the existing file in place. Once a PRD exists, it wins: if it changes what ships or the launch size, correct the releases and the one-pager to match.

## Done when

- the three files exist, each within its template's length
- every claim traces to the brief or the PM, and every quote is labelled
- each team in the internal release has a line, even if it says nothing changes
- open PM-owned calls are answered (interactive) or marked *(proposed)* and handed to the orchestrator (background)
