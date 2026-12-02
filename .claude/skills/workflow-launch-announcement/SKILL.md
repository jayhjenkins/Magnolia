---
name: workflow-launch-announcement
description: Use when creating internal product launch announcements - gathers information from PRDs and user input to write customer-centric feature launch communications for internal teams
---

# Launch Announcement

An internal announcement of a shipped feature or experiment, for cross-functional teams (product, eng, design, data, sales, CS, marketing, leadership). Not for external comms (press releases, blog posts) or pre-launch teasers.

Target length: about one screen. Readers skim it in a channel, so cut detail before adding sections; the PRD holds the rest.

## Sources

Read before writing: the feature's PRD (`datasets/product/packages/{YYYY}/{slug}/PRD_*.md`), related roadmap files (`datasets/product/roadmaps/`), and meetings about the feature (`context-search`, meetings collections). The PRD supplies background, the customer statement and planned metrics; meetings tell you what actually shipped, rollout status and who worked on it.

## Missing information: mark it TBD

Never fabricate numbers, names, metrics, links or success stories. When something isn't in the sources or the task:

- If the operator is in the session and the gap changes the announcement (what actually shipped, rollout scope), ask.
- Otherwise write it as `[TBD: what's needed]` inline and keep going. Optional sections with nothing real behind them (Early Success Story, Resources) are omitted rather than padded.
- Where the PRD and later evidence disagree about what shipped, go with the later evidence and flag the difference as TBD-confirm.

Finish with one italic line listing the sources used and noting that `[TBD]` items need team input before it goes out. In the card comment, list the TBDs.

## Format (follow this section order exactly)

**1. Launch Title**
`[emoji] [Org/Team name] launches [Feature name] [short descriptor] [emoji]` (e.g. `:rocket:`, `:sparkles:`, `:chart_with_upwards_trend:`).

**2. Context & Overview** (1-2 paragraphs)
Short history of the problem, how it affected customers, what this launch changes and why it matters. Customer-first: their pain, not the tech. Source from the PRD background.

**3. Customer Problem** (from the PRD's customer statement)
```
I AM [who the customer is]
I AM TRYING TO [their goal]
BUT [what's blocking them]
BECAUSE [root cause]
WHICH MAKES ME FEEL [emotional impact]
```

**4. What Was Launched?**
- 1-2 sentence summary: GA / beta / experiment, and who is exposed.
- Bullets for key components: what it is, how it works (high level), why it matters for customers.
- **Where it shows up** in the product.
- **Coming soon** items with timeframes.

**5. From → To (value shift)**
```
- [Old state] → [New state]
```

**6. How Will We Define Success?**
```
- [Metric description]
  - Baseline: [value and unit]
  - Target: [desired value and % change]
```
Actual values only; `[TBD]` where a baseline or target isn't set.

**7. What's Next?**
Current status (experiment, phase 1, etc.), what is being monitored, future phases or related initiatives, dependencies. Then one line per team that has to act, `**{Team}:** what you do now` (for example sales, success, support, services); a team with nothing to do is left out.

**8. Early Success Story** (optional)
2-4 sentences of real, observed customer impact, sourced. Omit if there is none.

**9. Shout Outs & HUGE THANKS**
A short paragraph on the cross-functional effort, then people grouped by function: Product, Design, Engineering, Data Science/Analytics, PMM, Sales/CSM/Support, Trust & Safety/Policy/Legal, Leadership/Sponsors, Special thanks. Only names the sources support.

**10. Resources** (optional)
Demo videos, internal docs, FAQs, playbooks, enablement. Real links only; never placeholder URLs.

Style: markdown, bold section headers, blank lines between sections, bullets where shown, light work-appropriate emojis. Tone clear, confident, customer-first, appropriately celebratory; "we" for the team, "our customers" for users.

## Output

`datasets/product/launch-announcements/{YYYY}/launch-{feature-slug}.md`. Iterating edits that file in place.
