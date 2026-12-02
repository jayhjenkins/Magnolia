# Red Team Report: {Feature name}

**PRD:** [`PRD_{slug}.md`](PRD_{slug}.md)
**Reviewed:** {YYYY-MM-DD}

**Verdict:** {One line: whether anything blocks Milestone 1, and the single most important fix.}

<!--
Reader: the orchestrator, who applies fixes after a heat check, and the PM, who decides criticals.
Great: only the findings that matter, each checked against product facts (the source code, the PRD, existing behaviour) before it is written, each one the reviewer would defend, each with a fix short enough to paste into the PRD. Adequate: many plausible findings, some resting on premises nobody checked.
Length: usually under ten findings; quality over count. No opening praise. Fixes improve the plan; they do not cut scope.
Severity: critical (harm to users or data, or a milestone cannot ship), major (the experience degrades badly), minor (polish), question (needs the PM).
Italic notes are guidance and do not appear in the finished report.
-->

## Findings

*Ordered critical, major, minor, question.*

| ID | Severity | Where | Finding | Checked against | Fix |
|----|----------|-------|---------|-----------------|-----|
| RT-1 | critical | {R-n, UC-n, Milestone n, or file} | {what is wrong and why it matters} | {the code, PRD text or existing behaviour that confirms it} | {one or two sentences to paste} |

## Harm Scenarios

*Realistic ways the feature could hurt someone: misuse, abuse, privacy, a message sent at the wrong moment. Only those with a real path.*

| Scenario | Who is harmed | Covered by |
|----------|---------------|------------|
| {what happens} | {resident, board, management company, us} | {R-n that already prevents it, or RT-n} |

## Persona Lens

*Read the PRD as each persona from the context brief. One line each, only where someone would struggle.*

- **{Persona}:** {where they would struggle, and why} ({RT-n or OK})

## Consistency Across Documents

| Check | Result |
|-------|--------|
| Press releases promise only what the PRD delivers | {OK or RT-n} |
| FAQ answers agree with the PRD | |
| Every use case has requirements, and every requirement sits in a milestone | |
| Jobs to be done, "Agent can..." requirements and fleet skill drafts agree | |
| Non-goals do not conflict with requirements | |

## Metrics and Instrumentation

| Check | Result |
|-------|--------|
| One primary metric with a formula, a baseline or a method to get one, and a target | {OK or RT-n} |
| Each counter-metric has a threshold that triggers action | |
| Every "Needs: I-n" has an I-row with an owner | |
| Every I-row lands in Milestone 1 or before the milestone it measures | |

## Changelog

| Date | Change | By |
|------|--------|----|
| {YYYY-MM-DD} | Initial review | |
