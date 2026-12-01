---
name: workflow-tradeoff-decision
description: Use when a shipped change, rollout or experiment produced mixed metric results (some up, some down) and the call is whether to ship fully, ship to some users, iterate, roll out gradually, or roll back - ranks the metrics strategically, classifies short versus long-term effects, locates the effect in the funnel, weighs mitigations, and writes the recommendation with rollback triggers. Not for roadmap sequencing, prioritization, or choosing between initiatives.
---

# Tradeoff decision

Makes the ship, iterate or rollback call when a change has produced data and the data disagrees with itself. The method for weighing the conflict lives in `metric-tradeoff-evaluation` (`.claude/skills/metric-tradeoff-evaluation/SKILL.md`): open it first, because the steps below use its principles, frameworks and mitigation list. This workflow adds the inputs, the evidence, the funnel read, the decision rules and the write-up.

## When this applies

A specific change has already produced data: an experiment, a progressive or guarded rollout, or a launched feature, where one metric improved and another got worse. If the question is which initiative to build first or how to sequence a roadmap, this is the wrong skill. If nobody knows yet why a metric moved, run `workflow-metric-diagnosis` first; deciding on an unexplained movement is guessing.

## Inputs

- What changed, for whom, the hypothesis behind it, and how long it has run.
- The metrics that went up and down, with sizes (absolute and relative) and whether each difference is real (sample size, significance, enough time for delayed effects).
- The company's current strategic priority (growth, retention, monetisation, quality).
- Whether rollback is cheap, and what iterations are feasible and how fast.

Use what the task gives. If a rollout monitor exists for the feature (`rollout-monitor_<slug>.json` in its product package, from `workflow-launch-monitor`), start from its numbers. Otherwise pull them and state the assumptions in one line. Ask only when the change or its time window is unclear.

Scope every comparison to the change's actual lifetime: a feature that launched ten weeks ago gets weekly comparisons over those ten weeks, not monthly or six-month retention.

## Steps

**1. Strategic ranking** (`metric-north-star-alignment`, and the strategic-positioning framework in `metric-tradeoff-evaluation`). Which metrics connect to the North Star, which serve the mission and positioning, which drive a loop the product depends on. Rank them and give the reason for the top one. Yields: the metric that decides ties.

**2. Short versus long term** (`metric-tradeoff-evaluation`). Classify the change: gain/gain ship; gain now, loss later risky; loss now, gain later consider if affordable; loss/loss don't ship. Ask what becomes locked in or what habit the change teaches. The vanity test: is a metric that does not drive return visits rising while one that does is falling? Time in app rising is not a gain until you know what users did with the time.

**3. Who is helped and who is hurt.** Split the result by user type (residents, board members, staff), new versus established, frequent versus occasional, customer account, and platform. Name the groups that are net positive and net negative.

**4. Where in the journey** (`metric-funnel-metric-mapping`). Which stage moved (reach, activation, breadth, depth, retention), and did conversion between stages change? Is the effect concentrated at one point of friction or spread across the journey? An earlier stage improving while a later one falls often means the change optimised for the wrong outcome.

**5. Mitigations** (`metric-tradeoff-evaluation`). Weigh 3-5 options: segmented rollout, targeted modification, compensation, gradual rollout with monitoring, an A/B/C test, a threshold-based ship. For each: what it preserves, what it addresses, feasibility, time, risk. Pick one and give its success criteria and fallback.

**6. Decide.** One call:
- **Ship fully:** the strategic metric wins, net positive across groups, counter-metrics inside their thresholds.
- **Ship to some users:** the result splits cleanly by group; ship to the winners, iterate for the rest.
- **Iterate first:** promising, and a specific modification could remove the loss.
- **Gradual rollout:** long-term effect uncertain; staged exposure with a holdback and a stated rollback trigger.
- **Roll back:** the loss is on the strategic metric, or net negative, and no feasible mitigation exists. Record what was learned.

## Decision guide

| Strategic alignment | Short term | Long term | Mitigation feasible | Usual call |
|---|---|---|---|---|
| High | + | + | n/a | Ship fully |
| High | + | - | Yes | Iterate first |
| High | + | - | No | Gradual rollout with monitoring |
| High | - | + | n/a | Ship if the short-term cost is affordable |
| Mixed | mixed | + | Yes | Iterate first |
| Mixed | mixed | - | No | Roll back |
| Low | + or - | - | any | Roll back |

A guide, not a formula: a segment split or strong qualitative evidence can move the call.

## Evidence

Optional sources; if one is unavailable, say which evidence is missing. IDs and patterns are in `context-pendo-analytics` and `context-databricks-analytics`.
- Who is helped or hurt: Pendo `appUsageTimeSeries` or `entityUsageTimeSeries` with a `segmentPipeline` per segment, or `appUsage` with `groupByMetadata` on a `current.*` key.
- Retention within the lifetime: Pendo `cohortRetentionCurve`. Which stage moved: Pendo `queryFunnel` (2-3 steps).
- UX struggle: Pendo `sessionReplayList` with `frustrationTypes`. Visible frustration in replays can justify iterating even when totals look acceptable.
- Support impact: Zendesk ticket volume for the area during the change window. A rise in related tickets is evidence of harm even when product metrics are flat.
- LaunchDarkly experiment or guarded-rollout results are evidence too, but segment membership counts from the LaunchDarkly API come back empty; check those in the LaunchDarkly UI.

## Output

Save where the task says; otherwise `datasets/product/agent-output/YYYY-MM-DD_<change>-tradeoff.md`. Lead with the decision; plain bullets, not a scoring matrix.

```markdown
# <Decision> for <change>: <one-line reason>

<Two or three sentences: what moved, which metric decided it and why, what happens next.>

## What moved
- Up: <metric>: <size> (<why it matters>)
- Down: <metric>: <size> (<why it matters>)
- Real? <sample, significance, time running>

## Why <metric> decides
<Strategic ranking and the reason; short versus long-term classification; loop effects.>

## Who is helped and who is hurt
<Groups net positive and net negative.>

## Where in the journey
<Stage and transition affected; what that says about the change.>

## Options considered
- <Mitigation>: preserves <...>, addresses <...>, feasibility <...>, risk <...>
- ...

## Decision and plan
- **Call:** <ship fully | ship to some users | iterate first | gradual rollout | roll back>
- **Do:** <specific steps>, <owner>, <by when>
- **Success criteria:** <what recovered or held, by when>
- **Risks:** <risk and its mitigation>
- **Watch:** <metrics, review frequency>
- **Rollback trigger:** <the condition that reverses the call>

Sources: <one line per source>
```

## What good looks like

- The metrics are ranked, not netted, and the reason for the top one is stated.
- Short and long-term effects are separated.
- The result is split by group before a single call is made.
- Mitigations were weighed before any rollback.
- The call has success criteria, an owner, and a rollback trigger.

## Common mistakes

| Mistake | Fix |
|---|---|
| Ship or rollback only | Weigh segmentation and modification first. |
| All metrics treated as equal | Rank by strategy and loops. |
| Ignoring long-term loops | Do the short/long classification. |
| Deciding on an unexplained move | Diagnose first. |
| One verdict for every user group | Split before deciding. |
| Comparisons longer than the change has existed | Weekly, within its lifetime. |

## Example

`metric-tradeoff-evaluation` works through a full case (a one-tap payment button that raised one-off payments and lowered autopay enrolment). Its decision, written up here, would be headed "Iterate first on one-tap pay: autopay enrolment, the long-lived behaviour, fell 6%", with the confirmation-screen autopay offer as the mitigation, new residents excluded from the button until they have seen the autopay prompt, success defined as enrolments back within 2% of baseline in four weeks, and rollback of the button for new residents as the trigger if they are not.
