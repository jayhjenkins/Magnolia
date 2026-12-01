---
name: metric-funnel-metric-mapping
description: Use when a product or feature's metrics need to be laid out along the user journey - breaks the journey into reach, activation, engagement (breadth and depth) and retention, assigns volume and quality metrics per stage, measures the transitions to find where value is lost, and maps the flywheel. Used by the metrics-definition, dashboard-design and tradeoff-decision workflows.
---

# Funnel metric mapping

A single North Star says whether the product is healthy, not where it is leaking. Laying metrics along the user journey shows where users find value, where they drop off, and how stages feed each other. Use it when defining metrics for new work, structuring a dashboard, or locating where a change helped or hurt. Skip it for a feature too small to have a journey, or a one-off outcome measured at a single point.

## The stages and what belongs at each

| Stage | Definition | Metrics that belong here | What matters |
|---|---|---|---|
| **Reach** | Users become aware of or can access the product | Invitations sent, eligible users, landing or entry-page visitors, sign-up page views, campaign or notification clicks | Volume entering the top |
| **Activation** | Users finish setup and reach a first-value moment | Account setup or first-login rate, setup completion, time to first value action, setup abandonment | How efficiently reach turns into use |
| **Engagement: breadth** | Users come back and use the product regularly | Daily/weekly/monthly actives, session frequency, feature adoption rate | How often and how widely people return |
| **Engagement: depth** | Users complete the actions that create value | Tasks completed (payments, requests submitted, approvals decided), value-realisation events, two-way interactions | Real value exchanged, not browsing |
| **Retention** | Users keep returning over time | Returning-user rate, cohort retention curves, active weeks per month, churn | Habit and long-term stickiness |

Add **expansion** where it applies (seats added, communities or modules turned on, tier upgrades), which in B2B products happens at the account level.

Two stage-specific cautions. Time in product belongs to breadth at most, never depth: in a task-oriented product more time can mean slower or harder, so pair it with what users completed. And "activated" must be defined precisely (which event, within what window); "users who signed up" is not activation.

## Variations by product type

- **Two-sided or multi-sided products:** map each side as its own funnel and add a balance metric. In a marketplace that is supply and demand by region and time. In a B2B product the sides are often the people who configure or administer (management-company staff turning a feature on, setting it up) and the people who use it (residents, board members). Each side has its own reach-to-retention path; say how one feeds the other.
- **Content or communication products:** separate creators from consumers. Creators drive consumer engagement (more posts or announcements give readers a reason to come back).
- **SaaS:** the user funnel (trial or invite, first core action, weekly use, renewal) plus the account funnel (adoption across seats or communities, expansion).

## Steps

1. **Map the journey.** What is the first touchpoint? What setup is required? What is the core value action? How does a habit form? Sketch the stages for each side.
2. **Assign metrics.** For each stage: what defines success, what the key conversion event is, one volume metric and one quality metric. 1-3 metrics per stage, each with an exact formula (`metric-proxy-metric-selection` when the outcome is indirect).
3. **Measure the transitions.** Conversion between adjacent stages and the time it takes. The biggest drop is usually where the work should go.
4. **Find the flywheel.** Does the output of one stage feed the input of another? Network effects, notifications, one side creating value for the other. Map the loop and name the metric that drives it.
5. **Prioritise.** The 1-2 most actionable metrics per stage, the weakest transition, the weakest link in the flywheel. Not every metric is equal.

## Transitions: where value is lost

Compute reach-to-activation, activation-to-engagement and engagement-to-retention, plus time to convert (time to first value, time to a weekly habit).

Rough heuristics from consumer products, useful only until the product has its own history: under about 20% reach-to-activation suggests onboarding friction; under about 50% activation-to-engagement suggests the first-value moment is not compelling; under about 40% engagement-to-retention suggests value is not sustained. Replace these with the product's own past rates and comparable features as soon as they exist; a B2B task product with infrequent needs (paying dues monthly) will have very different natural rates from a social app.

## Infrequent needs

Some products serve a need that comes up a few times a year (reporting a broken gate, disputing a charge). Weekly activity and "active in 3 of 4 weeks" mean little there. Pick the period to match how often the need naturally arises, judge activation against the people who had the need (not everyone with access), and measure retention per need: when the user has the next problem, do they use the product again?

## Quantity and quality

More users is not always more value. Pair each volume metric with a quality one so a stage cannot look healthy on counts alone:
- Activation quality: reached the first-value action, not just finished setup.
- Engagement quality: two-way and value-creating actions over one-way browsing.
- Retention quality: regular, task-completing users over marginal ones; promoters over detractors.

Tiering helps: instead of one flat activation number, show setup complete, first task complete, first task repeated.

## Flywheels

A flywheel is a loop where one stage's output feeds another's input. Find what creates triggers (notifications, messages), what brings users back, and what creates value for other users. Protect the metrics that drive the loop; a change that grows a non-loop metric while shrinking a loop metric is a long-term loss even when totals look fine (`metric-tradeoff-evaluation`).

## What this yields

- Stages per side, each with 1-3 metrics (volume and quality) and exact formulas.
- Transition conversion rates and times, measured or estimated (labelled which).
- The flywheel, with the metric that drives it.
- The priority: which stage and transition to work on.

## Common mistakes

| Mistake | Fix |
|---|---|
| Only measuring retention | Retention can't be fixed without knowing which earlier stage leaks. |
| Same metric at every stage | Use stage-appropriate metrics. |
| Counts only | Add a quality metric per stage. |
| No transition rates | Measure conversion between stages. |
| One funnel for a two-sided product | One funnel per side, plus balance. |
| "Activated" undefined | Name the event and the window. |

## Example: new-resident onboarding (illustrative)

A resident portal is turned on for a community by its management company. Two sides:

**Management-company staff (configure):** reach = communities where the portal is available; activation = communities with resident invitations sent; engagement = communities where staff post announcements or enable payments in the portal; retention = communities still sending portal communications each month.

**Residents (use):**
- Reach: residents invited (eligible residents with a login provisioned).
- Activation: residents who log in successfully at least once within 30 days of invitation / residents invited. Quality: share whose first login needed no password reset or support contact.
- Breadth: weekly active residents / residents with access.
- Depth: residents who complete a task in the week (payment, request submitted, document opened) / weekly active residents.
- Retention: residents active in at least 3 of the last 8 weeks; autopay enrolment as the long-lived signal.

**Weakest transition:** typically invitation to first login, which also shows up as support calls at go-live. **Flywheel:** more residents self-serving -> fewer calls to the management company -> the company moves more communication into the portal -> residents get more reasons to log in.

## Measuring it in Pendo

Optional; IDs and patterns are in `context-pendo-analytics`. Resolve page or feature names with Pendo `listPagesFeaturesAndEvents`, and audit any ID you rely on with `quality-pendo-tag-audit`.

- Ordered steps: Pendo `queryFunnel` with 2-3 `steps` (each `{kind, id}`); returns conversion and time between steps. Use `funnelBy: "object"` when the unit moving through the steps is a business object (a request, an invoice) rather than a person.
- Activation and early retention: Pendo `cohortRetentionCurve` with `cohortMode: "first"` (`scope` page, feature, trackEvent or productArea).
- Stage volumes over time: Pendo `entityUsageTimeSeries` per entity; `aggregateEntityUsage` with an inline `productArea` list to count a set of entities as one deduplicated population (never add unique-visitor rows together).
- Account side: Pendo `entityUsage` with `groupBy: "account"`.
- For a recently launched feature, measure inside its lifetime in weekly periods; a monthly or six-month retention curve on a ten-week-old feature describes who is in the segment today, not retention.
