---
name: metric-tradeoff-evaluation
description: Use when improving one metric harms another (a change with mixed results, a counter-metric to define, or a target whose cost needs weighing) - ranks the metrics by strategic importance, separates short-term from long-term effects, segments who is helped and hurt, checks flywheel impact, and works through mitigations before any binary ship-or-rollback call. The full recommendation for a shipped change is workflow-tradeoff-decision.
---

# Tradeoff evaluation

Mixed results are normal. The question is rarely "ship or roll back" but "ship to whom, in what form, watching what". This skill holds the method for weighing a conflict. `workflow-tradeoff-decision` wraps it with the evidence gathering and the recommendation for a shipped change; `workflow-metrics-definition`, `workflow-dashboard-design` and `workflow-goal-setting` use it to name counter-metrics and to weigh how aggressive a target should be.

When all metrics are clearly up or clearly down, or the harm is minor and the stakes low, make the call quickly instead.

## Principles

**1. Default to "it depends", then say on what.** Replace "should we ship this, yes or no?" with "should we ship this to everyone, to some groups, or iterate first?". Mixed totals are often a clean win for one group and a loss for another: new versus established users, frequent versus occasional users, one user type versus another (residents and board members), one customer account versus the rest, one platform versus another.

**2. Long-term strategic value outranks short-term gains.** When in doubt, choose the option that reinforces the company's positioning, strengthens the core value proposition, builds a durable advantage, and serves the mission beyond this quarter's number.

**3. Mitigate before rolling back.** Understand why each metric moved, find which part of the change caused the harm, and look for a partial fix that keeps the gain. Analyse, hypothesise a modification, test it, and only then consider a full rollback. If nobody yet knows why a metric moved, diagnose it first (`metric-root-cause-diagnosis`).

**4. Time is not automatically good.** More time on a page or in the app can mean users are slower or stuck, especially in task flows. Read time alongside what users did (tasks completed, frustration, support contacts) before counting it as a gain.

## Frameworks

**Strategic positioning.** Which metric reinforces what the company is? Rank the metrics by strategic importance and say why. A gain on the strategic metric can justify a loss on a secondary one; the reverse rarely holds. The North Star and mission from `metric-north-star-alignment` are the tie-breaker.

**Short term versus long term.** Classify the change:

| Short term | Long term | Reading |
|---|---|---|
| Gain | Gain | Ship. |
| Gain | Loss | Risky: usually a vanity metric up while a loop metric falls. |
| Loss | Gain | Consider, if the short-term cost is affordable. |
| Loss | Loss | Don't ship. |

Short term is this quarter's revenue, conversions and volume. Long term is retention, network or loop effects, trust and positioning. Also ask about irreversibility: what becomes locked in, and what habits are we teaching users?

**Flywheel impact.** Identify the behaviours that create triggers (notifications, messages, a resident's request that a staff member answers), bring users back, or create value for other users. Protect those even at some cost elsewhere. The test: is this change improving a metric that does not drive the loop while weakening one that does?

**Lifecycle segmentation.** Different metrics matter at different stages of a user's life. New users need to reach first value and build a habit; established users can bear more prompts, upsells or density. A gradient (different treatment by tenure or depth of use) often beats one experience for everyone.

**Revenue, short and long.** Immediate revenue (this quarter's conversions, transaction volume) versus lifetime value (retention, expansion, stronger lock-in, competitive position). In B2B, account retention and expansion usually dominate.

## Mitigation options

Work through these before recommending a binary call:

1. **Segmented rollout:** ship to the groups where the result is net positive, iterate for the rest.
2. **Targeted modification:** keep the part that creates the gain, change the part that causes the loss.
3. **Compensation:** accept the loss and boost a complementary path to the same value.
4. **Gradual rollout with monitoring:** step up exposure (for example 10%, 25%, 50%) with a holdback group, watching for delayed effects, effects that only appear at scale, and interactions with other features.
5. **A/B/C test:** original versus full change versus a modified version.
6. **Threshold-based:** ship with an agreed acceptable range for the losing metric, an alert, and a rollback trigger if it is crossed.

## Counter-metrics

Every primary metric gets counter-metrics: what could go down if this goes up. Look for cannibalised features, quality degradation (more volume, worse outcomes), unsustainable growth (activity masked by a one-off push), support load, satisfaction and frustration, and the other side of the product. For each, state what it catches, the acceptable range, and the threshold that would change the decision. 2-3 per primary metric is usually enough.

## Steps

1. **Identify the conflict.** Which metrics went up, which down, by how much (absolute and relative), and is each difference real (sample size, significance, enough time)?
2. **Apply the strategic lens.** Rank the metrics by strategic importance, flywheel role and link to the North Star.
3. **Segment.** Does the tradeoff differ by group? Which groups are net positive, which net negative, which matter most long term?
4. **List mitigations.** 3-5 options from the list above, each with what it preserves, what it addresses, feasibility and risk.
5. **Recommend.** Ship fully, ship to some groups, iterate first, roll out gradually, or roll back, with the rationale, the risks, and what to monitor.

## What this yields

- The conflict, quantified.
- A strategic ranking of the metrics, with reasons.
- The short/long-term classification and the flywheel read.
- The segment split.
- 3-5 mitigations weighed, and the chosen path with risks and monitoring.

## Common mistakes

| Mistake | Fix |
|---|---|
| Ship-or-rollback only | Work through segmentation and mitigation first. |
| Netting all metrics as equals | Rank by strategy; use the North Star as tie-breaker. |
| Ignoring loops | Ask what drives return visits and triggers. |
| One experience for every user | Check new versus established, and each user type. |
| Rolling back before diagnosing | Understand why before reversing. |
| "All metrics must go up" | Tradeoffs are normal; choose deliberately. |

## Example: one-tap payment on mobile (illustrative)

A resident portal adds a one-tap "pay balance" button to the mobile home screen. After four weeks: one-off payments made on mobile +12%; autopay enrolments -6%; time in app per session -15%.

- **Strategic ranking:** autopay ranks above one-off payments. It is the long-lived behaviour that keeps residents current, reduces late fees and collection work for the management company, and cuts support calls. Shorter sessions are not a loss here; residents finished faster.
- **Short/long term:** short-term gain (more payments on time this month), long-term risk (fewer residents on the recurring habit). Classified as risky.
- **Segments:** residents already on autopay are unaffected; new residents (first 90 days) account for most of the enrolment drop, because the button lets them skip the autopay prompt.
- **Mitigations:** show an autopay offer on the payment confirmation (targeted modification); hide the button for residents in their first 90 days until they have seen the autopay prompt (segmented); set a threshold that autopay enrolments recover to within 2% of baseline in four weeks.
- **Recommendation:** iterate first. Keep the button, add the confirmation offer, and roll back the button for new residents if enrolments have not recovered by the threshold date.
