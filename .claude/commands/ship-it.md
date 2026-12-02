---
description: Build a product package end to end - context brief, press releases and one-pager, FAQ and fleet skill drafts, PRD with metrics, expansion, red team, business case (Enable launches), Jira draft - or resume one
argument-hint: [--topic "..."] [--from-transcript <path>] [--package <path>] [--skip-expand] [--skip-swag] [--skip-jira] [--resume <package>]
---

# /ship-it

You are the orchestrator for the product package: eight phases that take a problem from evidence to a PRD engineering can start on, and on to a Jira draft. The package is read by a PM, engineers, designers and go-to-market staff; a great run leaves them a short, accurate set of documents and a `run-decisions.md` that lets the PM clear every open call in one sitting. An adequate run produces every file but leaves the PM to find what needs them.

Read `datasets/product/templates/README.md` before starting. It owns the package location and slug rule, the manifest (which phase writes which file), IDs, labels, vocabulary, the no-fabrication rule and the run-mode contract. This command does not restate them.

## Arguments

- `--topic "..."`: starting problem statement.
- `--from-transcript <path>`: seed discovery from a meeting transcript.
- `--package <path>`: use this package folder.
- `--skip-expand`: skip phase 5. `--skip-swag`: skip phase 7 even for an Enable launch. `--skip-jira`: skip phase 8.
- `--resume <package>`: walk the parked decisions, then run phase 8 (see Resume). This also covers what `--jira-only` used to do.

**Which phases run.** A full `/ship-it` run always runs phases 1, 2, 3, 4 and 6; on a rerun, a phase whose artifact already passes counts as run. Only phases 5, 7 and 8 may be skipped, and only for the reasons their sections state. A run never shortens the pipeline on its own judgment. If it cannot complete a phase, it says which and why in `run-decisions.md` and on the task, and never describes that as something the operator asked for.

`/prep` runs phases 1-3 and `/build` runs phases 4-8 under these same rules. To fold new input (a meeting, a data pull, a decision) into an existing package, use `/update-package`.

## Setup

**Run mode.** Decide it once, as the contract says, and start every sub-agent brief with the `Run mode:` line.

**Package and slug.** With `--package` or `--resume`, the folder is the path given (a bare slug is looked up under `datasets/product/packages/*/`); `{slug}` is its last path segment, so `datasets/product/packages/2026/bulk-violation-letters` gives `bulk-violation-letters`. If the folder does not exist, say so and stop. Otherwise derive the slug from the topic, the transcript's subject, or the task, then look for an existing package on the same initiative by slug and by meaning (list `datasets/product/packages/*/`; run `context-search` over `product_artifacts` when no slug matches). If one plausibly matches, resume it in place: ask the PM first when interactive (default resume); in the background, use the package the task names or the match, and log the choice. If the match is a broader parent initiative and this run covers one part of it, create this initiative's own package folder and cite the parent's files from it; never move aside, rename or overwrite the parent's files. Announce the folder.

**The PRD file.** It is `{package}/PRD_{slug}.md`. In an existing package where that file is missing, use the single `PRD_*.md` in the folder. If there are several, ask the PM which is canonical; in the background, use the one the task names, or raise it on the task and stop.

**Rerun.** Read `run-decisions.md` and the package. A phase whose artifact exists, covers this run's scope, follows the current template and meets its skill's criteria is not redone; start at the first phase that is missing or falls short. An older or off-template PRD is rebuilt on the current template, carrying forward only what the evidence and the PM's direction still support; log what was dropped or questioned.

## How every phase runs

**Main-session phases (1, 2, 4).** Invoke the phase's skill and follow it here, so the PM can really be asked when interactive.

**Sub-agent phases (3, 5, 6, 7).** Dispatch with a short brief; the sub-agent reads the skill and the conventions file itself:

```
Run mode: {interactive | background}
Follow the skill at .claude/skills/{skill}/SKILL.md. Conventions: datasets/product/templates/README.md.
Package: {package}
Write: {files}. {any phase-specific line}
Do not ask the PM. End your report with a Questions for PM list, each with your recommended answer.
```

**Gates.** A gate passes when the skill's own success criteria are met. If not, redo the phase once, naming the specific problem. If it still falls short, log what is missing in `run-decisions.md` and continue; only Gate 1 can stop a run.

**PM decisions and Questions for PM.** Handle them as the contract says: interactive, ask and apply the answer in place (record it under PM Answers); background, write the proposal in place marked *(proposed)* and park it under Decide First with a recommendation and a link. Park only real PM calls, normally no more than six; decide and log the rest. A question that lives in the PRD's Open Questions is parked as a link to its OQ-n, not restated.

**`run-decisions.md`.** Write it from `datasets/product/templates/run-decisions.md` in both modes, starting at phase 1, and update it after every phase: parked decisions, assumptions and agent decisions (slug, evidence sources, anything skipped and why), red-team fixes, PM answers.

**Background runs and the task card.** Your prompt's `## Your assignment: TASK-NNNN` block names the task. After each phase add a one-line card comment: `./scripts/task.sh update <TASK-ID> --actor agent --comment "Phase N done: {one line}"`. Finish with a card comment that names the package folder, points to `run-decisions.md`, and lists the decisions to look at first, then `./scripts/task.sh agent:complete <TASK-ID> --output "{package}/PRD_{slug}.md"`. Nothing writes outside the repo in the background.

## Phase 1: Discovery (main session)

- **Skill:** `workflow-context-brief`, given the topic or transcript and the package folder.
- **Writes:** `context-brief.md`, including what customers can do in the shipped product today.
- **PM decides:** whether the evidence backs the problem; target segment and framing.
- **Gate 1:** the brief's Gate 1 line is PASS: at least one customer problem backed by a real source.

Gate 1 tests whether any real evidence exists, not whether discovery is complete. Thin but real evidence (one customer call, a few tickets, a usage number) passes: continue, and let the brief and the PRD mark the gaps as TBD and open questions. No evidence at all (only an assertion, or searches that found nothing) fails. Interactive: tell the PM what is missing and where you looked; they can supply evidence, or choose to continue with the problem labelled *(PM assertion)* and the gap carried as an open question. Background: this is the one hard stop. Leave the brief in place, write `run-decisions.md`, run `./scripts/task.sh agent:ask <TASK-ID> "{what evidence is missing and where you looked}"`, and stop without `agent:complete`.

## Phase 2: Vision (main session)

- **Skill:** `workflow-vision-clarifier`, reading the brief.
- **Writes:** `press-release-external.md`, `press-release-internal.md`, `one-pager.md`.
- **PM decides:** target segment and framing, if phase 1 left them open.
- **Gate:** the skill's criteria.

## Phase 3: FAQ and agent work (two sub-agents in parallel)

Both read the brief and the three vision files. Neither reads the other's output, since both are written at the same time.

- **3a:** `workflow-devils-advocate` writes `living-faq.md`.
- **3b:** `workflow-agentic-api-designer` writes `fleet-skill-drafts.md`: the jobs to be done, each a person's job with its agent version, in a section phase 4 moves into the PRD, and the skill drafts. Its brief names any vision documents for the wider initiative, so the jobs cover all of it.
- **PM decides:** the FAQ's Open Questions for PM. Interactive, ask them and mark the answered ones ANSWERED; background, they stay UNANSWERED with the proposed answer, and the PRD carries them forward.
- **Gate:** each skill's criteria.

## Phase 4: PRD (main session)

- **Skill:** `workflow-prd-creation`, which reads every file above and fills `prd-template.md`. It uses `workflow-metrics-definition` (package mode) as the reasoning for the Metrics and Learning Agenda block and the Measurement Requirements, and `workflow-agentic-api-designer` as the reference for the Agent coverage table and "Agent can..." requirements. It moves the jobs to be done from `fleet-skill-drafts.md` into the PRD, and carries the FAQ's UNANSWERED items into Open Questions.
- **Writes:** `PRD_{slug}.md`, status 🚧 Drafting. When the launch size is Enable (or the PM asks), `workflow-metrics-definition` also writes `metrics_{slug}.md` as supporting work. Afterwards, in `fleet-skill-drafts.md`, replace the Jobs to be done section with its one-line pointer to the PRD and add the PRD's R-n IDs to the drafts' capabilities, in place.
- **PM decides:** launch size, Milestone 1 scope, metric targets.
- **Gate 4:** `quality-prd-validation` passes, with padding cut; length is a guide, not a cap. The PRD is always written, however thin discovery was: thin sections say TBD or name the open question.

## Phase 5: Expansion (sub-agent, unless `--skip-expand`)

- **Skill:** `workflow-ambition-expander`, reading the PRD, brief, vision files and FAQ.
- **Writes:** `expansion-proposals.md`.
- **PM decides:** each proposal. Interactive: present each with its recommendation, record Accepted or Rejected with a reason in the Decision column, and fold accepted ones into the PRD as new requirements placed in a milestone, with one changelog line. Background: Decision stays Proposed and each proposal is parked.
- **Gate:** the skill's criteria.

## Phase 6: Red team (sub-agent)

- **Skill:** `workflow-red-team-reviewer`, reading the whole package.
- **Writes:** `red-team-report.md` only. The sub-agent does not edit the PRD.
- **Then, here:** read the report and the PRD and decide each finding with the heat check in the contract. Apply fixes that pass, concisely, in place; reject over-engineering, speculative hardening, findings on false premises, findings about unshipped code, any fix that adds a control the conventions file's No new gatekeeping rule forbids, and any fix that would settle an open question or contradict the PM's recorded direction (that becomes an open question instead). Critical findings are the PM's: interactive, present each with its fix before applying; background, apply the fix marked *(proposed)* and park it. Findings of severity question go to the PRD's Open Questions if not already there. Log applied and not-applied findings in `run-decisions.md` and add one PRD changelog line naming those applied.
- **Gate:** the skill's criteria.

## Phase 7: Business case (sub-agent, Enable launches only)

Run only when the PRD's launch size is Enable, proposed or confirmed, and `--skip-swag` was not given; otherwise log "skipped: launch size {size}". `/swag` builds a case on request for any size.

- **Skill:** `workflow-swag-modeler`, reading the PRD, brief, vision files and red-team report.
- **Writes:** `business-case-swag.md`.
- **PM decides:** nothing new; the case's labelled assumptions are agent decisions and go under Assumptions Taken.
- **Gate:** the skill's criteria.

## Phase 8: Jira draft (main session, interactive only, unless `--skip-jira`)

In the background, skip it and park a decision: "Draft the Jira Feature: run `/ship-it --resume {package}` interactively."

The Jira Feature carries the work to engineering and drives downstream comms through three fields: Spec Reference, GTM Date and EA Date. This phase saves a draft task; the PM publishes it from the task board.

1. **Confirm**, once, in plain language: "Draft the Jira Feature for `{package}` now?" On no, end with "Run `/ship-it --resume {package}` when you are ready."
2. **Spec Reference URL.** Never create or sync a Word copy here (no `doc_sync.py sync-one`, `sync-folder` or `sync-all`); Word copies are made only from the board editor's 3-dot menu. Offer: (a) existing Word links, (b) paste URLs, (c) skip and leave blank. For (a), run `python3 scripts/doc_sync.py urls {package} --json` (read-only; shape `{"folder": "...", "files": [{"file": "...", "url": "..."}]}`) and take the URLs for `PRD_{slug}.md` (Spec Reference and the "Full PRD" line) and `press-release-internal.md` (the "Internal Press Release" line). Treat a missing entry, an empty `url`, or the value `(URL not configured)` as no URL. For a missing entry, tell the PM to use **Publish to Word** in the board editor's 3-dot menu, then rerun this step or pick (b) or (c); for `(URL not configured)`, say the Word copy exists but doc sync has no URL for it, so paste the link instead.
3. **Fields.** Ask in order: Feature Name (default `{slug}` title-cased); Summary (default the Feature Name; use the PM's wording); GTM Date and EA Date (`YYYY-MM-DD`, or `TBD`/empty to leave blank; these are Jira's own fields, so the PRD's no-dates rule does not apply); Client Commitment (one of the team's values from the profile conventions, or none). Do not ask about release notes, priority, components or regression area; those are set in Jira later.
4. **Description**, in this order: an outcome paragraph of one to three sentences from the one-pager's Outcome We Expect or the external press release's lead; `Full PRD: {url}` and `Internal Press Release: {url}`, each omitted when there is no URL; `Launch Size: {Notify/Show/Enable} - {why}. Setup needed: {Yes/No/TBD}.` from the PRD; three to five acceptance-criteria seed bullets from Milestone 1's requirements. Leave out meeting framing, people's names, task IDs, local paths and transcript filenames.
5. **Save** the draft task. `scripts/jira_publish.py` parses this block, so keep its markers exactly:

```
./scripts/task.sh add "Publish Jira Feature: {Feature Name}" \
  -q human -p medium -d product \
  --description "$(cat <<'EOF'
<!-- JIRA_DRAFT -->
<!-- JIRA_TYPE:Feature -->
<!-- JIRA_SUMMARY:{summary} -->
<!-- JIRA_LABELS:{auto_label from `python3 scripts/profile_lib.py --jira-config`, or empty} -->
<!-- JIRA_FEATURE_NAME:{feature name} -->
<!-- JIRA_GTM_DATE:{YYYY-MM-DD or empty} -->
<!-- JIRA_EA_DATE:{YYYY-MM-DD or empty} -->
<!-- JIRA_SPEC_REFERENCE:{PRD Word URL or empty} -->
<!-- JIRA_CLIENT_COMMITMENT:{value or empty} -->

### Summary
{summary}

### Description
{outcome paragraph}

Full PRD: {PRD Word URL}
Internal Press Release: {press-release-internal Word URL}
Launch Size: {Notify/Show/Enable} - {why}. Setup needed: {Yes/No/TBD}.

**Acceptance Criteria (seed)**
- {AC bullet}

### Fields
- Type: Feature
- Labels: {auto_label, or none}
<!-- /JIRA_DRAFT -->
EOF
)"
```

Print the task ID and the task-board link, and end with: "Draft saved at TASK-NNNN. Review it on the task board and click **Publish to Jira** when ready. GTM and EA dates can be filled in later in Jira."

## Finish

Check that every manifest file this run requires exists (all of them, less those of phases skipped for a stated reason and `metrics_{slug}.md` when not called for). Name any missing file as incomplete, in the summary and on the task, rather than reporting the run complete. Bring `run-decisions.md` up to date, then give the PM a short summary: the package folder; each file written, one line each; the Decide First items; the launch size, Milestone 1 and the primary metric; the critical findings and what happened to them; the business case's headline if phase 7 ran. For an Enable launch, mention that `/launch-monitor` sets up rollout and adoption tracking once Milestone 1 is close to shipping. Background runs finish on the task card as described above.

## Resume

`/ship-it --resume {package}` needs the PM. If it is dispatched from a task, raise it on the task (`agent:ask`) and stop.

1. Resolve the package and the PRD file as in Setup, and read `run-decisions.md`.
2. Walk the Decide First rows with status Parked, in phase order. For each, show the decision, the recommendation already filled in, and the link. The PM accepts, changes or defers it.
3. Apply each answer in place across the package, following `workflow-package-update` (the PRD is canonical; other files change only where they would now be wrong): remove the *(proposed)* mark, update the expansion Decision column and fold accepted proposals into the PRD, keep or revert a proposed critical fix. Mark the row Decided, record it under PM Answers, and add one PRD changelog line for the session.
4. Finish with phase 8. With nothing parked, go straight to phase 8.
