# Internal press release: shape and guidance

This file describes the artifact; it is not filled in. Write `press-release-internal.md` as a real press release addressed to the company, following the shape below.

**Reader and purpose.** Everyone inside the company who will sell, set up, support or explain the feature: sales, services and implementation, customer success, support, and marketing. It tells each team what changes for them and how big the launch is, so they can prepare.

**What great looks like.** A salesperson, an implementer and a support lead can each find their part in one read and know what to do next, and a team with nothing to change is told so plainly. Adequate reads like release notes: correct, but nobody knows what to do with it.

**Length.** About 500 to 800 words.

## Shape

The output has no section headers, tables or fill-in bullet lists. In order:

1. **Headline** as the document's only heading (`# ...`): what we are launching and why it matters to us.
2. **Subhead** (optional): one italic sentence.
3. **Dateline and lead paragraph**: `**INTERNAL** —` then what is launching, for which customers, and why now, in two or three sentences.
4. **Body paragraphs**, plain prose, with each team named inside its paragraph's first sentence rather than as a bold run-in label:
   - the customer problem and what the management company gains, stated outright;
   - what changes for sales: what can now be shown or sold, the pain it answers, the objection to expect;
   - what changes for services and implementation: setup steps, configuration, migration, training;
   - what changes for customer success: who to tell, what to say, whether existing customers must do anything;
   - what changes for support: what customers will ask, what is a known limitation, where to send problems.
   When nothing changes for a team, one sentence says so. Teams can share a paragraph when their changes are small.
5. **Launch size** in prose: the size (Light, Medium or Heavy, as defined in templates/README.md), why, and what it means for go-to-market preparation. Once the PRD exists, this matches its Launch Size section.
6. **Quote**: from the sponsoring leader or the PM, by role, labelled *(simulated quote)*.
7. **Closing**: the package by its feature name (never a local file path) and who to ask, by role.

## Guidance

- Write for colleagues, not customers: direct, specific, no marketing gloss.
- No timelines, targets or metrics beyond one sentence on the outcome we expect; the PRD owns those.
- Every claim traces to the context brief, the PRD or the PM; an *(internal option)* the PM has not chosen is not announced. Where something is not known yet, say so in the sentence ("setup steps are TBD until Milestone 1 is scoped").
