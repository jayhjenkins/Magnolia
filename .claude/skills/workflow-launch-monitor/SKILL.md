---
name: workflow-launch-monitor
description: Use when shipping a feature and you need to set up launch monitoring — builds two HTML pages in the feature's package. Rollout health (do-no-harm) validates Pendo tagging, baselines, computes the observations needed for significance, and tracks it with a recurring /loop check. The adoption scorecard takes the PRD's adoption/outcome metrics, baselines them, and schedules a Schedules (cron) refresh that leaves a review card each period.
allowed-tools: Read, Grep, Glob, Bash, Agent, Write, Skill
---

# Launch Monitor

Two parts, two pages, both in the feature's product package:

| Part | Question | Page | Refreshed by |
|---|---|---|---|
| **A - Rollout health** (Phases 1-8) | Is it doing harm? Did the goal metric clear its bar? | `rollout-monitor_<slug>.html` | `/loop`, until target N |
| **B - Adoption scorecard** (Phases 9-13) | Is it being adopted, and is it moving the outcomes the PRD promised? | `adoption-scorecard_<slug>.html` | a Schedules (cron) job, until the target date; each run leaves a review card |

Each page is rendered from a JSON data file next to it (`rollout-monitor_<slug>.json`, `adoption-scorecard_<slug>.json`) by `scripts/launch_monitor_lib.py render`. The data file is the source of truth; **never hand-edit a page** - change the data and re-render. The renderer builds only from the operator's Visual style (`profile/voice/html.md`) and meets the `context-html-artifact` contract, so the pages need no design pass.

## Purpose

Every feature launch needs an answer to two questions once it ships: is it doing harm, and is it working? This skill sets up a rollout monitor that answers both — a goal metric to prove the feature is succeeding, one to three do-no-harm metrics to catch a regression early, a verified (not assumed) Pendo instrumentation baseline, a calculated sample size and duration so "enough data" is a number decided in advance rather than a vibe, and a recurring check that tracks it and calls the result once that number is hit.

This skill exists because of a real incident: a Home rollout's ARC-conversion funnel read 0% for two straight days before anyone checked whether the Pendo tag itself was broken. It was — a CSS rule was matching all three choices in a modal instead of just one. Once the tag was fixed, the real conversion rate turned out to be healthy and, with enough accumulated data, statistically better than the old experience. The lesson: never trust a launch metric you haven't verified the instrumentation for, and never call statistical significance on a whim at whatever moment a number happens to look convincing.

## When to Use

- You're about to ship a feature (flagged rollout, phased ramp, or straight launch) and want monitoring set up before or right after it goes live
- You already have monitoring numbers moving and want a properly-calculated sample size / stopping point instead of eyeballing it

**When NOT to use:** a metric already looks wrong and you just need to figure out why — use `quality-pendo-tag-audit` directly for that; this skill invokes it as one phase, not a replacement for it.

## Guiding Principles

1. **Be flexible about Pendo's actual state, not an idealized one.** Real Pendo instrumentation is never perfectly set up. Your job is to pick the best metrics that are actually available or cheaply fixable — not to block the whole process demanding a perfect signal that doesn't exist yet. If the ideal metric isn't there, pick the best proxy and say so plainly.
2. **No mandatory external "required reading."** If a do-no-harm/rollout standard, past baseline doc, or metrics spec happens to exist in this repo for the relevant feature or surface, skim it opportunistically — reusable Pendo IDs, an existing baseline, an agreed threshold are all a head start. But never block on it, never assume it's current, and always be ready to define a sound metric set from scratch using Pendo directly when no such doc exists.
3. **Validate before you baseline.** Every page/feature ID this skill is about to rely on gets checked by `quality-pendo-tag-audit` first. A baseline built on a mistagged element is worse than no baseline at all — it produces confident, wrong conclusions.
4. **Decide the stopping point before you start watching.** Compute the sample size needed for significance up front, and commit to evaluating once at that target — not by re-testing at every periodic check and declaring victory at the first crossing (the "peeking" problem: this inflates the real false-positive rate well above the nominal one).
5. **Part A stays portable; Part B lives on the board.** Rollout health is a data file, a page, and a `/loop` check - no board needed. The adoption scorecard runs weeks to months, so it is a Schedules job on the board (`localhost` task server): each run is dispatched to the `adoption-scorecard` worker and leaves a review card. Say so plainly if the board is not running.
6. **The data file has one shape.** `python3 scripts/launch_monitor_lib.py validate --data <file>` must print `OK` before you render. It enforces the rules below (one goal metric, every baseline stated, a target N, a fixed query recipe per adoption metric).

## Workflow

### Phase 1 — Identify the launch

Read the PRD/spec. `$ARGUMENTS` may be a feature slug or a direct file path.

- If given a slug, first check for an existing product package at `datasets/product/packages/<year>/<slug>/` — this repo's per-feature folder convention (`PRD_<slug>.md`, `one-pager.md`, etc. all live there). Read the PRD, especially its `## Metrics and Learning Agenda` block (the metrics table and Measurement plan) and the Measurement Requirements table (I-rows) under Requirements. These are the launch's metrics as written; use them rather than re-deriving your own.
- If no package is found, ask for the PRD/spec path directly, or ask the user to describe the launch in a sentence if no written spec exists yet.
- Extract: feature name, affected pages/surfaces, primary user action, any cohort/flag info if this is a flagged/phased rollout, and the package's directory path (needed for Phase 6).

### Phase 2 — Determine what to measure

When the PRD has a Metrics and Learning Agenda block, read it as written: **M-1 is the goal metric**, with its formula, baseline and target; **the C-n rows are the do-no-harm metrics**, with their act-if thresholds. You may add this skill's own surface-health metrics for the affected surface (a frustration signal such as rage/dead-click rate, an active-usage floor) with `role: context`, so they inform the read without changing the PRD's commitments. Supporting metrics (M-2, M-3) belong to Part B.

When there is no PRD or it has no metrics block, land on exactly **one goal/objective metric** — usually a funnel step-completion rate or an adoption signal answering "did the thing this feature is for actually get used successfully." Then name **one to three do-no-harm metrics** for the affected surface — typically a frustration signal (rage/dead-click rate) and an active-usage floor.

Either way, pick metrics based on what's realistically available in Pendo for this surface right now, not an idealized list. If a perfect signal doesn't exist yet, pick the best available proxy (a `button:clicked` filter, a page-level frustration rate, time-on-page) and say so plainly in the output rather than blocking on instrumentation that doesn't exist.

### Phase 3 — Validate the metrics (hard gate)

The PRD tells you what to audit: each metric's Source names the event, page, feature or table, and each I-row names an instrument that was to be built or confirmed. Check that every I-row a tracked metric depends on actually exists and matches its name in the PRD; where shipped instrumentation differs from the PRD (a different event name, a different tagging approach) or a required baseline capture never happened, record it as a note and use what actually shipped. For every page/feature ID chosen in Phase 2, invoke the `quality-pendo-tag-audit` skill via the Skill tool to confirm it actually isolates the intended element. **Do not proceed to Phase 4 on an unaudited ID.** Fold the audit's findings into this launch's monitor file (Phase 6) — including any corrections made and whether a cutover needs sequencing per that skill's step 8.

### Phase 4 — Establish baseline

If the PRD's baseline for a metric is a value with its window, or a baseline-capture I-row ran before cutover, start from that. If it says "first full period after Milestone 1" (or similar), there is no pre-launch history by design; say so and treat it as no real historical sample in Phase 5. Otherwise, pull as much recent pre-launch history as is reasonably available for each validated metric — aim for 1 to 3 weeks, adapt to whatever actually exists (a brand-new surface may have none; use whatever comparable window you can find, or note there isn't one). Compute a simple mean and observed range for each. Note day-of-week or hour-of-day patterns only if they'd materially change how you read a partial day's numbers later — don't over-formalize this into a rigid methodology.

### Phase 5 — Compute sample size and estimated duration

**First, check whether a real historical sample exists for the goal metric** — an actual measured rate with a known n behind it (not a guess, not an unvalidated range someone wrote in a PRD). This determines which of two very different things Phase 5 does:

- **A real historical sample exists:** run the two-proportion z-test below, comparing the historical rate against the target/current rate. This legitimately answers "is the new number better than the old one" and is the preferred framing whenever it's available — it's what do-no-harm metrics with real legacy data should also use (see Phase 2/8).
- **No real historical sample exists** (the common case for a brand-new goal metric on a fully-replaced feature — the old system was often never instrumented for it): **do not substitute a hypothesis test against the PRD's target rate as a stand-in.** A one-sample test against a fixed point value (H0: p = target) will reject almost automatically once n is even moderately large, regardless of whether the true rate is close to or far from target — it only tells you the estimate isn't *exactly* equal to the target, which is already obvious from comparing the two numbers directly. It creates false rigor without answering anything useful, and it cannot support any claim about whether the new system is better or worse than the old one (there's no "old one" in the test). Instead: report the current estimate with a confidence interval (`p̂ ± z·√(p̂(1−p̂)/n)`), state plainly whether that interval clears the target, and say explicitly that "improved vs. legacy" is not a claim this data can support. The only sample-size question that remains is "how many observations until the confidence interval is tight enough to act on" (e.g., ±5 points) — not statistical power against an arbitrary constant.

If a real historical sample exists, compute the sample size needed for a **one-sided** two-proportion z-test:

```
n = (z_α + z_β)² × [p1(1−p1) + p2(1−p2)] / (p1−p2)²
```

- **Standard confidence:** α=0.05 one-sided (z_α=1.645), 80% power (z_β=0.84)
- **High confidence** (offer as an option, e.g. before a ramp-to-everyone decision): α=0.01 one-sided (z_α=2.326), 90% power (z_β=1.2816)

This is standard statistics — reason through it directly or run a quick `python3 -c "..."` through Bash for the arithmetic. No separate reference file or persisted script is needed.

Translate the required N into an estimated calendar duration using Phase 4's observed daily volume of the relevant event (e.g. daily count of the modal-open or funnel-entry event this metric is measured on). If no real historical sample exists (the branch above), there is no "required N" in this power-calculation sense — translate the CI-precision sample size instead, and be explicit in the monitor file that this is an estimation target, not a significance-test target.

**This N applies to the goal metric only.** Do not extend it to do-no-harm metrics — they're evaluated against fixed thresholds continuously (Phase 8 note below), not via a one-time hypothesis test, so they don't share the goal metric's N or its stopping point. If a legacy baseline for a do-no-harm metric happens to include a real sample size (not just a mean/range), a two-proportion test against it can usually be run immediately using data already on hand — large legacy samples (weeks of page traffic, thousands of visitors) tend to already be far more powerful than anything the rollout itself will accumulate quickly, so don't invent a waiting period for these either.

**Do not add a calendar floor on top of N unless you can name the specific statistical reason for it** (e.g., known day-of-week seasonality not yet represented in the sample, or the underlying system changed very recently and its stability is still unknown). "Let's be extra safe" or "let's watch a full cycle just in case" are operational instincts, not statistical requirements — if you want to state one as a soft recommendation, label it clearly as separate from the N-based stopping rule, never blended into it as if it were part of the same calculation. A large effect size can make N resolve in hours; that's a reason to double-check the effect size and the data quality, not a reason to reflexively add days.

State plainly in the output: **this is a one-shot evaluation planned for a specific future N.** The whole point of pre-committing to a target is that re-testing at every periodic check and stopping at the first crossing inflates the real false-positive rate above the stated alpha — the recurring check (Phase 7) tracks progress toward N and reports do-no-harm status along the way, but only formally evaluates statistical significance once N is reached (Phase 8). Once N is reached, evaluate immediately — don't hold the verdict for an unrelated calendar target.

### Phase 6 — Write the monitor data file and render the page

Write `datasets/product/packages/<year>/<feature-slug>/rollout-monitor_<feature-slug>.json` into the feature's product package, alongside the PRD (the `<doctype>_<slug>` package convention). If no package folder exists, fall back to `datasets/product/agent-output/YYYY-MM-DD_<feature-slug>-rollout-monitor.json` and say so explicitly. Shape:

```json
{
  "kind": "rollout", "feature": "<Feature name>", "slug": "<feature-slug>",
  "area": "<product area - the page eyebrow>", "launched": "YYYY-MM-DD",
  "launch": {"summary": "...", "surfaces": ["..."], "cohort": "<flag / ramp, if any>"},
  "tag_audit": [{"name": "...", "id": "<pendo id>", "verdict": "Verified|Corrected|Replaced|New only|Broken", "notes": "<finding / correction>"}],
  "metrics": [
    {"key": "goal", "name": "...", "definition": "<one-line formula>", "role": "goal",
     "baseline": "<mean + range, or 'none exists'>", "target": ">= 70%",
     "current": "<display, may carry a CI>", "headline": "<short tile value, e.g. 53.8%>", "n": 0, "status": "Tracking"},
    {"key": "rage", "name": "...", "definition": "...", "role": "dnh",
     "baseline": "...", "target": "<= 5.0% sustained", "current": "-", "status": "Normal"}
  ],
  "stopping_rule": {"target_n": 1234, "basis": "two-proportion|ci-precision", "confidence": "standard|high", "text": "<optional override>"},
  "log": [],
  "notes": [{"title": "<short claim>", "text": "<one or two sentences>", "tone": "amber"}],
  "report_out": {"state": "pending"},
  "history": [{"date": "YYYY-MM-DD", "text": "<what changed and why>"}],
  "appendix": [{"title": "<lesson>", "text": "..."}]
}
```

Allowed values: `role` is `goal` (exactly one), `dnh`, or `context`. Each metric `status` is `Tracking`, `Hit target`, `Breached`, `Normal`, `Short of target`, or `Needs recompute` (the reading can't be trusted yet, e.g. built on a tag later found broken). A tag-audit `verdict` is `Verified`, `Corrected`, `Replaced`, `New only` (no pre-launch history), `Wrong scope` (valid, but matches more than the element this launch needs), or `Broken`. A `tone` is `green`, `amber`, `red`, `blue`, or `muted`.

Where things go, so the page stays readable:
- **Table cells hold values, not explanations.** A baseline cell says `64.9% mean (53.1-77.3%), different method - see note`; the explanation goes in `notes`, which render as callouts under the metrics tables. Retractions and "don't trust this reading" caveats are notes too.
- **`headline`** is the goal metric's big-number tile: 12 characters at most (`53.8%`, not `53.8% (CI 52.1-55.4%)`). Without it the tile uses `current` up to its first parenthetical.
- **`stopping_rule.unit`** names what N counts when it isn't observations (e.g. `complete days`).
- **`reference_tables`** (`[{"title", "head", "rows", "numeric": [column indexes]}]`) hold supporting tables such as a prior-week same-day reference; they render under the metrics.
- **Log rows** may carry a short `note` (e.g. a concentration flag); a Note column appears when any row has one.
- **`report_out.outcomes`** (`[{"name": "<a Phase 8 outcome>", "when": "<the condition>"}]`) lists the pre-committed outcomes while the verdict is pending, so the reader knows what each result would mean before it lands.
- **`history`** records each correction to the monitor (date + what changed and why); **`appendix`** holds lessons worth keeping. Both render at the bottom of the page, out of the reader's way. A log `flag` is `normal`, `elevated`, or `escalate`. A final `report_out.bottom_line` is one of the four Phase 8 outcomes, spelled as there.

Then `python3 scripts/launch_monitor_lib.py validate --data <file>` (must print `OK`) and `python3 scripts/launch_monitor_lib.py render --data <file>`, which writes `rollout-monitor_<feature-slug>.html` beside it. Share the page path.

**Re-running on a feature that already has a monitor** is a targeted correction pass, not a restart: edit the data file and re-render. If the existing monitor is an older `rollout-monitor_<slug>.md`, convert that one file into the JSON shape (carrying every log row across), render it, and leave the `.md` in place - never delete it.

**The page must read like a science report, not a narrative log.** The single biggest failure mode is scattering baseline numbers, targets, and current readings across separate prose sections — a reader has to piece together "was 53% good or bad?" by cross-referencing three places. Every number belongs in exactly one place: a master tracking table. The data file carries these, and the renderer lays them out:

1. **Purpose / launch info** (Phase 1)
2. **Tag audit findings** (Phase 3) — which IDs were validated, any corrections made
3. **Metrics Tracking Table** — the load-bearing artifact of the whole file. One row per tracked metric (goal + each do-no-harm), one column each for:
   - `Metric` (name + one-line definition/formula)
   - `Role` (Goal / Do-No-Harm)
   - `Historical Baseline` (the Phase 4 mean + observed range — or "none exists" stated plainly, never silently omitted)
   - `Target / Threshold` (the actual inequality — `≥70%`, `≤5.0% sustained`, `no change from baseline` — never just a bare number with the direction implied)
   - `Current Value` (latest reading, kept in sync with the Monitoring Log's last row)
   - `Observations (n / target N)` — goal metric only needs this; do-no-harm metrics can show "ongoing" since they're evaluated continuously, not at a single N
   - `Status` — exactly one of: `Tracking` (N not yet reached), `Hit target`, `Breached`, `Normal` (do-no-harm, no breach) — a single word/phrase, not a sentence
4. **Stopping Rule** — a short, explicitly-labeled callout (blockquote or bolded paragraph, not buried in prose) stating the target N (from a real two-sample test if a historical sample exists, or a CI-precision target if not — see Phase 5), confidence tier if applicable, and the sentence: **"Every row in the Metrics Tracking Table and Monitoring Log before that point is progress tracking, not a verdict — no call is made until N is reached."** No calendar floor beyond N unless a specific statistical reason is named (Phase 5).
5. **Monitoring Log** (`log`) — the detailed append-only time-series (raw data supporting the summary table above): `#`, `Time`, one column per tracked metric's current cumulative reading, `Flag`. Rows are only ever added by `launch_monitor_lib record`. This is supporting detail for the table above, not a replacement for it — the table is what a reader checks first.
6. **Report Out** (`report_out`) — the verdict section, always present even before it can be filled in. Before N is reached (`"state": "pending"`) the page shows `N observations needed, <n so far> collected`. Once final, set `"state": "final"`, `bottom_line`, a one- or two-sentence `summary`, and:
   - `questions`: the questions the reader came with, each answered in a word or short phrase first, with the detail after: `{"q": "Are we hitting the 70% goal?", "a": "No", "tone": "amber", "detail": "53.8% (95% CI 52.1-55.4%, n=3,339)."}`. Always cover "Are we hitting the goal?", "Is it better than before?", and "Did it do harm?"; add any question the user asked.
   - `comparison` (optional): a small table when two numbers need setting side by side, e.g. legacy vs current with a "Reliable?" column: `{"title": "...", "head": [...], "rows": [[...]]}`.
   - `next_steps`: the concrete follow-ups, one line each. Once N is reached (Phase 8), fill in: observed N vs. target N, the goal metric's result (significance test result if a historical sample exists, or a plain CI-vs-target comparison if not — never a hypothesis test against the target), a pass/fail line for every do-no-harm metric independently, and one **Bottom Line** (Phase 8's four outcomes).

### Phase 7 — Set up the recurring check

Invoke the bundled `loop` skill via the Skill tool with:
- **Interval:** default hourly, adjusted down (e.g. every 4-6 hours or daily) if the expected daily volume from Phase 4 is low enough that hourly checks would mostly be empty
- **Prompt:** a fully self-contained instruction that, on each fire, tells the agent to: re-read the data file (by path), pull fresh numbers for every tracked metric, write them to a temp JSON file shaped `{"time": "<YYYY-MM-DD HH:MM>", "flag": "normal|elevated|escalate", "metrics": {"<key>": {"current": "<display>", "n": <int, goal only>, "status": "<status>"}}}`, then run `python3 scripts/launch_monitor_lib.py record --data <file> --values <temp>` (appends the log row **and** syncs `current`, `n`, `status` in the tracking table, so the two never disagree) and `python3 scripts/launch_monitor_lib.py render --data <file>`. Compare the accumulated goal-metric observation count against `stopping_rule.target_n`. If the target has been reached, run Phase 8 instead of just recording a row.

`/loop` already handles the session-only-vs-cloud-schedule decision on its own (it asks directly when the interval implies multi-day duration) — don't reimplement that judgment here, just hand it a good interval and a complete, self-contained prompt.

### Phase 8 — Evaluate at target N, then stop

Triggered by a `/loop` fire that finds the accumulated observation count has reached the target N (or the CI-precision target, if no real historical sample exists for the goal metric). What "evaluate" means depends on which branch Phase 5 took:
- **Real historical sample exists:** run the one-sided two-proportion z-test once, comparing the accumulated current-period data against the historical sample.
- **No real historical sample exists:** compute the confidence interval on the current estimate. **Do not run a one-sample test against the target as a substitute** — see Phase 5's reasoning. State whether the CI clears the target, full stop; do not describe this as "significant" or attach a z-score/p-value to it, since no hypothesis test was run.

Fill in the data file's `report_out` (`"state": "final"`; `bottom_line` is exactly one of `Proceed`, `Hold, gather more data`, `Short of target - investigate`, `Revert / investigate` — `validate` enforces the spelling) with: observed N vs. target, the goal metric's result (significance test result, or CI-vs-target comparison — whichever applies), a pass/fail line for every do-no-harm metric independently, and one explicit **Bottom Line** — four possible outcomes, not three:
- **Proceed** — goal metric clears its bar (significantly better than historical, or CI clears target), no do-no-harm metric breached its band
- **Hold, gather more data** — reserved for a real historical-comparison test that is genuinely inconclusive (not yet significant either direction) with nothing breaching. Does not apply to the no-historical-sample case — a precise CI is a real answer even without a hypothesis test, so there's nothing to "gather more data" toward once the CI is already tight
- **Short of target - investigate** (don't just wait) — the goal metric (via significance test, or via CI clearly excluding the target) is below where it needs to be, but no do-no-harm metric breached. More monitoring time will not change this; the next step is root-causing the product gap (e.g., break the metric down by segment/category to find where the shortfall concentrates), not extending the observation window. If no historical sample exists, be explicit that this outcome says nothing about "better or worse than before" — only "short of the goal"
- **Revert / investigate** — any do-no-harm metric breached its band at any point during monitoring (this is an independent check — flag it regardless of what the goal metric's result says)

Also update each metric's `status` to reflect the actual call (e.g. `Hit target`, `Short of target`, `Breached`) — the table and the Report Out must agree at a glance. Validate, render, then stop the recurring check.

---

## Part B — Adoption Scorecard

Part A asks "is it safe, and did the goal metric clear its bar?" Part B asks the slower question the PRD was written to answer: **is the feature being adopted, and is it moving the outcomes it promised?** Run it in the same session, right after Part A, unless the user asks for only one part.

### Phase 9 — Extract the adoption and outcome metrics from the package

Read the PRD's `## Metrics and Learning Agenda` table (`ID | Role | Metric | Formula | Baseline | Target | Source | Instrumented?`) and take the M-n rows: M-1 (Primary) and any Supporting rows. **Skip the C-n (Counter) rows** - those are do-no-harm metrics and belong to Part A. The Measurement plan's first read and owner tell you when the first reading is due and who reads it.

Use the package's metrics; don't invent your own. Classify each as `primary` (adoption: did people start and keep using it) or `outcome` (the result the feature exists to move). Record where each came from in `source_ref` (file plus section and ID, e.g. `PRD_<slug>.md - Metrics and Learning Agenda, M-1`). If the PRD has no metrics block, stop and say so, and point to `/metrics-definition` to define them first.

### Phase 10 — Make each metric measurable the same way every time

For each metric, write a fixed `query`: `{"source": "pendo|databricks", "spec": "<the exact recipe>"}` - tool, page/feature/event IDs, filters, segment, window, and formula, precise enough that a different agent months from now gets a comparable number. Any Pendo ID not already audited in Phase 3 goes through `quality-pendo-tag-audit` first - the same hard gate. Set `format` (`pct` stored as a fraction, `int`, `k`, `ratio1`, `ratio2`) and `higher_better`. If a PRD metric can't be measured with current instrumentation, use the best proxy and say so in its `definition`, as in Phase 2.

### Phase 11 — Set the baseline and targets

- **Pre-launch baseline** (`"method": "pre-launch"`) when the behavior already existed before launch (an old flow, a comparable surface): pull the same recipe over a pre-launch window (2-4 periods), record `value` and `window`.
- **First-period baseline** (`"method": "first-period"`, `"value": null`) when the PRD's baseline says "first full period after Milestone 1" (or launch), or nothing comparable existed: the first full period that starts on or after launch becomes the baseline automatically when it is recorded (a partial launch week never does), labeled as such on the page. Don't make up a pre-launch number.
- **No baseline** (`"method": "none"`) only when neither is possible; the metric then reads `Below target` or `Hit target`, with no on-pace judgment.
- **Target**: `{"value": <number>, "display": "<as the PRD states it, e.g. >= 70%>", "date": "YYYY-MM-DD"}`. The PRD states targets with relative dates ("90 days after Milestone 1"); convert to a calendar date from the date that milestone reached customers. If none is stated, omit `date` (the default is launch + 90 days) and say so.

### Phase 12 — Write the scorecard and schedule its refresh

Write `adoption-scorecard_<feature-slug>.json` next to the rollout monitor:

```json
{
  "kind": "adoption", "feature": "<Feature name>", "slug": "<feature-slug>",
  "area": "<product area>", "launched": "YYYY-MM-DD", "cadence": "weekly|monthly",
  "anchor": "<the feature's tracker key, if the package names one>",
  "metrics": [
    {"key": "builders", "name": "...", "definition": "...", "type": "primary|outcome",
     "format": "int", "higher_better": true, "source_ref": "PRD_<slug>.md - Metrics and Learning Agenda",
     "baseline": {"method": "pre-launch|first-period|none", "value": 100, "window": "..."},
     "target": {"value": 200, "display": ">= 200", "date": "YYYY-MM-DD"},
     "query": {"source": "pendo", "spec": "..."}}
  ],
  "readings": {}
}
```

**Cadence** follows the metrics' natural period: `weekly` (the default - weekly active counts and weekly rates) runs Monday morning after the week closes; `monthly` (monthly outcomes such as retention or revenue) runs on the 2nd. Choose monthly only when every metric is monthly. The refresh is deliberately not more frequent than the period - a partial week is noise, and Part A already watches for harm in near real time.

**Link it to the feature's "Did it work?" program.** A feature has one outcome tracker: the scorecard is the measured evidence for its Cadence `did-it-work` program. Run `python3 scripts/launch_monitor_lib.py link-program --data <file>`. It finds the program by the tracker `anchor` or the title `Did it work: <feature>` and links both sides, or, when none exists, files a **program-setup** card on the board proposing one. The operator creates the program from that card, and the scorecard links itself on its next refresh. If it reports `ambiguous`, ask the user which program and rerun with `--program PROG-NNNN`. This is a local write with no external action. Never create or edit a program file by hand.

From then on, each refresh adds a dated observation to the program, e.g. `Oct 12-18, 2026: builders 135 vs 100 baseline - On track; completion 64.0% vs 60.0% baseline - On track`. A primary metric that stays Behind for two recorded periods in a row, or a `Missed target` verdict, breaks the program's drift and escalates. A `Hit target` verdict lets Cadence propose archiving it, and the operator approves.

Validate, then create the schedule: `python3 scripts/launch_monitor_lib.py schedule --data <file>`. This adds a job to the board's **Schedules** tab (`datasets/cron/jobs.json`) that runs at 9am in the operator's profile timezone and ends one period after the latest target date. Each run creates an agent task (`task_type: adoption-scorecard-refresh`, HTML output) that the `adoption-scorecard` worker picks up: it re-pulls each metric with its stored recipe, records the period, writes a one- or two-sentence read, re-renders the page, and completes. The page then shows as a **review card** in the inbox. On the run at or after the target date, the worker writes a final verdict and turns the schedule off. This is a local write with no external action.

### Phase 13 — Record the baseline and render

If you pulled pre-launch baselines in Phase 11, they're already in the metric entries. If the feature launched at least one full period ago, record the last closed period now: `python3 scripts/launch_monitor_lib.py period --cadence <cadence>`, write the values file (`{"<key>": {"value": ..., "status": "ok", "notes": ""}}`), then `python3 scripts/launch_monitor_lib.py record --data <file> --values <values file>`. Then `render` (`record` also writes the period onto the linked program). Tell the user the page path, the Schedules job ID, when the first refresh runs, when the schedule ends, and the linked "Did it work?" program ID, or the setup card that proposes one.

## Common Mistakes

| Mistake | Fix |
|---|---|
| Baselining against an ID you haven't tag-audited | Phase 3 is a hard gate — always run `quality-pendo-tag-audit` first |
| Treating a scary-looking early number as proven before enough data has accumulated | Compute the target N in Phase 5 and wait for it — a single bad day is not a verdict |
| Re-checking significance at every hourly pull and stopping at the first crossing | Evaluate once, at the pre-computed target N (Phase 8) — this is the "peeking" problem |
| Demanding perfect Pendo instrumentation before starting | Pick the best available proxy metric and say so; don't block the whole launch on ideal tagging |
| Hand-editing a rendered page | The data file is the source of truth - edit it and run `render` |
| Pulling a refresh with a different ID, window, or formula than the stored `query.spec` | Readings are only comparable if the recipe never moves; a real method change is labeled `METHODOLOGY CHANGE:` |
| Putting the PRD's counter-metrics (C-n) on the adoption scorecard | Counter-metrics are do-no-harm - they belong to Part A |
| Inventing a pre-launch baseline for a brand-new behavior | Use `first-period`: the first full period after launch becomes the labeled baseline |
| Writing the monitor file to a generic output folder when a product package exists | Phase 6 writes into the feature's package so it sits with the PRD, not in a disconnected folder |
| Adding a calendar floor ("wait 14 days to be safe") on top of the computed N, without a stated statistical reason, and applying it to do-no-harm metrics that were never gated by that N to begin with | N is goal-metric-specific; do-no-harm runs on its own threshold/test logic. Evaluate the moment N is actually met — a large effect size resolving fast is a reason to check your math, not to add days |
| Labeling a statistically significant *shortfall* as "hold, gather more data" | That phrase is for genuine ambiguity only. A well-powered result showing the metric is significantly below target is a real answer (see Phase 8's outcomes) — more data won't change it |
| Running a one-sample hypothesis test of the goal metric against the PRD's target rate when no real historical sample exists, then reporting the resulting z-score as if it proved something | With a large enough n this test rejects almost automatically regardless of the true rate — it only shows the estimate isn't *exactly* the target, which comparing the two numbers already showed. It also cannot support any "better/worse than legacy" claim, since there's no legacy sample in the test. Use a confidence interval on the estimate instead (Phase 5), and say plainly that "vs. legacy" is unanswerable when no historical sample was ever measured |

## Success Criteria

- Goal metric and do-no-harm metrics are named and each has a verified (tag-audited), not assumed, Pendo ID
- A real baseline (mean + observed range) exists for every tracked metric
- A specific target N and estimated duration exist for the goal metric, computed via a one-sided two-proportion z-test, before monitoring starts
- The monitor data file and page live with the feature's PRD/package, not orphaned in a generic output folder, and `validate` prints `OK`
- The adoption scorecard tracks the package's own adoption/outcome metrics, each with a stated baseline (or a labeled first-period baseline), a dated target, and a fixed query recipe
- A Schedules job refreshes the scorecard once per period, leaves a review card each time, and ends itself after the target date
- The scorecard is linked to the feature's "Did it work?" program (or a setup card proposes one), so each refresh is evidence on that one outcome tracker
- The recurring check is self-contained (re-reads the file and re-pulls data itself) and will evaluate exactly once, at the target N, then stop itself
- A reader can answer "is this good or bad, and are we done yet" from the Metrics Tracking Table and Report Out alone, without cross-referencing the Monitoring Log — baseline, target, current value, and observation count all sit in one row per metric, not scattered across prose

## Related Skills

- `quality-pendo-tag-audit` — invoked as a hard gate in Phase 3
- `context-pendo-analytics` — underlying Pendo MCP tool reference
- `workflow-prd-creation` — where the PRD this skill reads typically comes from
- `workflow-metrics-definition` — defines the PRD's metrics block (package mode) when the PRD has none
- `context-html-artifact` — the HTML contract both pages meet (the renderer handles it)
