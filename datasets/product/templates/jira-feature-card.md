# Jira Feature card: shape and guidance

This file describes the description of the Jira Feature that phase 8 drafts; it is not a package file. The card is the shared record of the initiative for everyone who cannot see the package, so it stands on its own: no link to a document is needed to understand it.

**Readers and what each needs.**

- **An executive** reads the opening paragraph and stops. It must say what this is, who it is for and the outcome we expect.
- **A customer success manager or salesperson** needs to know what customers will be able to do, why they asked for it, how it arrives, what a customer has to do to get it, and what they can and cannot say yet.
- **Engineering and design** need the scope of the first milestone and what is still open. Detail lives in the PRD and the spec system; the card orients them.

**What great looks like.** A CSM can answer a customer's "what is this and when do we get it?" from the card alone, and an executive can repeat the first paragraph in a meeting. Adequate lists requirements nobody outside the team can read.

**Length.** About 300 to 500 words. Shorter for a small feature; cut a section that has nothing to say rather than filling it.

## Shape

Use exactly these headings, at this level (`####`), with short paragraphs and flat bullets. Jira renders headings, paragraphs, flat bullets and bold; it does not get tables, nested bullets or numbered lists from this draft.

```markdown
{Opening paragraph, no heading: what this is, who it is for, and the outcome we expect, in two or three sentences. From the one-pager's outcome and the PRD's summary line.}

#### Why it matters
{The customer problem in the customer's words, and what the management company gains. One short paragraph. One customer quote or number if the evidence has a strong one.}

#### What customers will be able to do
- {Each in-scope use case as one plain sentence: who does what, and what they get. Three to six bullets.}

#### How it ships
- **{Milestone 1 name}:** {what a user can do when it lands; first audience}
- **{Milestone 2 name}:** {one line}
- **Not included:** {the one or two exclusions a customer is most likely to ask about, with the reason}

#### What the first milestone must do
- {The Milestone 1 requirements that matter most, in plain language, each with how we will know it works. Four to seven bullets. Group small requirements; leave out internal plumbing.}

#### How we will know it worked
- **Goal:** {the primary metric and its target, in words, e.g. "40% of boards send at least one message within 90 days of launch"}
- **Watching for:** {the counter-metric, in words}

#### For customer teams
- **Launch size:** {Notify / Show / Enable}: {why, in customer terms}
- **Customer setup:** {what a customer must do to get it, or "none"}
- **What to tell customers now:** {what is safe to say today; what is not yet decided}
- **Expect questions about:** {the two or three things customers will ask, with the short answer or "being decided"}

#### Still open
- {Each open question that blocks Milestone 1, in one line, with who owns it by role. "None" if there are none.}
```

## Guidance

- Everything comes from the package: the PRD first, then the one-pager, the internal press release and the FAQ. Nothing new is decided on the card.
- Write for someone who has never seen the package. No package IDs (R-n, UC-n, M-n, OQ-n, E#), task IDs, local paths, file names or transcript names; no people's names; roles instead.
- Anything the PRD marks *(proposed)* is written as proposed, and anything TBD is written as TBD. Do not turn an open item into a commitment.
- No calendar dates in the text; the Feature's GTM and EA date fields carry dates. Milestone order is enough.
- Customer names appear only where the PRD names them as evidence and it is appropriate for an internal audience.
- Plain language in the customer's terms, full sentences, no internal jargon or code names.
