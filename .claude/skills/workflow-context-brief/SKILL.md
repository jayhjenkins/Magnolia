---
name: workflow-context-brief
description: Use when starting a product package (Phase 1 of /ship-it or /prep, or /context-brief), or when a PM says "I want to build X" and no brief exists yet - gathers cited evidence, records what customers can and cannot do in the shipped product today, fills the gaps with the PM, and writes context-brief.md
---

# Context Brief

Phase 1 of the product package. It turns a topic, a task or a transcript into `{package}/context-brief.md`: the customer problem, who has it, the evidence, and what customers can do in the product today. Every later phase reads it in full and cites its `[E#]` rows. It runs in the main session in both run modes, so an interactive run can talk to the PM.

The principle is no problem without evidence. Package location, labels, the no-fabrication rule and the run-mode contract are in `datasets/product/templates/README.md`. Fill the template `datasets/product/templates/context-brief.md`; it owns the structure, and this skill gives the judgment. If a brief already exists, revise it in place.

**What great looks like.** The vision phase could write a press release without asking anything the evidence answers, each number says what it shows and what it does not, and the PRD knows what customers can already do. An adequate brief lists sources and leaves the reader to weigh them. Under about 1,500 words; shorter when the evidence is short.

## 1. Seed

Read the topic, task or transcript. Write a one-sentence working problem and a few search terms in the customer's words, not ours. A transcript you were given supplies the first evidence rows (quotes, named customers). Look for an existing package or PRD on the same initiative (`context-search` over product artifacts); if one exists, resume it rather than starting another. An older brief or PRD is not confirmed by having been written: carry over only what still holds, as the conventions file's Weighing evidence says.

## 2. Gather evidence

Use whatever is available; every source is optional.

- Meetings, research and earlier artifacts: `context-search`, with concept queries in customer language; Grep for exact customer names.
- Product usage and customer feedback: `context-pendo-analytics`. Check both Listen areas, feedback and ideas, since they are separate tools; that skill covers how to search each, the result caps and how to read vote counts. An existing idea with votes is demand evidence; if it is already in progress or shipped, say so.
- Support tickets, sales calls, engineering work items: `context-databricks-analytics`.
- Research library: `context-research-gathering`.

Each finding becomes an `E#` row with its source, date and what it shows. A source that ran and found nothing is still a row ("0 matches for {terms}"), so later phases can see it was checked. A source that could not run (not connected, an auth error) goes under Sources not available, and the work continues.

## 3. Record what customers can do in the product today

Say what customers can and cannot do in the shipped product today that bears on the problem: who can post, send, approve or see what, and the settings a management company already has. Later phases have built whole findings on a wrong guess about that. Use release notes, the analytics tool's tagged pages and features, support answers, and the product source code wherever your setup keeps it. Describe it in customer terms, not code names.

The code check has two uses only: knowing what the shipped product does, and, later, getting instrument names right. Code that is unshipped, behind a flag, abandoned or old is not evidence of what to build, and its capabilities, settings or scope are not a source of scope. Mention it at most in one line ("an earlier unshipped attempt exists; whether any of it is reusable is engineering's call"). If the code is not reachable, say so under Sources not available.

## 4. Weigh the evidence honestly

Say what each piece shows and what it does not.

- A count of keyword hits is not demand. Forty tickets that mention a word show the word appears; read a sample and say how many are about this problem.
- One customer's call is one customer's view. Label it that way rather than presenting it as a market. Their preference about policy (who may send, who is blocked, what needs approval) is recorded as their view, not as a rule to build.
- An idea from an internal discussion that someone else raised, or that nobody decided, is typed *(internal option)*, not customer evidence. It reaches the PRD only as an open question until the PM confirms it.
- A decision the PM (the operator) stated in a meeting or on a task is **PM direction**, and it is binding: what is in the first milestone, what is deferred, how something should work, what was rejected. Collect these as a short "PM direction" list at the end of Evidence, one line each with its date and `[E#]`. Record each in the PM's own words and include every one you find; do not add your own reading of what supersedes what. When two plainly conflict, the newer wins and the older is noted as superseded; when a later remark only might replace an earlier decision, keep both and flag it for the PM.
- Adjacent signals (a related bug, a nearby request) are context, not confirmation.
- A reach number that was reasoned rather than measured is an *(estimate)*, with how it was reached.

## 5. Fill the gaps

Draft the brief from the evidence, then look at what is still empty or weak: usually the segment, the cost of the workaround, why now, or a fixed constraint. In an interactive run, ask the PM about those gaps only, one at a time, and follow up on vague answers; record answers that have no data behind them as *(PM assertion)*. In a background run, answer from the evidence and the task text labelled *(assumption: from E#)*, and leave the rest TBD.

The Success Signal is qualitative: what a customer would say or do if this worked, plus the baselines that exist today. Targets belong to the PRD.

Discovery is often half done. Write what is known, mark each gap TBD where it sits, and add it to Open Questions with the evidence that would close it (for example "usage of the existing approval screen over 90 days" or "two calls with customers in the large-portfolio segment"). A gap stays a gap; do not fill it with something plausible.

## Gate 1

PASS needs at least one customer problem backed by a real source (meeting, usage data, ticket, sales call, Listen feedback or idea, research) and cited in the Problem Statement. A PM assertion alone does not pass, and a "0 matches" row shows a check, not a problem.

Thin evidence passes with its weakness stated in the Gate 1 line (for example "PASS, thin: one customer call [E1]"), so the orchestrator can judge how far to take the package. Only a problem with no evidence at all fails. On FAIL, tell the PM what is missing and where you looked (interactive), or follow the background rule in the conventions file and stop.

## Done when

- `context-brief.md` exists, each section filled or marked TBD with a reason
- every `E#` row resolves to a source someone else could open or rerun, and the PM direction list holds every dated decision found
- In the Product Today says what customers can and cannot do in the shipped product, or why it could not be checked
- the Gate 1 field is filled
