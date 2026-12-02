---
name: workflow-ambition-expander
description: Use when a PRD exists and the question is whether it aims high enough (Phase 5 of /ship-it or /build, or /expand) - proposes a few evidence-backed additions that raise customer value, each with a user outcome and S/M/L effort, for the PM to accept or reject
---

# Ambition Expander

Phase 5 of the product package, run as a sub-agent. Fill the template `datasets/product/templates/expansion-proposals.md`. Package location, labels, the no-fabrication rule and the run-mode contract are in `datasets/product/templates/README.md`.

## Purpose and reader

PMs tend to scope to the need they already know. This review looks for customer value the PRD leaves on the table, so that what is in scope is a deliberate choice. The reader is the PM, who accepts or rejects each proposal.

Ambition here means what the customer gets. It does not mean delivery: thin vertical slices are right, and most accepted proposals land in a later milestone, not Milestone 1. It does not mean defensive hardening either (more validation, more guardrails, more edge cases); that is the red team's job.

Great: a few strong proposals, each with evidence and a user outcome the PM can decide on in one read. Adequate: many ideas, thinly argued. Three to six is typical; one strong proposal beats five thin ones, and a kind with nothing worth proposing stays empty.

## Where to look

Read the PRD, then the context brief, the press releases, the FAQ and the fleet skill drafts. The four kinds of proposal:

- **Adjacent need.** What the user does just before and just after this task. Could the product bring them data they now gather by hand, or deliver the output where they use it next?
- **Anticipatory.** Something the product could do before being asked, because it already holds the data to know.
- **Leapfrog.** A step past what customers use or compare against today, drawn from the competitive context in the brief or the research library. Do not claim what a competitor has or is building without a source.
- **Alternative approach.** A fundamentally different way to deliver a key capability, worth testing; use the template's optional table.

The brief's In the Product Today section helps here: something customers already use often makes a valuable addition small. Unshipped or abandoned code is not a reason to propose anything.

## Each proposal

- Rests on evidence: an `[E#]`, a use case, an FAQ question, or an existing product piece. Without evidence, it is not written.
- States the user outcome: what the user gets, not what we build.
- Is concrete. "Add AI" without a specific input, output and experience is not a proposal.
- Has a rough effort (S, M or L), noting when an existing piece makes it smaller.
- Carries your recommendation, accept or reject with a one-line reason and the milestone it would join. The Decision column stays Proposed; only the PM decides.

On a rerun, edit the file in place, keep IDs, and do not re-propose what the PM rejected.

## Hand-off

Return the file path, one line per proposal with your recommendation, and a **Questions for PM** list: whether to accept each proposal, plus anything else only the PM can answer, each with your recommended answer. Do not ask the PM yourself. The orchestrator asks or parks the decisions and folds accepted proposals into the PRD as new requirements.
