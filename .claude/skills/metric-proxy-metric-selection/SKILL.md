---
name: metric-proxy-metric-selection
description: Use when the outcome you care about is delayed, abstract or not directly observable (satisfaction, ease, trust, quality, a completed sale) and you need a measurable stand-in - designs a proxy with an exact numerator and denominator, a precise and a simple version, the logic for why it tracks the outcome, counter-metrics, and a validation plan. Used by the metrics-definition, goal-setting and dashboard-design workflows.
---

# Proxy metric selection

Many outcomes worth caring about cannot be counted directly: they take months to show (a resident who stays engaged for years), they are subjective (an approval flow that feels easy), they happen off-platform (a dispute settled by phone), or too many other things move them to isolate the team's effect. A proxy is an observable behaviour that moves with the outcome, defined precisely enough that two people computing it get the same number.

Skip this when the outcome is directly measurable in a reasonable time, when simple event tracking already answers the question, or when the proxy would be more complicated than measuring the real thing.

## Principles

**1. Mathematical precision.** Every metric has a numerator (what is counted), a denominator (over what population), and a period. "Approvals decided within 3 days / invoices routed to the board, per week" is a metric. "Engagement", "better experience" and "satisfaction" with no instrument are not. Prefer rates to raw counts: a count rises and falls with the size of the active population, so a busy week reads as a bad week; dividing by the population the event could happen to (active users, routed items, sessions) separates volume from quality.

When the denominator includes behaviour outside the product (requests that still arrive by phone or email), say where it is recorded and whether it is recorded reliably, and give a weaker fallback (for example volume per hundred households) to use if it is not.

**2. Correlation, stated and tested.** Say why the proxy should move with the outcome (the hypothesis), how you will check that it does (the validation), and keep tracking both when the outcome becomes observable. A proxy whose link was never tested is an opinion.

**3. Two versions.** A precise version for analysis (several signals, subpopulations, more assumptions) and a simple version people can repeat in one sentence and rally around. The simple one is what goes on a slide; the precise one is how you check the simple one is not lying.

**4. Measure user value, not team activity.** "Features shipped" and "guides published" are inputs. The proxy should describe what users did or got.

## Design patterns

- **Behavioural signals.** Intent or satisfaction shows up as behaviour: repeat use, completing the next step, reciprocal actions, not contacting support. Example: "residents resolved their question in the portal" -> a balance or document view not followed by a related support ticket within 7 days.
- **Time-based aggregates.** When single events are noisy, aggregate: time from start to completion, the sum of waits in a process, the share completed within a window. Friction shows up as waiting and as questions asked.
- **Quality indicators.** When quantity is easy but quality matters, bucket or weight: completions without errors or reversals, tasks finished in one session, approvals made after opening the attachment.

Time on page or in the app is a weak proxy for value in task-oriented products, because more time can mean the task got harder. Prefer completion, repeat use, fewer support contacts or fewer frustration events, and if time is used at all, pair it with what was accomplished.

## Steps

1. **Define the true outcome.** What are we ultimately trying to achieve, why is it hard to measure, and when would we know? Write down the ideal metric as if it were measurable.
2. **List observable behaviours.** 5-10 signals that should differ between success and failure, drawn from what the product can track.
3. **Write the formula** for the strongest candidates: numerator, denominator, period, and one sentence on why it tracks the outcome.
4. **Make the simple version.** Can a non-technical stakeholder understand it in one sentence? Trade precision for clarity where needed, and say what was traded.
5. **Name counter-metrics.** For each proxy, ask what could go down if it goes up: what part of the product suffers, what substitution or gaming could happen. 2-3 per proxy (`metric-tradeoff-evaluation` holds the counter-metric method and thresholds).
6. **Plan the validation.** How you will test the correlation (a survey sample, a comparison with the eventual outcome, an experiment that should move both), what result would disprove it, and how often you will re-check.

## Counter-metrics

A proxy can improve while the outcome does not: the behaviour shifted from one place to another (cannibalisation), the team optimised the measure rather than the outcome (gaming), or the gain came at another group's expense. Check metrics in other parts of the product and watch for substitution. Every proxy has potential side effects; "counter-metrics don't apply here" has not looked hard enough.

## What this yields

- The true outcome, stated even if unmeasurable.
- The proxy: formula with numerator, denominator and period; the logic linking it to the outcome.
- A precise version and a simple version.
- 2-3 counter-metrics.
- A validation plan: method, disproving result, cadence.
- Whether it is instrumented today, or what tagging is needed first.

## Example: ease of board invoice approvals (illustrative)

**True outcome:** board members find approving invoices easy and fast enough that management-company staff stop chasing them. Subjective and partly off-platform (some boards still approve by email or phone).

**Precise proxy:** median hours from an invoice being routed to the board to the board's decision, for invoices decided in the portal, plus the share decided in a single session (no return visit needed). Formula: median(decision time - routed time) over invoices decided in the portal in the period; single-session share = decisions made in the session that first opened the invoice / decisions.

**Simple proxy:** share of routed invoices decided within 3 days. Formula: invoices decided within 72 hours of routing / invoices routed to boards in the week. One sentence: "how many board approvals happen within three days."

**Why it tracks the outcome:** friction shows up as delay and as having to come back; fast single-session decisions are what "easy" looks like in behaviour.

**Counter-metrics:** decisions made without opening the invoice attachment (speed through rubber-stamping); decisions later reversed; share of invoices decided off-platform (if the portal flow got harder, boards may go back to email and the proxy would look better on a shrinking base).

**Validation:** a one-question poll to board members after a decision ("how easy was that?") correlated with their decision time; staff reminder emails per invoice should fall as the proxy improves. Re-check quarterly.

## Checking the proxy

Optional; if a source is unavailable, say what could not be checked. IDs and query patterns are in `context-pendo-analytics`.

- **Instrumented?** Find the entity with Pendo `listPagesFeaturesAndEvents` and audit it with `quality-pendo-tag-audit` before using it as a signal. No data is not the same as zero use; it may be untagged. If it is not instrumented, say "needs tagging before measurement can begin" rather than dropping the metric.
- **Does it move with the outcome?** Pull both over the same weekly buckets with Pendo `entityUsageTimeSeries` (or `appUsageTimeSeries` for app level). Drop the in-progress current week.
- **Account-level adoption** ("how many customers turned this on"): Pendo `entityUsage` with `groupBy: "account"` on the feature's ID, from launch onward. Say plainly that this counts customers with usage, a stand-in for customers who enabled it.
- **Survey and support signals** for validation or counter-metrics: Pendo `surveyScores` or `guidePollResponses`; Zendesk ticket volume or CSAT via `context-databricks-analytics`.
- For a new feature, validate inside its lifetime only.
