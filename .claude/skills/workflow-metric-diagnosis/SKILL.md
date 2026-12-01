---
name: workflow-metric-diagnosis
description: Use when asked why a metric moved (a drop, a spike, an off-track scorecard or goal number, an unexpected experiment result) and the deliverable is a diagnosis - runs the metric-root-cause-diagnosis method (data check, four-dimension narrowing, intrinsic and extrinsic hypotheses, hypothesis table), assesses impact and severity against the North Star, and writes a report that leads with the cause or with "nothing is wrong", plus the recommended action.
---

# Metric diagnosis

Finds out why a metric moved and what to do about it. The investigation method lives in `metric-root-cause-diagnosis` (`.claude/skills/metric-root-cause-diagnosis/SKILL.md`): open it before you start, because the steps below assume its data checks, its four dimensions and its hypothesis table. This workflow adds the inputs, the impact assessment, the recommended action and the report.

The stance carries through: "what changed and what explains it", not "what broke". Expected variation, a measurement artifact, or a return to normal after an inflated period is a full answer and often the right one.

## Inputs

- The metric and its exact definition (formula, population, app, whether anonymous visitors are counted).
- The change: from, to, over what window, and when and how it was noticed.
- Recent activity: releases, experiments, configuration changes, campaigns or communications, customer events.
- Comparison data: the prior periods, the same period last year, related metrics.

Use what the task gives. If something is missing, pull it from the data source and state the assumption in one line. Ask only when the metric itself is ambiguous (two definitions would give different answers) or the change cannot be located.

## Steps

**1. Data check** (method step 1). Confirm the number is real: tracking, freshness, two sources agreeing, comparable periods, complete periods only, the underlying values behind any rolling average, and the tag audit (`quality-pendo-tag-audit`) when a tag or metadata field drives the number. If the data is the problem, the diagnosis is the data problem; say what the true number likely is.

**2. Narrow the scope** (method step 2). People, geography, technology, time; what moved and what did not. Yields the narrowed problem statement that opens the report's analysis.

**3. Hypotheses** (method step 3). 4-6 causes, intrinsic and extrinsic, plus "expected variation or measurement". Check internal causes first, but list external ones every time.

**4. Test** (method step 4). Fill the hypothesis table, rule causes out with reasons, and get the data point that separates the survivors. Yields the most likely cause (or top 2-3) with confidence and the evidence for and against.

**5. Impact** (`metric-north-star-alignment` when the link to company metrics is not obvious). Does the cause touch the North Star or a goal the operator is tracking (a quarterly goal, a scorecard metric)? Is it temporary or lasting? Classify:
- **Critical, act now:** directly hits revenue or the North Star substantially, or will keep degrading if left.
- **Important, act this week:** hurts user experience or an intermediate metric, may worsen.
- **Low, monitor:** expected variation, a non-critical segment, or self-resolving.

**6. Recommend.** One primary action:
- **Fix** (a defect): what, who owns it, by when, and how we will know it worked.
- **Mitigate** (an external cause): what reduces the harm, and when.
- **Monitor** (expected or uncertain): what to track, the alert threshold, review cadence.
- **No action** (an acceptable change or an artifact): why, and what would change that conclusion. Often paired with a fix to how the metric is read (adjusting a baseline, switching a count to a rate, flagging campaign periods).

Add secondary actions and a monitoring plan where they help.

## Evidence in a background run

Nobody is available to ask engineering, customer success, sales or marketing. Use the sources that stand in for them, then list the questions only a person can answer. Sources and query shapes are in `metric-root-cause-diagnosis` ("Where the evidence comes from"), `context-pendo-analytics` and `context-databricks-analytics`:
- Releases and changes: Jira (status there can lag what shipped; confirm timing before treating it as fact).
- Customer-reported issues and timing: Zendesk daily ticket volume; Pendo Listen alerts.
- External and customer events: Gong tracker mentions.
- UX struggle: Pendo session replays with frustration filters.
- Segments: Pendo segments or `current.*` metadata splits.

## Report

Save where the task says; otherwise `datasets/product/agent-output/YYYY-MM-DD_<metric>-diagnosis.md`. Lead with the answer; keep method narration, step names and timings out of the body. If the report is for executives, follow the operator's memo structure: purpose and problem first, then the summary and any ask, then findings.

```markdown
# <Headline that states the cause, or that nothing is wrong>

<Two to four sentences: what moved, why, how serious, and what to do.>

## What happened
- **Metric:** <name and definition>
- **Change:** <from, to, absolute and %, window>
- **Narrowed:** <the specific statement: who, where, which platform, since when>
- **Unaffected:** <what stayed stable>

## Cause
**Most likely:** <cause>, <confidence>
- Evidence for: <observations that match>
- Evidence against or open: <anything that doesn't fit yet>
**Ruled out:** <cause: one-line reason>, ...

## Impact
<North Star or tracked goal affected; temporary or lasting; severity and urgency.>

## Recommended action
- **<Fix | Mitigate | Monitor | No action>:** <what>, <owner>, <by when>, <how we'll know it worked>
- Secondary: <...>
- Watch: <metrics, thresholds, review cadence>
- What would change this conclusion: <...>

## Hypothesis table
<Causes by observations, predicted versus observed. Compact; this is the evidence a reader can check.>

Open questions for people: <only if any>
Sources: <one line per source: tool or table, window>
```

## What good looks like

- The data was checked before any product theory.
- The problem statement is narrow and says what did not move.
- Both internal and external causes were considered and tested against the same observations.
- The conclusion carries a confidence level and names what would change it.
- The action has an owner and a date, or the report says plainly why no action is needed.

## Common mistakes

| Mistake | Fix |
|---|---|
| Naming a culprit before segmenting | Narrow first; most causes fall away. |
| Only internal causes | Always list external ones. |
| The first fitting hypothesis | Test them all on the same table. |
| Skipping the data check | False alarms are common; check first. |
| Rolling back before diagnosing | Diagnose, then act. |
| Burying "nothing is wrong" | If it's an artifact, say so in the headline. |

## Example (illustrative, condensed)

**Headline:** Board members on iOS are being signed out after the latest app release; that explains the drop in board-member weekly logins.

Board-member weekly login rate fell from 41% to 35% in the two weeks after iOS app version 2.14 shipped. The drop is confined to that version; Android and web are flat. Version 2.14 stopped keeping sessions signed in, and about a third of board members who meet the login screen do not complete it. Severity important: it is a goal metric and will not recover on its own. Fix in the next iOS release.

- **Narrowed:** iOS app version 2.14 only; all customer accounts; began on release day; residents on 2.14 affected less (they log in less often, so they met the login screen anyway). Android, web and earlier iOS versions flat.
- **Evidence for:** login-screen views per board member on 2.14 up 3x; rage clicks on the login form; Zendesk tickets from board members about being signed out up from 4 to 19 a week.
- **Ruled out:** seasonal lull in board meetings (would hit every platform); tag break (login-screen views rose, events agree across sources); a customer configuration change (spread evenly across accounts).
- **Action:** fix: restore persistent sessions in 2.14.1, owned by the mobile team, in the next release. Watch the iOS board login rate return to within 1 point of Android within two weeks of the fix.
