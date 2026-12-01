---
name: metric-root-cause-diagnosis
description: Use when a metric dropped or spiked unexpectedly and you need the method for finding why - verifies the data is real, narrows the scope across people, geography, technology and time, brainstorms intrinsic and extrinsic causes, and tests them with a hypothesis table, treating "expected variation" or "measurement artifact" as a valid answer. The full investigation and report is workflow-metric-diagnosis.
---

# Root cause diagnosis

The investigation method. `workflow-metric-diagnosis` wraps it with inputs, impact sizing and the report; use this skill on its own when you need the method inside other work (a tradeoff decision, a dashboard alert, a launch check).

## Stance

Investigate "what changed and what explains it", not "why did it get worse". Most metric problems are narrower than first stated: one user group, one platform, one set of customers, one window. Narrow the scope before hypothesising, because a precise problem statement rules out most causes on its own. A change that turns out to be expected, seasonal, a measurement artifact or a return to a normal baseline after an inflated one is a complete diagnosis; never promote a weakly fitting hypothesis just to name a culprit.

## 1. Is the number real?

Before any product hypothesis, confirm the data:
- Is tracking working and the data fresh? Do two sources (Pendo and support volume, web and mobile, two related metrics) agree?
- Is the sample big enough, and are the periods comparable (same length, same days of the week, same point in billing or due-date cycles)?
- Red flags for a tracking or pipeline problem: an exact zero, a cliff at midnight, a move visible in only one source, timing that coincides with a release that touched tagging or the frontend.

Data-handling notes that catch common false alarms:
- **Partial periods.** A Pendo weekly series that ends today includes the in-progress week, which reads as a collapse. Compare complete periods only.
- **Rolling averages.** If the metric is a rolling average, look at the underlying per-period values. A rolling average can fall for weeks only because an earlier spike (a due-date cycle, a campaign) is leaving the window while the underlying series is flat.
- **Tags and metadata.** If a page or feature tag, or a metadata field, drives the number, run `quality-pendo-tag-audit` before trusting it. A frontend change can break click tagging or metadata while page views still count.

If the data is wrong, the diagnosis is the data problem: say what is broken, what the true number likely is, and stop there unless the true number still moved.

## 2. Narrow the scope across four dimensions

Segment the change and record what did not move as carefully as what did.

- **People:** user type or role (residents, board members, staff), new versus returning, frequent versus occasional, customer account (which management companies or communities), plan or module.
- **Geography:** region, time zone, state-specific rules or calendars.
- **Technology:** web versus native mobile, iOS versus Android, browser, app version, device.
- **Time:** exact onset, gradual or sudden, day-of-week or time-of-day pattern, recurring or one-off, seasonal or calendar effects (holidays, month-end, due dates, fiscal year-end).

The output is a narrow statement ("board-member approvals down 20% since the 4th, all platforms, concentrated in three customer accounts; board logins flat"), not "usage is down". If data cannot answer a dimension, say so; in an interactive session, ask the operator the specific question.

## 3. Brainstorm causes, intrinsic and extrinsic

**Intrinsic (things the company did):** releases, bugs, UI changes, configuration or setting changes (including a customer changing their own configuration), experiments, pricing or policy changes, performance or infrastructure problems, other teams' launches, support-process or communication changes.

**Extrinsic (the world outside):** seasonality and calendar, customer events (a customer onboarding or leaving, a mass communication), competitor moves, economic or market shifts, regulation, platform changes (app-store or OS updates), news.

List 4-6 causes covering both, plus a row for "no defect: expected variation or measurement". Check intrinsic causes first, because they are the most actionable, but always list extrinsic ones; "it's obviously the release yesterday" is the most common premature conclusion.

The people who would know (engineering about deploys, customer success about tickets and complaints, sales about competitors and customer events, marketing about campaigns) are worth asking in an interactive session. In a background run, use the data sources that stand in for them (below) and list the questions you could not answer.

## 4. Test with the hypothesis table

Rows are causes; columns are the observations from step 2, including what did not move. In each cell, write what the cause predicts for that observation (up, down, no change, or unsure), then mark whether it matches what happened.

- A cause whose predictions all match stays in.
- A cause with a clear contradiction is ruled out, with the reason.
- If several survive, find the observation that would separate them and get it (another segment, another source, the timing of a specific release).

Narrow to the 1-2 most likely causes, each with a confidence level (high, medium, low) and the evidence for and against.

## Common patterns

| Pattern | Likely causes | Check |
|---|---|---|
| Gradual decline over weeks | Degrading experience or performance, seasonal trend, competitor, behaviour shift | Same period last year; performance trend; support volume |
| Sudden drop | Release bug, broken integration, tracking break, external event | Releases in the prior 48 hours; error and support spikes; tags |
| Recurring pattern | Day-of-week or billing-cycle behaviour, batch jobs, time zones | Several weeks and cycles side by side |
| One segment only | Platform-specific bug, customer configuration, targeted competitor, experiment | Reproduce on that segment; experiment assignments; that account's settings |
| Gradual shift after a release | Side effect of a product change | Adoption of the changed feature; before/after funnels |
| Exact numbers, midnight timing, one source | Tracking or pipeline | Tags and data freshness |

## What this yields

- Data-validity verdict.
- The narrowed problem statement, with affected and unaffected segments.
- 4-6 hypotheses (intrinsic and extrinsic) and the hypothesis table.
- The most likely cause or top 2-3 with confidence, or "expected variation" / "measurement artifact".
- The data point that would confirm it, if it is not confirmed.

## Common mistakes

| Mistake | Fix |
|---|---|
| Hypothesising before narrowing | Segment on four dimensions first. |
| Only internal causes | Always list extrinsic ones. |
| Accepting the first hypothesis that fits | Fill the table for all of them. |
| Skipping the data check | Confirm the number is real first. |
| Rolling back before understanding | Diagnose, then decide. |
| Counts where a rate is needed | If the denominator moved, the count moves without anything being wrong. |

## Example: board approvals down 20% (illustrative)

**Initial statement:** board-member invoice approvals completed per week fell 20% over two weeks.

**Data check:** approvals and approval-button clicks agree; complete weeks only; no midnight cliff. Real.

**Narrowed:** all platforms equally; concentrated in three management-company accounts, flat elsewhere; began the week of the 4th; board-member logins in those accounts flat.

**Hypotheses and table:**

| Cause | Three accounts only | All platforms | Logins flat | Fits? |
|---|---|---|---|---|
| Release changed the approvals screen | No: all accounts | Yes | Yes | Ruled out |
| Approve-button tag broke | No: all accounts | Yes | Yes | Ruled out |
| Those accounts changed approval routing settings | Yes | Yes | Yes | Possible |
| Fiscal year-end, fewer invoices raised | Yes, if they share a fiscal calendar | Yes | Yes | Possible |
| Holiday week | No: all accounts | Yes | Yes | Ruled out |

**Separating data:** invoices routed to boards in those accounts fell 35% in the same weeks, and the accounts raised their board-approval threshold on the 3rd. **Cause:** fewer invoices need board approval, so fewer approvals happen. Not a defect. **Lesson for the metric:** track the approval rate (decided / routed) rather than the count, so a change in volume does not read as a change in behaviour.

## Where the evidence comes from

Optional; if a tool is unavailable, say which evidence is missing and continue. Pendo is the first source for usage questions; `context-pendo-analytics` has the subscription, app IDs and patterns.

- Series: Pendo `appUsageTimeSeries` (weekly or daily, per app; native mobile apps are separate apps) and `entityUsageTimeSeries` for one page, feature or track event.
- What moved most: Pendo `aggregateEntityUsage` with `compareToDateRange` and `sortBy: "change_uniqueVisitors"` or `"change_totalEvents"`.
- Segments: Pendo `appUsage` with `groupByMetadata` on a `current.*` key (most `historic.*` keys are not promoted in this subscription; say the split uses today's value), or a saved segment from `segmentList` passed as `segmentPipeline`. Check field names with `visitorMetadataSchema` or `accountMetadataSchema`.
- UX evidence: Pendo `sessionReplayList` with `frustrationTypes` (rageClick, errorClick, deadClick, uTurn); 31-day maximum window. Native mobile reports rage clicks only.
- Customer signals: Pendo `getFeedbackItems` with `filters.alerts` (["Churn Risk", "High Frustration"]) over the investigation dates.
- Databricks (`context-databricks-analytics`; catalog from `python3 scripts/profile_lib.py --databricks-catalog`): Zendesk daily ticket volume for timing and customer-reported issues; Gong tracker mentions for competitor or customer events. Release history comes from Jira (the Jira MCP or the Jira tables described there).
- Release status in Jira or older documents can lag what actually shipped. Treat "what shipped when" from those sources as a hypothesis to confirm.
