---
name: workflow-metrics-definition
description: Use when a new product, feature or initiative needs its success metrics defined (for a PRD, a product package, a launch, or a team that lacks clear metrics) - works from North Star to journey to proxies to counter-metrics and produces 1-2 primary metrics with formulas, baselines and targets, supporting metrics, counter-metrics with thresholds, and a monitoring plan. Inside a PRD it runs in package mode and writes only the PRD's metrics block and measurement requirements.
---

# Metrics definition

Answers "how will we know this worked?" before the work ships. The method runs from the company's North Star down to the feature: North Star, then the user journey, then measurable proxies, then counter-metrics, then a short prioritised list with exact definitions. Each step has a sub-skill that holds its method; open it when you reach that step (they are in `.claude/skills/<name>/SKILL.md`).

There are two ways to run it. Standalone, it produces the full metrics document described below. Inside a product package's PRD phase it runs in **package mode** (its own section below): the same method, used as reasoning, with a small output written straight into the PRD.

**Restraint.** Metric work tends to sprawl: every stage of the journey suggests another number, and each one looks reasonable on its own. A team acts on a few metrics it understands, not on fifteen it half-trusts. Prefer fewer metrics, each interpretable on its own and each tied to a decision; leave the rest as context or leave them out.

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

In a product package, the file is `datasets/product/packages/<year>/<slug>/metrics_<slug>.md` (written in package mode only for Enable launches or on request). It is supporting work: the PRD's Metrics and Learning Agenda is the source `workflow-launch-monitor` reads, and when the two disagree the PRD wins. Outside a package, save where the task says; otherwise `datasets/product/agent-output/YYYY-MM-DD_<feature>-metrics.md`.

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

**Feeding a PRD.** Use package mode, below. The PRD carries the metrics; this document, when it exists, holds the fuller reasoning behind them.

## Package mode (inside a PRD)

A counter-metric's "act if" names the action, and the action is something the team does (pause the rollout, talk to the customer, review the design), never a new limit or control placed on customers.

Used by `workflow-prd-creation` in a product package's PRD phase. The output is the PRD's `## Metrics and Learning Agenda` block and the rows of its Measurement Requirements table, both shaped by `datasets/product/templates/prd-template.md`. Package conventions (evidence labels, IDs, no fabrication, run modes) are in `datasets/product/templates/README.md`.

1. **Start from the outcome we actually want to drive.** Read the context brief, the one-pager's outcome line and the PRD's Why. Ask what a customer or the management company would call success, then find the metric closest to that outcome that the team can move and read early. That is M-1. The business model and North Star come from the brief and the company's own strategy documents; package mode needs no profile.
2. **Reason through the method, don't write it out.** Steps 1-4 above (North Star chain, journey, proxies, counter-metrics) shape the choice. Only their conclusion appears, as the one-line **Why these metrics** chain.
3. **Keep it small.** Exactly one primary, up to two supporting, one or two counter-metrics. A supporting metric earns its place by explaining M-1 (where it leaks, or who it reaches); a counter-metric by naming the harm most likely to follow, at a volume large enough to show a change; one whose expected count is too small to move (a handful of tickets a month) is replaced or dropped.
4. **Check what exists before naming instruments.** Look at the shipped product's source code wherever your setup keeps it (a local checkout, GitHub, Azure DevOps) and at the analytics tool for existing events, pages and features, so instrument names match. Mark a metric `Yes` only when its source already returns data, otherwise `Needs: I-n`. Unshipped or old code is not a baseline or a source.
5. **Write the measurement requirements.** One I-row per instrument to build or confirm, with its owner role and when it must exist: Milestone 1, or no later than the milestone whose metric it feeds. If the old flow will be removed or replaced, capturing its baseline before cutover is its own row. The aim is numbers readable the day Milestone 1 ships, with no scramble at the end. Choose a tagging approach that survives the change: explicit tracked events for dynamic or changing screens rather than click-tagging that breaks when the page moves.
6. **Baselines and targets.** A baseline is a value with its window from data, or says how and when it is captured ("first full period after Milestone 1"). Targets use relative dates. With no measured baseline, the target is a direction and size relative to the first period, not a precise number; never rest a target on an open question. Counter-metric thresholds before launch are judgment values, labelled provisional, reset after the first full period.
7. **Measurement plan.** When the first read happens and how often after, the owner role, and the decision each result informs.

Metric targets are the PM's call: ask when interactive; in a background run write them marked *(proposed)*. Write `metrics_<slug>.md` only for an Enable launch or when asked; it must not contradict the PRD.

## What good looks like

- North Star and the chain to it stated, not implied.
- The journey mapped for each side, with transition rates.
- Every metric has a numerator, denominator and period; nobody would compute it two ways.
- 1-2 primary metrics, chosen for stated reasons; 3-5 supporting.
- 2-3 counter-metrics per primary, each with a threshold.
- Baselines from data or honestly marked as first-period; targets with dates (relative dates in a package).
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
