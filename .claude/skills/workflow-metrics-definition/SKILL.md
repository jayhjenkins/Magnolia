---
name: workflow-metrics-definition
description: Use when a new product, feature or initiative needs its success metrics defined (for a PRD, a product package, a launch, or a team that lacks clear metrics) - works from North Star to journey to proxies to counter-metrics and produces 1-2 primary metrics with formulas, baselines and targets, supporting metrics, counter-metrics with thresholds, and a monitoring plan.
---

# Metrics definition

Answers "how will we know this worked?" before the work ships. The method runs from the company's North Star down to the feature: North Star, then the user journey, then measurable proxies, then counter-metrics, then a short prioritised list with exact definitions. Each step has a sub-skill that holds its method; open it when you reach that step (they are in `.claude/skills/<name>/SKILL.md`).

## Inputs

- Company or product mission, business model, and positioning (from `profile/profile.yaml` and existing strategy documents).
- The feature or initiative: what it is, what problem it solves, who it is for, and how users will find and use it. In a product package, read the context brief and PRD first.
- Any metrics the package, PRD or an earlier document already defines; build on them rather than starting over.

Use what the task gives. Where an input is missing, proceed on a stated assumption (one line at the top of the output) and ask only when the gap would change the result, for example when it is unclear which product or user group the metrics are for.

## Steps

**1. North Star alignment** (`metric-north-star-alignment`). Name the business model, the North Star (at account and user level where both apply), the mission link, and the chain from this feature to the North Star. Yields: the "Business Context" section.

**2. Journey and funnel** (`metric-funnel-metric-mapping`). Map reach, activation, engagement (breadth and depth) and retention for each side of the product that matters (for example the staff who set a feature up and the residents or board members who use it). 1-3 metrics per stage, transition rates measured or estimated (say which), and the flywheel if there is one. Yields: the "User Journey & Funnel" section and a list of candidate metrics.

**3. Proxies for hard-to-see outcomes** (`metric-proxy-metric-selection`). For each stage whose real outcome is delayed or subjective, design a proxy with numerator, denominator and period, a precise and a simple version, and the logic for why it tracks the outcome. Yields: 3-7 candidate metrics with exact formulas.

**4. Counter-metrics** (`metric-tradeoff-evaluation`). For each likely primary metric, what could go down if it goes up: cannibalised features, quality, support load, frustration, the other side of the product. 2-3 per primary metric, each with the acceptable range and the threshold that changes a decision. Yields: the "Counter-Metrics" section.

**5. Prioritise and finish.** Choose 1-2 primary metrics from the candidates using four tests: the team can move it directly (actionable); it can be said in one sentence (clear); it links to the North Star (aligned); it moves early rather than in hindsight (leading). Keep 3-5 as supporting metrics: the ones worth watching beyond the primaries. The per-stage funnel metrics from step 2 stay in the journey section as context and do not count toward that limit. Set the baseline and target for each primary metric, and the monitoring plan. Record why the primaries won.

## Baselines, targets and instrumentation

- **Baseline:** the current value over a stated window, pulled from the data source, not estimated. When the behaviour is new, the baseline is "first full period after launch"; don't invent a pre-launch number. For a recently launched feature, the window is its lifetime, in weeks.
- **Target:** a value and a date. Where history exists, set it clearly above the do-nothing trend; when the baseline is not yet known, express it as a direction and size relative to the first period and say so. For a rate or share, state the change in percentage points ("+10 points over the first full month") so nobody reads it as a relative change. For a committed-versus-stretch target, use `workflow-goal-setting`.
- **Instrumentation:** confirm each metric can be measured. Resolve entities with Pendo `listPagesFeaturesAndEvents` and audit any ID you will rely on with `quality-pendo-tag-audit`. A metric with no instrumentation stays on the list marked "needs tagging", not dropped silently.
- **Counter-metric thresholds before launch:** with no history, set judgment values, label them provisional, and say when they will be reset (usually after the first full period, from the observed spread).
- **Small early cohorts:** report counts next to every rate and read results per customer or community as well as pooled, so one account cannot swing the story.
- State whether visitor counts include anonymous visitors (Pendo counts them by default; see `context-pendo-analytics`).
- Time in product is never a primary metric on its own; if it appears, pair it with a completion or task metric.

## Output

In a product package, the file is `datasets/product/packages/<year>/<slug>/metrics_<slug>.md`. `workflow-launch-monitor` reads the `## Primary Metrics` section (the **Formula**, **Baseline** and **Target** bullets) and skips `## Counter-Metrics`, so keep those two headings and those bullet labels exactly. Outside a package, save where the task says; otherwise `datasets/product/agent-output/YYYY-MM-DD_<feature>-metrics.md`.

```markdown
# Success Metrics: <Feature>

<One or two sentences: the primary metrics and what they say about success. Any assumption that changes how to read the document.>

## Business Context
- **Business model:** <type; payer and users>
- **North Star:** <metric with formula; account and user level where both apply>
- **Mission link:** <how the feature serves the mission and positioning>
- **Chain:** <feature metric -> intermediate metric -> North Star>

## User Journey & Funnel
<One block per side. Per stage: definition, metric with formula, current or estimated conversion to the next stage (say which). The flywheel, if any.>

## Primary Metrics
### 1. <Metric name>
- **Formula:** <numerator> / <denominator>, <period>
- **Baseline:** <value and window, or "first full period after launch">
- **Target:** <value and date>
- **Why:** <why this metric, and its link to the North Star, in one or two sentences>
- **Simple version:** <one sentence a stakeholder can repeat>
- **Source:** <tool and entity or table; "needs tagging" if not instrumented>

### 2. <Metric name>
<same bullets>

## Supporting Metrics
<3-5 metrics, each with formula and purpose.>

## Counter-Metrics
<For each: the metric and formula, which primary metric it guards, what it catches, the acceptable range, and the threshold that triggers action.>

## Monitoring Plan
- **Review:** <cadence and who>
- **Alerts:** <thresholds that trigger a look, and what happens next (`workflow-metric-diagnosis` for an unexplained move)>
- **Deep dive:** <when and on what, for example monthly cohort and segment review>
```

**Feeding a PRD.** The PRD's Metrics and Learning Agenda stays short: the primary metrics become its success metrics, and the one or two most important counter-metrics become its guardrails. The full framework lives in `metrics_<slug>.md`. Product package documents keep the evidence conventions their templates define.

## What good looks like

- North Star and the chain to it stated, not implied.
- The journey mapped for each side, with transition rates.
- Every metric has a numerator, denominator and period; nobody would compute it two ways.
- 1-2 primary metrics, chosen for stated reasons; 3-5 supporting.
- 2-3 counter-metrics per primary, each with a threshold.
- Baselines from data or honestly marked as first-period; targets with dates.
- A monitoring plan someone could run.

## Common mistakes

| Mistake | Fix |
|---|---|
| Starting from metrics, not the North Star | Do step 1 first; the chain is what justifies the metric. |
| "Engagement", "adoption" with no formula | Numerator, denominator, period. |
| Only the final outcome | Map the journey; the leak is usually earlier. |
| No counter-metrics | Every primary metric can be gamed or cause harm somewhere. |
| Fifteen metrics | 1-2 primary, 3-5 supporting. |
| Made-up baselines for a new feature | "First full period after launch". |

## Example (illustrative, condensed)

**Feature:** board-member invoice approvals in the mobile app, for a resident and board-member portal sold to management companies.

- **Business context:** enterprise SaaS, two levels (management companies pay; board members use). North Star: board-member weekly active rate, and accounts whose boards decide invoices in the portal. Chain: mobile approvals -> faster decisions -> less staff chasing, more board activity -> account retention.
- **Journey (board members):** reach = board members with invoices routed to them; activation = first invoice decided on mobile within 30 days of availability; breadth = weekly active board members; depth = share of routed invoices decided in the portal; retention = board members deciding in the portal in 3 of the last 4 months. **Staff side:** communities with board approval routing turned on; staff reminder emails per invoice.
- **Primary 1:** share of routed invoices decided within 3 days. Formula: invoices decided within 72 hours of routing / invoices routed, weekly. Baseline: last 8 complete weeks on web. Target: +15 points by end of next quarter.
- **Primary 2:** share of portal decisions made on mobile. Formula: decisions on the mobile apps / decisions in the portal, weekly. Baseline: first full month after launch. Target: 30% three months after launch.
- **Counter-metrics:** decisions made without opening the attachment (alert if above 25%); decisions reversed within 7 days (alert if above 2%); invoices decided off-platform, as reported by staff (watch for a rise).
- **Monitoring:** weekly review by the product manager; monthly segment review by customer account.
