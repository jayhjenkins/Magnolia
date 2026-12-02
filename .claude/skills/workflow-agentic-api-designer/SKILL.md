---
name: workflow-agentic-api-designer
description: Use when deciding what an AI agent must be able to do with a feature - in phase 3 of /ship-it writes fleet-skill-drafts.md, which holds the jobs to be done design and engineering build from, each a person's job with its agent version (moved into the PRD in phase 4), and the pre-build, unvalidated skill drafts for each agent-executed job; also the reference for the PRD's Agent coverage table and "Agent can..." requirements. Capabilities only, never API shape.
---

# Jobs to be done and skill drafts

Every feature has an AI agent as one of its users. This skill writes the jobs to be done that design and engineering build from: each is a real person's job (a resident, a board member, a community manager), walked step by step, with its agent version, so APIs are designed for agents as first-class users rather than as an afterthought. The agent version shows how an agent does the job efficiently instead of imitating a person clicking through screens. A job stated in a vacuum ("the agent drafts a message") gives nobody anything to design from; one that shows what must be read, decided, done and reported does.

The PM defines what the agent must be able to do; engineering decides how. Write capabilities, never API shape (no endpoints, HTTP verbs, payloads, schemas or state tables): there is no code yet, engineering owns the shape, and an invented endpoint reads as a commitment nobody made.

It has two jobs:
1. **Phase 3:** write `fleet-skill-drafts.md` as a sub-agent: the jobs to be done first, then the skill drafts.
2. **Phase 4:** be the reference `workflow-prd-creation` follows when it moves the jobs to be done into the PRD and writes the Agent coverage table and the agent capability requirements.

Package conventions (location, IDs, labels, no fabrication, run modes) are in `datasets/product/templates/README.md`.

## Finding the agent's jobs

Go through every use case in the brief, across the whole initiative and not only its first slice, and ask what an agent would really do there. Think about each party it could act for: a board member, a resident, the management company's staff, and the management company's own automation running on a schedule or reacting to an event. Drafting text for a person to send is one job among many. Agents also find and assemble information, decide who something applies to, carry out routine actions within a granted authority, follow up, watch for conditions, and report. Where a use case has no sensible agent version, say so and why.

List each job as one sentence:

> Agent can **{verb}** **{object}** to **{outcome}**.

## Writing a job to be done

The coverage table already answers for every use case, so jobs to be done are not one per use case. Write in full the few that put distinct demands on the product and its API, typically three or four, using the fields in the PRD template's Jobs to be done section: who has this job, job to be done, trigger, what they need to know, steps, what can go wrong, with an agent, and what this asks of the product and its API. A job that mostly repeats an earlier one is a few lines on what differs. A speculative one is dropped or recorded as an open question. Make each full one complete enough to design from:

- **Who has the job, and the agent's authority.** The job belongs to a named person (resident, board member, community manager...) or to the management company itself for its own automation. Under With an agent, the agent acts with that party's authority, and its actions and the audit trail attach to that party. Say what it may do alone and where it must hand back to a person. Do not invent a control between a customer and their own message or action (approval, cancel, content review, automatic copies, redirecting) that no customer or PM asked for; see No new gatekeeping in the conventions file.
- **What they need to know.** The information the person, or an agent acting for them, must be able to get, in plain language, including what must be checked before acting (permissions, status, settings, earlier history).
- **Steps.** What actually happens, in order, including the reads and checks a person does without noticing. A step that would take an agent many calls because it mimics a screen is a sign the API needs a capability that does the job directly; say so under what it asks of the product and its API.
- **What can go wrong.** The failures that matter, and what should happen in each; an agent retries, tries something else, or stops and leaves a note describing what it found.
- **With an agent.** How an agent does the job for that person: the authority it acts with, what it may do alone, where it hands back, and anything it does differently, such as doing steps in one go.
- **What this asks of the product and its API.** The capabilities the job depends on, as "Agent can..." sentences, plus anything about speed (realtime, interactive or background), volume, or audit that the design must respect.

Two principles apply to every agent capability, and usually become requirements or acceptance checks:
- **Audit.** Every agent action can be retrieved later by person, customer, conversation or call. If a customer asks what the agent did for them on Tuesday, the answer exists. The on-behalf-of identity is carried end to end, never swapped for a system identity mid-task.
- **Discoverability.** Anything a person can do in the UI an agent can do too. An agent can find which actions are available on a record from the record itself; errors tell it what to do next; writes are safe to retry.

Aim for about 1,500 words across all jobs to be done, as a guide rather than a cap. A full job is not compressed into a paragraph; the length comes from writing fewer of them.

## Job 1: fleet-skill-drafts.md (phase 3)

**Readers:** design and engineering, who build the screens and APIs from the jobs to be done; the agent team that builds production skills; and the PM.

**Inputs:** `context-brief.md`, `press-release-external.md`, `press-release-internal.md`, `one-pager.md`, and any vision documents for the wider initiative. Do not read `living-faq.md`: it is written in parallel with this file. Use the product source code only to know what the shipped product lets people do today, so a job does not assume a capability customers already have is missing, or the reverse. Unshipped or old code is not a design to build on.

**Output:** fill `datasets/product/templates/fleet-skill-drafts.md` into `{package}/fleet-skill-drafts.md`. It has two parts.

1. **Jobs to be done.** For each use case in the brief, one short line on who the agent would act on behalf of, its version of the job (or "no agent version" and why) and whether the shipped product could support it today. Then the jobs to be done as described above. This section is written for the PRD: phase 4 moves it there and leaves a pointer behind. If the PRD already holds jobs to be done (a re-run), start from them and write the revised set here.
2. **Skill drafts.** The template owns the shape and the length. Judgment it needs from you:
   - One draft per job the agent executes. Two jobs that share the same records and decisions are modes of one skill. A job only a person does gets no draft.
   - Guards come from the job's failure modes and are concrete ("never sends a reminder after the board has decided"). A guard never names a person or team to hand off to: the skill halts and leaves a note describing what it found, because it does not know who reads the note.
   - Steps describe capabilities in plain language, not commands or endpoint names.
   - Values that differ by management company (thresholds, tone, timing, consent rules) default to the policy layer unless there is a product reason to write them into the skill.
   - Once the PRD exists, cite its job names and R-n IDs.

**Return:** the file path, the job names, one line per draft (name and the job it covers), and a **Questions for PM** list, each with a recommended answer. Sub-agents never ask the PM directly; the orchestrator asks or parks them per the run-mode line in your brief.

## Job 2: agent content in the PRD (phase 4)

`workflow-prd-creation` writes three things into the PRD from the Jobs to be done section:
- **Agent coverage:** one short row per use case: who the agent acts on behalf of, what the person does, what an agent does for them (or "No agent version" and why), and whether the product can support the agent today, with the R-n that builds it.
- **Jobs to be done:** moved across in the template's structure, with padding trimmed, and "What this asks of the product and its API" pointing at R-n IDs.
- **Agent capability requirements:** "Agent can [verb] [object] to [outcome]." in one line that points to its job instead of restating it, with an observable Accepted-when check, each assigned to a milestone like any other requirement. Include audit and on-behalf-of requirements where the agent acts for someone.
