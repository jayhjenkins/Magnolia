# Fleet Skill Drafts: {Feature name}

**Date:** {YYYY-MM-DD}
**Status:** DRAFT — pre-build, unvalidated. The jobs to be done design and engineering build from, each a person's job with its agent version, and a first sketch of the skills an AI agent would run for this feature, written before any code exists.

<!--
Readers: design and engineering, who build the screens and APIs from the jobs to be done; the agent team that builds production skills; and the PM.
The Jobs to be done section is written for the PRD. Phase 4 moves it into the PRD's Jobs to be done section and replaces it here with one line: "The jobs to be done now live in the PRD: [PRD_{slug}.md](PRD_{slug}.md#jobs-to-be-done)."
The skill drafts force the agent's workflow to be thought through now, and give the skill-building team a running start instead of a blank page. They are not a spec to implement literally: that team's own build process (live API checks, fixtures, QA) turns a draft into a real skill once the feature exists.
Great: each job shows what the person, and the agent acting for them, reads, decides and does, so design and engineering can build for it; each draft reads like a skill that team would recognise, with guards drawn from real failure modes. Adequate: jobs and steps restate the use case without the decisions and stopping points.
The draft shape mirrors the production skill format (frontmatter, Goal, CRITICAL Guards, numbered Steps, values written into the prose) so the handoff is familiar. What differs on purpose: no command or endpoint names, since none exist yet; steps describe capabilities in plain language. No fixtures, no validation claims.
One draft per agent-executed job; two jobs that share entities and decisions are modes of one skill. Jobs only a person or the PM does get no draft.
Once the PRD exists, each draft cites the PRD's job to be done and requirement IDs.
Length: about 1,500 words across all jobs to be done as a guide, with the three or four that put distinct demands on the product in full and any near-repeat as a few lines on what differs; about 60 to 120 lines per draft. Italic notes are guidance and do not appear in the finished file.
-->

## Jobs to be done

*Moves to the PRD in phase 4. The table covers every use case across the whole initiative, one short line each. Each job is a real person's job first, then how an agent does it for them. Full jobs only for those that put distinct demands on the product, not one per use case; a speculative job becomes an open question. No job adds a control between a customer and their own message or action that nobody asked for.*

### Agent version of each use case

| Brief use case | On behalf of | What the person does | What an agent does for them | Could the shipped product support it today? |
|---|---|---|---|---|
| {job from the brief} | {resident, board member, community manager, ...} | {the human path} | {the agent's version, or "No agent version: {why}"} | Yes / Partly / No |

### {Job name}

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
- **What this asks of the product and its API:** {"Agent can..." capabilities; speed, volume or audit needs}

## Skill Draft 1: {Job title}

> DRAFT — pre-build, unvalidated. Maps to: {PRD job to be done name; R-n ids, once the PRD exists}.

```yaml
---
name: {kebab-case name from the job's own verb, e.g. draft-community-digest}
description: "Use when {the trigger, in plain English}."
status: draft — not yet buildable, no live API to verify against
---
```

### Job to be done

*Two or three sentences naming the job to be done this draft implements: the job, whose authority the agent acts with, and how fast the person expects a result (realtime, interactive, or background).*

### Goal

{One or two sentences: what this skill accomplishes.}

### Trigger Surface

{Chat-initiated (a person asks the agent), action-item-triggered (a workflow step routes to it), orchestrator-dispatched (a parent skill calls it), or more than one. Pick from the job, not by default.}

### CRITICAL Guards

*The hard stops, as concrete rules drawn from the job's failure modes. A guard never names a person or team to hand off to: the skill halts and leaves a note describing what it found, because it does not know who reads the note.*

- **Never:** {action the skill must not take, and when}
- **If {condition}:** halts and leaves a note describing what it found.

### Steps

*Numbered, imperative, plain English. Describe capabilities ("retrieves the association's current configuration"), not commands or endpoints.*

1. {Step}

### Org-Specific Knobs

*Values that plausibly differ by management company. Default to the policy layer unless there is a product reason to write the value into the skill.*

| Knob | Likely default | Policy layer or inlined? |
|------|----------------|--------------------------|
| {knob} | {default} | Policy layer |

### Capabilities This Skill Will Need

*Plain language. Once the PRD exists, each maps to an "Agent can..." requirement (R-n).*

- {Capability} (R-n)

### Candidate Test Scenarios

- **Happy path:** {situation} → {expected behaviour}
- **Refusal / halt:** {situation} → {expected behaviour}
- **Edge case:** {situation} → {expected behaviour}

### Open Questions

- {Question the PM cannot yet answer confidently}

## Changelog

| Date | Change | By |
|------|--------|----|
| {YYYY-MM-DD} | Initial drafts | |
