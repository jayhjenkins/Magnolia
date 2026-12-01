---
name: workflow-dashboard-design
description: Use when designing a recurring product health dashboard for a product or area - anchors it to the North Star, covers every stage of the user journey with 5-10 defined metrics, gives each metric a fixed query someone else can rerun, adds counter-metrics with thresholds, and sets review cadence, alerts and owners. For a single feature launch, use workflow-launch-monitor instead.
---

# Dashboard design

A health dashboard shows the whole product, not one number: whether people arrive, get started, come back, get value and stay, and whether anything is going wrong at the edges. It is for recurring team review, early detection of problems, and answering "why is the number where it is?" when a goal metric goes off track. If the team already has a short weekly scorecard of goal metrics, the dashboard complements it with the diagnostic breadth a scorecard leaves out rather than repeating it.

The method follows four sub-skills (in `.claude/skills/<name>/SKILL.md`), then assembly: anchor (`metric-north-star-alignment`), journey coverage (`metric-funnel-metric-mapping`), precise definitions (`metric-proxy-metric-selection`), counter-metrics (`metric-tradeoff-evaluation`).

## Inputs

- Mission, business model and strategic priority (growth, retention, monetisation, quality).
- The user journey and the user types (for example residents, board members, and the staff who configure the product).
- What is tracked today and where the gaps are; the questions the dashboard must answer and the decisions it informs.
- Who will review it and how often; whether automated alerts are possible.

Use what the task gives; proceed on stated assumptions; ask only when the product or audience is unclear.

## Steps

**1. Anchor** (`metric-north-star-alignment`). Business model, the company North Star this product affects, the product's own top metric, and what "healthy" means for this product in terms of the North Star. Yields: the top two sections of the dashboard.

**2. Cover the journey** (`metric-funnel-metric-mapping`). Reach, activation, engagement breadth, engagement depth, retention, for each user type that matters. For each stage: what success means, one volume and one quality metric, and the conversion to the next stage. Note the flywheel if there is one. Then add the categories that explain movement when a number shifts: scale (active accounts and users), platform mix (web and native mobile), feature adoption, segments, UX quality and frustration, support load, account health.

**3. Define every metric** (`metric-proxy-metric-selection` where the outcome is indirect). An exact formula, and a fixed query that someone else could rerun months later and get a comparable number: the tool, entity IDs, segment or metadata filter, window, and whether anonymous visitors are included; or the Databricks table and SQL pattern. A dashboard metric should be actionable (the team can move it), understandable (one sentence), measurable (a named source) and, where possible, leading.

**4. Counter-metrics** (`metric-tradeoff-evaluation`). 2-3 that catch unintended effects: cannibalisation (a new feature drawing use from a core one), quality degradation (growth with worse outcomes), sustainability (activity propped up by a one-off push or masking churn), and balance between sides (management-company staff load versus resident or board activity). Each with what it catches, the acceptable range, and the alert condition.

**5. Assemble.** Prioritise to 5-10 primary metrics (not every candidate makes it), order them into the sections below, then set review cadence, alerts and owners.

## Principles

- **Comprehensive but focused.** Every journey stage covered; 5-10 primary metrics in total. One metric misses problems elsewhere; twenty means nobody reads it.
- **Leading and lagging.** Activation, frequency and satisfaction move early; retention and revenue confirm later. Include both.
- **Volume and quality.** Pair counts with a quality measure so the dashboard cannot reward the wrong thing. Show rates where the population changes week to week, so a busy week does not read as a bad one (frustration or tickets per thousand active users, not raw totals).
- **Segment where it matters.** Aggregate by default; split by user type, platform, customer account or cohort where behaviour differs or a strategy targets one group.
- **Time in app is never shown alone as engagement.** Put it next to a completion or task metric.

## Review cadence and alerts

Set cadence by audience and purpose, and scale it to what the team will actually hold:
- **Daily or continuous:** 2-3 critical metrics, for early problem detection; product team.
- **Weekly:** the full dashboard, trends and prioritisation; product team and close stakeholders.
- **Monthly:** deep dive with segmentation; product leadership.
- **Quarterly:** North Star and highlights; executives.

Alerts in three tiers: **critical** (immediate attention, named person), **warning** (a trend over several periods, next-day review), **monitoring** (ranges reviewed weekly). An alert on an unexplained move leads to `workflow-metric-diagnosis`.

## Data conventions

- Resolve entities with Pendo `listPagesFeaturesAndEvents` and audit every ID with `quality-pendo-tag-audit` before it becomes a monitored signal. Flag metrics with no instrumentation as needing tagging.
- Weekly actives: Pendo `appUsageTimeSeries` (`period: "weekly"`); drop the in-progress week. Native mobile apps are separate Pendo apps. Stickiness: Pendo `appUsage` with `stickinessMeasures`, never derived by dividing counts. Deduplicated totals across several pages or features come from one scoped call's `summary`, never from adding rows.
- Support metrics (ticket volume, CSAT, resolution time, backlog, escalations) come from Zendesk via `context-databricks-analytics`; catalog from `python3 scripts/profile_lib.py --databricks-catalog`.
- IDs and query patterns: `context-pendo-analytics`.

## Output

Two forms, and the task says which (both if unclear):
- **Definitions document** (markdown, for editing): the structure below with every metric's formula, query, baseline, threshold and owner.
- **The dashboard itself**, when it is meant to be looked at or presented: a single HTML page that follows `context-html-artifact` and `profile/voice/html.md`, laid out in the same sections.

Save where the task says; otherwise `datasets/product/agent-output/YYYY-MM-DD_<product>-health-dashboard.<md|html>`. If it should refresh on a schedule, follow the scheduled-refresh pattern in `workflow-launch-monitor` Part B.

```markdown
# <Product> Health Dashboard

## Company North Star
<1-2 company metrics this product affects: value, trend.>

## Product North Star
<1-2 top product metrics: value, trend, goal.>

## Journey health
### Reach
- <metric>: <value> <trend>
### Activation
- <metric>: <value> <trend>; reach -> activation <conversion>
### Engagement: breadth
- <metric>: <value> <trend>; activation -> engagement <conversion>
### Engagement: depth
- <metric>: <value> <trend>
### Retention
- <metric>: <value> <trend>
<One block per user type where they differ.>

## Counter-metrics and health checks
- <metric>: <value>, <Healthy | Warning | Alert> (range <...>)

## Insights this period
- <what changed and why, and any action>

## Definitions
| Metric | Formula | Query (tool, IDs, filters, window) | Baseline | Threshold | Owner |

## Review cadence
<Daily / weekly / monthly / quarterly: audience, metrics, purpose.>

## Alerts
- Critical: <condition> -> <who>
- Warning: <condition> -> <who>
- Monitoring: <ranges reviewed weekly>
```

## What good looks like

- Anchored to the North Star explicitly; every journey stage covered.
- 5-10 primary metrics, each with a formula and a rerunnable query.
- 2-3 counter-metrics with ranges.
- Cadence, alerts and owners set.
- The team can say why each metric is on it.

## Common mistakes

| Mistake | Fix |
|---|---|
| Only retention or only actives | Cover the journey. |
| Metrics nobody can act on | Each should map to a lever. |
| No counter-metrics | Add 2-3 with ranges. |
| Twenty metrics | Prioritise to 5-10. |
| Queries described loosely | Tool, IDs, filters, window: rerunnable. |
| No owners or cadence | Unowned metrics stop being read. |

## Example (illustrative, condensed): board-member experience

- **Company North Star:** management companies retained and expanding. **Product North Star:** board-member weekly active rate (board members with a session in the week / board members with access), goal 45%.
- **Reach:** board members with access, by customer account. **Activation:** first login within 30 days of being added to a board. **Breadth:** weekly active rate; web versus mobile mix. **Depth:** share of routed invoices and architectural requests decided in the portal; median days to decision. **Retention:** board members active in 3 of the last 4 months.
- **Counter-metrics:** board frustration events per thousand weekly active board members (alert above the 8-week high); board-related support tickets per week (alert on 25% rise); staff reminder emails per routed item (should fall; alert if rising).
- **Cadence:** weekly product review of the full page; monthly segment review by customer account; quarterly North Star summary for leadership. **Owners:** product manager for journey metrics, support lead for ticket metrics.
