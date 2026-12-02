---
name: workflow-package-update
description: Use when new input (a meeting transcript, a data pull, a decision, feedback) bears on an initiative that already has a product package - folds it into the package in place, with the PRD as the canonical document, and reports what changed, what did not, and what needs the PM.
---

# Package update

A product package is set up early, often while discovery is still under way, and then kept current as meetings happen and data comes in. This skill is the one way to fold new input into it, so any session or worker leaves the package in the same shape. Package layout, IDs, labels and the run-mode contract are in `datasets/product/templates/README.md`; read it first.

**Readers.** Engineers, designers and go-to-market staff read the PRD as the current truth; the PM reads your report to see what moved. A great update changes exactly what the input changes, cites it, and leaves a reader who skips the changelog with a correct PRD. An adequate one is accurate but makes the PM diff the file to find out what happened.

## 1. Find the package

Packages live in `datasets/product/packages/{YYYY}/{slug}/`. Match by slug and by meaning, because the same work is often named differently in a meeting than in the folder. If two packages could fit, or none clearly does, ask (interactive) or raise it on the task and stop (background); do not create a package here. Starting a new one is `/ship-it`.

Read the PRD, `run-decisions.md` and the context brief's Evidence table before reading the input, so you judge the input against what is already settled.

## 2. Work out what the input changes

Read the input for what bears on this initiative, and sort each point:

- **Evidence**: a new fact, number or customer report. Add it to the context brief's Evidence table as the next `E#`, then cite it where it matters.
- **Use case or requirement**: a need the PRD lacks, or one stated wrongly.
- **Milestone scope**: something that moves between milestones or changes what Milestone 1 must prove.
- **Metric**: a baseline now known, an instrument that exists or does not, a target the PM set.
- **Open question answered**: close the OQ and apply the answer where it lands.
- **Parked decision made**: mark the `D-n` decided in `run-decisions.md` and remove the *(proposed)* label where it was applied.
- **New uncertainty**: becomes an open question or tracked assumption.

Also note what the input touches but does not change, and why. That goes in the report, so the PM can see you considered it.

Judgment calls:

- A brainstorm or one person's idea is not a requirement. Record it as an open question or tracked assumption unless the PM decided it.
- One customer's input is one data point. It can add evidence or raise a question; it rarely changes scope by itself.
- If the input contradicts a decision the PM already made (in `run-decisions.md` PM Answers, a decided `D-n`, or a changelog line), raise the conflict and leave the decision in place.
- Changes to PM-owned decisions (target segment, launch size, Milestone 1 scope, metric targets) follow the run-mode contract: ask when interactive; in the background write the proposal in place marked *(proposed)* and park it as a new `D-n`.

## 3. Edit in place

- Edit the PRD section by section where the input lands. Never rewrite it wholesale or start a new copy.
- Keep IDs stable. New items take the next number in their sequence; a dropped item is struck through or marked dropped, never renumbered or reused.
- Stay within the PRD template's length target by replacing superseded text, not appending beside it.
- Touch other package files (press releases, FAQ, fleet skill drafts, business case) only where they would now be wrong. The PRD wins when files disagree.
- Leave the status as it is unless the PM says otherwise; an update does not make a Drafting PRD Actionable.
- Add one changelog row: the date, what changed in a few words, and the source (meeting file name, data pull, or "PM decision").
- In `run-decisions.md`, update decided items, add new parked decisions, and log assumptions taken. Set **Last run** to today with "package update".

## 4. Report

Short, plain, three parts:

- **Changed**: each edit in a line, with its ID and section.
- **Not changed**: what the input raised that you left alone, and why.
- **Needs the PM**: conflicts with recorded decisions, new parked decisions, and open questions only the PM can answer.

In a background run, put the report in the task's completion comment and raise any conflict with a recorded PM decision on the task as well.
