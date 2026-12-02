# Run Decisions: {Feature name}

**Run mode:** {interactive / background}
**Last run:** {YYYY-MM-DD}, phases {n to n}

<!--
Reader: the PM, first thing after a run; then whoever resumes it with /ship-it --resume. Written by the orchestrator in both run modes and revised in place on every run (the run-mode contract is in templates/README.md).
Great: the PM can clear every parked decision in one sitting, because each has a recommendation and a link to where it lands. Adequate: everything is recorded, but the PM has to hunt for what needs them.
Length: as short as the run allows; one line per item.
Italic notes are guidance and do not appear in the finished file.
-->

## Decide First

*PM-owned decisions the run could not make: proposed in place as (proposed) and listed here in phase order. /ship-it --resume walks this table. Park only real PM calls, normally no more than six; what the agent can reasonably decide, it decides and logs under Assumptions Taken. A question that lives in the PRD's Open Questions is parked as a link to its OQ-n, not restated here.*

| ID | Phase | Decision | Recommendation | Why | Where | Status |
|----|-------|----------|----------------|-----|-------|--------|
| D-1 | {n Name} | {the question, or "See OQ-n"} | {the proposed answer} | {one line} | [{file, section}]({file}#{anchor}) | Parked |

## Assumptions Taken

*Assumptions and agent decisions worth knowing: slug, evidence sources used or unavailable, labelled business-case assumptions, and similar. On a rerun or resume, also what was carried forward from older files and what was dropped or turned into a question, with why.*

| Phase | Assumption or decision | Basis | Where |
|-------|------------------------|-------|-------|
| {n Name} | | | |

## Red-Team Fixes

### Applied

| Finding | Where in the PRD | Change (one line, so it can be reverted) |
|---------|------------------|------------------------------------------|
| RT-n | | |

### Not applied

| Finding | Reason |
|---------|--------|
| RT-n | {over-engineering, speculative, already covered, or false premise} |

## PM Answers

*Interactive runs only: what the PM decided, and where it was applied.*

| Question | Answer | Applied to |
|----------|--------|------------|
| | | |
