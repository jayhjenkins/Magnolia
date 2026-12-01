---
name: workflow-goal-setting
description: Use when setting a target for a defined metric, drafting quarterly goals, OKRs or Rocks, or checking whether a proposed goal is realistic - translates the company goal into what this metric must do, baselines the metric and its do-nothing trend, checks what the team can move, weighs conservative, ambitious and moonshot targets, and writes the goal with milestones and revision triggers.
---

# Goal setting

Sets ambitious but realistic targets for metrics that are already defined. If the metric itself is not defined yet, run `workflow-metrics-definition` first. Tracking the current value of a goal that is already set belongs to the operator's own scorecard tooling where it exists.

The method has four steps, each drawing on a sub-skill (in `.claude/skills/<name>/SKILL.md`): what the company needs from this metric (`metric-north-star-alignment`), whether the team can move it (`metric-proxy-metric-selection`), what each level of ambition costs (`metric-tradeoff-evaluation`), then the goal itself.

## Inputs

- The metric: name, exact formula, current value, and its history (trend, seasonality, recurring spikes).
- The planned work meant to move it, with timing.
- The company goal it supports, if any, and how much movement that goal needs.
- Benchmarks where they exist: comparable features, past launches, industry figures.

Use what the task gives. Pull the baseline and history from the data source rather than estimating (below). Where an input is missing, state the assumption in one line and proceed; ask only when the metric or the goal period itself is unknown.

## Writing a Rock or quarterly goal

A Rock is a descriptive outcome supported by a metric. It is close to an OKR: the outcome plays the objective's role, the metric plays the key result's.

- State the outcome in plain language first ("new residents get into the portal on their own, first try"), then attach the metric that proves it moved ("30-day activation rate from 48% to 60% by quarter end").
- It is not the metric itself (that is the scorecard's job) and not a feature or project name (that belongs on the roadmap). Reject candidates that read like a project title ("ship dynamic forms", "launch the RFP tool"), and rewrite them as the outcome the project is for.
- The metric is specific enough to grade pass or fail; the statement stays general enough to survive if the feature plan changes.
- A set of Rocks should read as where the roadmap and priorities are headed, not a list of unrelated ideas.

## Steps

**1. What the company needs from this metric** (`metric-north-star-alignment`).
- How does the metric connect to the North Star, and how strong is the link? If the company wants X% growth in the North Star and this product or feature contributes a known share, what must this metric do? Show the arithmetic when the numbers exist; when they don't, say the link is directional.
- Priority: critical (on the path to a company goal), important, or opportunistic.
- Yields: the minimum movement that would matter to the company.

**2. Can the team move it?** (`metric-proxy-metric-selection` for whether the metric responds to the team's work).
- **Baseline and do-nothing trajectory.** Current value and where the trend lands by the deadline if nothing new ships. A target the trend would hit anyway is not a goal.
- **Levers.** What the team controls directly, what it influences, and what is outside its control (customer behaviour, other teams, the calendar).
- **Planned work.** For each initiative, a low and high estimate of its effect and a confidence (high: proven tactic or similar past result; medium: reasonable hypothesis with some validation; low: exploratory). Account for overlap between initiatives, and reality-check the sum against historical growth rates.
- **Dependencies** on other teams, customers, or decisions.
- Don't build capacity, headcount or dev-week models unless asked; dependencies and confidence carry the feasibility argument.
- Yields: a conservative sum, an aggressive sum, and a reality-checked figure, with a confidence level.

**3. Weigh the levels** (`metric-tradeoff-evaluation`).

| Level | Meaning | Rough confidence |
|---|---|---|
| Conservative | Achievable with proven tactics and room for setbacks; builds credibility, may leave growth on the table | 90%+ |
| Ambitious | Needs most planned work to land with good execution; motivating and meaningful | 60-70% |
| Moonshot | Needs everything to go right plus surprises; inspiring but likely to miss | 20-30% |

For each: what it would take, what the team would not do to hit it (opportunity cost), what breaks if it is missed, and whether it motivates or overwhelms. Recommend one to commit to, and say whether the public commitment differs from the internal stretch.

**4. Write the goal.** Metric, from, to, by when; commitment level (committed or aspirational); confidence; why this target; the initiatives and their expected contribution; dependencies; monthly or intermediate milestones; what counts as success, partial success and a miss; review cadence; and what would trigger revising the goal.

## Frameworks to apply where they fit

- **Committed versus aspirational.** Committed goals are 90%+ confidence and what the team is held to. Aspirational goals are 50-60% and not penalised when missed. Say which a goal is.
- **OKR scoring.** For aspirational goals scored 0-1, 0.7-1.0 is success, 0.4-0.6 partial, below 0.4 a miss.
- **Output and input goals.** Lead with the output (the result); add input goals (the work that should deliver it) as support, never as the goal.
- **Leading and lagging targets.** Pair a lagging outcome (retention, known months later) with a leading indicator that moves first (activation), so the team can steer during the period.

## Calibration

With a metric at 100k, growing 3% a month:
- **Too conservative:** 103k in three months. The trend gets there with no new work.
- **Too aggressive:** 200k in three months. No plan explains doubling.
- **Well calibrated:** the trend gives about 109k; a target of 120k needs the planned work to land and is reachable with good execution.

Also adjust for seasonality and recurring cycles (due dates, holidays) so a milestone does not fail or pass on the calendar alone.

## Baseline data

Optional sources; if a tool is unavailable, say so and use the best stated estimate, labelled as such. Patterns and IDs are in `context-pendo-analytics` and `context-databricks-analytics`.

- App-level actives: Pendo `appUsageTimeSeries` (`period: "weekly"`, 6-12 months for trend and seasonality); one page, feature or track event: `entityUsageTimeSeries`. Drop the in-progress current week. If the goal metric is a rolling average, look at the underlying weekly values so a spike entering or leaving the window does not set the baseline.
- Customer-level adoption targets: Pendo `entityUsage` with `groupBy: "account"`.
- Stickiness: Pendo `appUsage` with `stickinessMeasures`; engagement score components: `productEngagementScore`.
- Support or satisfaction goals: Zendesk CSAT or ticket trends via `context-databricks-analytics`.
- For a recently launched feature, the baseline window is its lifetime, in weeks.

## Output

Save where the task says; otherwise `datasets/product/agent-output/YYYY-MM-DD_<metric>-goal.md`. Lead with the proposed goal; the analysis follows for the reader who wants to check it.

```markdown
# Goal: <outcome in plain language>

**Goal:** <metric> from <baseline> to <target> by <date> (<committed | aspirational>, <confidence>).
<For a Rock: the outcome statement, then the metric that grades it.>
<One or two sentences on why this level, and any assumption that changes how to read it.>

## Why this target
- Company need: <what the North Star or company goal requires from this metric>
- Team ability: <the planned work and its estimated range>
- Timing: <why now, seasonality accounted for>

## Baseline and trajectory
<Current value and window; the do-nothing trend to the deadline; source.>

## What moves it
| Initiative | Low | High | Confidence | Timing |
<Levers the team controls, influences, and does not control. Dependencies.>

## Target levels
- Conservative: <value>, <confidence>, <what it takes>
- Ambitious: <value>, <confidence>, <what it takes, risk if missed>
- Moonshot: <value>, <confidence>, <what it takes>
- Recommendation: <level>; public commitment <value>, internal stretch <value>

## Milestones and review
- <Checkpoint>: <intermediate value>
- Success / partial / miss: <thresholds>
- Review cadence: <weekly or monthly>; revise if <trigger>
```

## Common mistakes

| Mistake | Fix |
|---|---|
| Sandbagging | Compare the target with the do-nothing trend. |
| Moonshot with no plan | Every point of target should trace to an initiative. |
| No company link | Start with what the company needs from the metric. |
| Ignoring history and seasonality | Baseline from data; adjust milestones for known cycles. |
| A project name as the goal | Rewrite it as the outcome it is for. |
| No milestones | Monthly checkpoints catch a miss while it can still be fixed. |

## Example (illustrative, condensed)

- **Rock:** new residents get into the portal on their own, first try. **Metric:** 30-day activation rate (residents with a successful first login within 30 days of invitation / residents invited, monthly cohorts) from 48% to 56% by quarter end, with an internal stretch of 58%. Committed at 56% (about 80% confidence); the stretch is aspirational.
- **Company need:** activation is the top of the weekly-active funnel; at current invitation volumes, +10 points adds roughly as many weekly actives as the year's growth goal needs from new communities.
- **Trajectory:** flat at 46-49% for six cohorts; the do-nothing value is about 48%.
- **What moves it:** simplified sign-up flow (+4 to +7, medium); invitation reminder at day 3 and day 10 (+2 to +4, high); management-company go-live checklist (+1 to +3, low; depends on customer success). Reality-checked sum about +9.
- **Levels:** conservative 53% (reminders plus partial sign-up gains); ambitious 58%; moonshot 62%. Commit publicly to 56%, stretch internally to 58%.
- **Milestones:** month 1 cohort 50%, month 2 cohort 53%, month 3 cohort 56%. Counter-metric: login-related support tickets per go-live must not rise. Revise if the month-2 cohort is below 51%.
