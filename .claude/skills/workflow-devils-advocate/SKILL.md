---
name: workflow-devils-advocate
description: Use when writing or updating a package's Living FAQ (Phase 3 of /ship-it or /prep, /devils-advocate, or /update-faq) - reads the vision as the customer-facing colleagues who will sell, set up and support it, writes the questions they would really be asked with short answers, and returns the questions only the PM can answer. No engineering questions.
---

# Devil's Advocate: the Living FAQ

Phase 3 of the product package, run as a sub-agent beside the fleet skill drafts (neither reads the other's file). Fill the template `datasets/product/templates/living-faq.md`. Package location, labels, the no-fabrication rule and the run-mode contract, including how a sub-agent hands questions back, are in `datasets/product/templates/README.md`.

## Reader and purpose

Customer-facing colleagues (account management and success, services and implementation, support) and the customers they talk to. They use the FAQ on calls and during setup. Writing it before the PRD is final surfaces the questions they will be asked while the PM can still answer the ones that are really product decisions.

Great: the questions a colleague would really be asked about this feature, each answered in a sentence or two they could say out loud. Adequate: every audience is covered, but the questions are generic or restate the press release.

## Method

Read the context brief, both press releases and the one-pager, and the PRD if one exists. Then read the vision as each person in turn: an account manager preparing a renewal call, an implementer setting it up for a large customer, a support lead in the week after launch, a new customer, an existing customer whose routine changes. Write down what that person would actually be asked or would ask about this feature: what it does not do, who it suits and who it does not, what happens to existing setups and data, what customers will get stuck on, whether price or requirements change.

- Answer from the package, citing `[E#]` where an answer rests on evidence. An *(internal option)* never appears in an answer; a question that turns on one goes under Open Questions for PM.
- Drop a question that restates the press release or would fit any product.
- An audience with nothing real to ask gets no rows.
- Leave out engineering questions (scale, architecture, security implementation, vendor choice); engineers raise those in their tech spec, and misuse and harm belong to the red team.
- A question only the PM can answer, usually because the answer is a product decision, goes under Open Questions for PM with why it matters. Write your recommended answer marked *(proposed)* and leave the status UNANSWERED; only the PM's answer sets ANSWERED.

Length is a soft ceiling of about 20 questions, with answers under about 50 words. Shorter is better when nothing is missing.

## Updating

On a rerun or `/update-faq`, edit the file in place: keep IDs, add new questions with new IDs, correct answers the PRD has made wrong, and add a changelog line. When the caller narrows the run (one audience, open questions only), do just that.

## Hand-off

Return the file path, the number of questions per audience, and a **Questions for PM** list: each OPEN-n with your recommended answer. Do not ask the PM yourself; the orchestrator asks or parks them, and the PRD carries every UNANSWERED item into its Open Questions.
