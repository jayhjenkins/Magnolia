---
name: context-meeting-synthesis
description: Use when extracting product signals from meeting transcripts - systematically identifies asks, problems, quotes, and evidence across time windows with customer attribution
allowed-tools: Read, Grep, Glob, Bash
---

# Meeting Synthesis

Pull product signals (asks, problems, quotes) out of synced meeting transcripts, attributed to the right speaker and customer. Used by cs-prep, context briefs, PRD and strategy work, and any task that needs customer evidence.

## Where meetings live

- `datasets/meetings/{domain}/YYYY-MM/YYYY-MM-DD_HH-MM_{title}[_{id8}].txt`. Domains: `customer`, `product/<area>` (one folder per squad), `leadership`, `strategy`, `general`, `recruiting`. Each maps to a qmd collection (`meetings_customer`, `meetings_product`, ...; see `context-search`).
- YAML frontmatter: `title`, `date`, `duration_minutes`, `domain`, `participants`, `participant_emails` (only some participants), `otter_id`, sometimes `transcript_provider`. There is **no** `customer`, `type` or `tags` field: infer the customer from the title and from participants who are not on the operator's company email domain (the domain of `email` in `profile/profile.yaml`).
- Body: a `# Title` line, a `Date:` line, then `[HH:MM:SS] Speaker: text` lines. There are no summary or action-item sections; work from the transcript itself.
- Window by the `date` in the frontmatter or filename. If the task gives no window, pick one that fits the ask and state it.

## Finding the right meetings

Search qmd first (`context-search`): people describe problems in their own words ("it takes forever to get the board to approve"), so keyword grep misses most of them. Use hyde/vec queries for the theme, lex for customer or feature names, then Glob the domain folders for the window if you need completeness (e.g. every customer call this month). Read the transcript span around each hit, not just the snippet.

## Signal types

- **Asks**: explicit requests for a capability or change ("we need", "can you", "it would be great if"). Capture what, why (business impact), who, when.
- **Pain points**: friction, workarounds, wasted time, complaints. Capture the impact, how often, who feels it.
- **Onboarding / setup friction**: what step, how long it took, whether it got resolved.
- **Integration gaps**: a system they can't connect or data they can't move, and the current workaround.
- **Performance**: what is slow or fails, at what scale, and the effect on usage.
- Bugs in shipped code go to the issue tracker, not into a signal cluster; note them separately if the task cares.

Group related signals into themes and say how many distinct customers raised each, and how recent. Counts and recency are the evidence; no scoring formula.

## Attribution (who said what)

The operator's standing preference: attribute carefully and never conflate speakers.

- A quote or point belongs to the person who said it. Re-read the transcript line before crediting anyone. Don't merge points from different speakers into one bullet credited to one person.
- Keep customer voice separate from internal voice. An internal person (company email domain, or known colleague) restating, paraphrasing or proposing something is not a customer ask. An idea the operator or a colleague floated and a customer agreed with is "proposed by us, customer agreed", not "customer requested".
- Speaker labels come from the transcription service and can be wrong or bare (a phone number, a username, "Speaker 2"). When the label is ambiguous, say so ("an attendee from <customer>") rather than guessing a name.
- Quotes are verbatim. If you paraphrase, don't use quote marks.
- Every signal carries: speaker (and their side: customer or internal), customer/account, meeting date and title. Reference meetings by date, title and attendees, not by local file path, in anything that leaves the workspace.

## Other sources

For Pendo Listen feedback, see `context-pendo-analytics`; for Gong calls and Zendesk tickets, `context-databricks-analytics`. Keep each signal's source labelled so meeting evidence and ticket or feedback volume aren't blended into one count.
