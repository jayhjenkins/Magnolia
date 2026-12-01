---
name: metric-north-star-alignment
description: Use when a product or feature metric needs to be tied to company-level success - identifies the business model and its North Star, builds the chain from a feature metric through intermediate metrics to the North Star, states the mission link, and narrows 3-7 candidates to 1-2. Used by the metrics-definition, goal-setting, metric-diagnosis, tradeoff-decision and dashboard-design workflows.
---

# North Star alignment

Every metric a team commits to should explain how moving it helps the company. This skill finds the company's North Star from how the company makes money, then builds a chain from the feature's own behaviour up to it, so the team works on something it can move and leadership can see why it matters.

Use it when defining success for new work, when a target must ladder to a company goal, when two metrics conflict and you need to know which matters more, or when someone asks "how does this tie to company goals?". It adds little for purely operational metrics (deploy frequency, bug counts) or internal tools with no customer or revenue link.

## 1. Identify the business model

Ask how the company makes money: who pays, and what drives revenue (attention, subscriptions, transactions, basket size). Most companies fit one of five patterns, and each has a standard North Star:

| Business model | North Star | Notes |
|---|---|---|
| User-generated content + ads | Monthly active users; time on site | Time matters here only because attention is what is sold. |
| Consumer freemium | Monthly active users; free-to-paid conversion | Avoid ARPU/ARPA: the product team rarely controls price. |
| Enterprise SaaS | Active users (adoption); free/trial-to-paid conversion | Also seat expansion within accounts; feature adoption as a leading indicator. |
| Two-sided marketplace | Active users on each side, measured separately; transactions per period | A healthy marketplace balances supply and demand; one side alone misleads. |
| E-commerce | Active shoppers; average order value | Larger baskets mean more revenue per transaction. |

If the company seems not to fit, it is usually a blend; name the dominant pattern and the secondary one. State the model explicitly even when it seems obvious, because the rest of the chain depends on it.

**B2B products where the payer is not the user.** Read the company and products from `profile/profile.yaml`. Many B2B products, including a resident and board-member portal sold to management companies, have a paying customer (the organisation) and end users (its staff, or the people it serves). Treat this like a marketplace with two levels and measure both:

- Customer (account) metrics: accounts that have turned a feature on or use it, active accounts, accounts expanding. Revenue follows adoption, retention and expansion at this level.
- End-user (visitor) metrics: weekly active users, task completion, repeat use, for each user type (for example residents and board members).

A feature can win at one level and not the other. Say which level the North Star sits at and carry both through the chain.

**Time on site is not a North Star outside ad models.** In a task-oriented product, more time can mean the task got slower or harder. It never stands as a value metric on its own; pair it with what users accomplished.

## 2. Map the North Star

From the model, name the primary North Star (usually an active-user measure plus one value measure), say how revenue follows it, and write it as a formula: what is counted, over what population and period. "Weekly active residents = distinct logged-in residents with at least one session in a Sunday-to-Saturday week" is a North Star; "engagement" is not.

## 3. Build the chain with intermediate metrics

Most features cannot move a company-wide North Star visibly on their own. Build the chain:

```
Feature metric -> Intermediate metric -> North Star
```

An intermediate metric must be:
1. Directly measurable by the team (it is instrumented, or can be).
2. Plausibly correlated with the North Star, with the logic stated.
3. Actionable: product changes the team controls can move it.

Brainstorm 3-7 candidates that cover different parts of the journey (exploration, activation, core behaviour, repeat use, quality). For each, write one sentence on why moving it should move the North Star. Where the true outcome is hard to observe, design the metric with `metric-proxy-metric-selection`; to lay candidates along the journey, use `metric-funnel-metric-mapping`.

## 4. State the mission link

The North Star is necessary but not sufficient. Say how the work serves the company's mission and positioning, not only revenue: what non-financial value it creates, and whether it strengthens the core value proposition. This matters most when metrics later conflict, because the mission is the tie-breaker between two metrics that both look good financially (`metric-tradeoff-evaluation`).

## 5. Prioritise to 1-2

From the candidates, pick 1-2 primary metrics and keep 3-5 as supporting:
- Which can the team move most directly?
- Which has the clearest, shortest link to the North Star?
- Which gives an early (leading) signal rather than hindsight?
- Which can be explained in one sentence?

Record why the winners won. Ten equally weighted metrics tell a team nothing about what to do.

## What this yields

- Business model, named, with the secondary pattern if blended.
- North Star with a formula, at account and user level where both apply.
- The chain from feature metric through intermediate metric(s) to the North Star, one sentence of logic per link.
- Mission link, in one or two sentences.
- 3-7 candidates, with 1-2 prioritised and the reason.

## Common mistakes

| Mistake | Fix |
|---|---|
| "Engagement" with no definition | Write the numerator and denominator. |
| ARPU when the team cannot set price | Use conversion or usage frequency. |
| One side of a two-sided or B2B product | Measure each side (or each level) separately. |
| No intermediate metric | Find the measurable step the team controls. |
| Revenue only, no mission | Say what the work does for the customer and the positioning. |
| Ten metrics, no priority | 1-2 primary, 3-5 supporting. |

## Example: board-member approvals on mobile (illustrative)

A resident and board-member portal is sold to management companies, which pay per community. The team is adding invoice approvals to the mobile app for board members.

- **Business model:** enterprise SaaS with two levels. Management companies pay; residents and board members use it. Revenue follows management-company retention and expansion.
- **North Star:** at account level, management companies whose boards actively use the portal; at user level, board-member weekly active rate = board members with a session in the week / board members with portal access.
- **Chain:** approvals completed on mobile (feature) -> median days from invoice routed to board decision (intermediate) -> board-member weekly active rate and fewer staff hours chasing approvals (North Star, account value).
- **Mission link:** boards govern their community with less friction; the management company looks more responsive to the boards it serves.
- **Candidates:** share of routed invoices decided on mobile; median days to decision; share decided within 3 days; board-member weekly active rate; approvals reopened or reversed (quality); staff reminder emails sent per invoice.
- **Primary:** median days to decision (the outcome boards and staff feel) and share decided on mobile (adoption, the leading signal). The rest are supporting or counter-metrics.

## Checking against live data

Optional; if a source is unavailable, say which check was skipped and continue. IDs and patterns are in `context-pendo-analytics` (subscription from `python3 scripts/profile_lib.py --pendo-subid`, apps from `analytics.pendo.app_ids` in `profile/integrations.yaml`).

- Current actives: Pendo `appUsageTimeSeries` (`period: "weekly"`); drop the in-progress week, which reads as a drop.
- Stickiness: Pendo `appUsage` with `stickinessMeasures` (for example `wauMauStickiness`); don't divide counts from separate calls.
- Account-level adoption: Pendo `entityUsage` with `groupBy: "account"` on the feature's page or feature ID.
- Engagement score: Pendo `productEngagementScore` (adoption, stickiness, growth; 180 days maximum) to see which component the North Star relates to.
