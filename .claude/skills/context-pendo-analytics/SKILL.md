---
name: context-pendo-analytics
description: Use when pulling Pendo product analytics data for prioritization, decision-making, or feature analysis - connects to Pendo MCP server to query page/feature usage, visitor behavior, segment data, customer feedback (Listen), session replays, and AI agent analytics for the operator's products
allowed-tools: Read, Grep, Glob, Bash
---

# Pendo Analytics

This skill holds what the Pendo MCP server cannot tell you about itself: where this install's IDs live, the quirks of this subscription, working query shapes for the questions the operator asks most, and how to report results. For each tool's parameters, read the tool's own description.

**Tool names.** Tools are named here by their bare Pendo name ("Pendo `entityUsage`"). The full name carries a prefix that depends on how the Pendo server was connected (for example `mcp__pendo__entityUsage`); use whichever Pendo prefix your session has. Only the read tools are used here; never create, update or delete segments, guides, feedback or ideas from an analysis.

## IDs come from the profile

- **Subscription:** `python3 scripts/profile_lib.py --pendo-subid` (or `profile/integrations.yaml` → `analytics.pendo.subscription_id`). Every call needs `subId`. If `analytics.pendo.provider` is `none` or the value is empty, Pendo is not configured: say so and stop. Never guess a subscription ID.
- **Apps:** `analytics.pendo.app_ids` in `profile/integrations.yaml`, a name → appId map. Look the app up by name. If the map lacks the app you need, `listAllApplications` lists every app in the subscription with its platform; confirm with the operator before relying on an app that is not in the profile, and suggest adding it there. If the map is empty, ask which app to target.
- **Segments:** pass a saved segment as `segmentPipeline: "<segmentId>"`. For anything else (one account, one visitor, a metadata rule), call `buildPendoSegment` once and pass its `<pipeline>` output verbatim. A pipeline built from an account rule works as a scope for the usage tools.

## Quirks of this subscription (verified 2026-11-30)

**Counting visitors**
- Anonymous visitors are counted by default (`includeAnonymous: true`). On the main web app they are roughly 40-50% of weekly visitors (one Nov 2026 week: 459,288 with, 224,599 without). Every established scorecard and Rocks number uses the default. Pass `includeAnonymous: false` only when the question is about logged-in users, and say which you used.
- `lastNDays` covers complete days and excludes today. For a window that must include a given date, use `type: "absolute"` with explicit start and end dates.
- Weekly buckets run Sunday to Saturday, US Eastern. `appUsageTimeSeries` rows can come back out of date order: sort by `bucket`.
- Never add per-entity or per-app unique-visitor rows together; a visitor active on several is counted once per row. Use the `summary` of one scoped call (`productArea` inline list, or `appIds`) for a deduplicated total. Event and frustration totals do add up.
- For stickiness (DAU/MAU, WAU/MAU) use `appUsage` `stickinessMeasures`, not ratios of separate calls; the tools warn that hand-built ratios do not match Pendo's method.

**Apps and native mobile**
- Native mobile traffic lives in separate mobile apps (an Android and an iOS app per product), not in the web app. Find them with `listAllApplications` (platform `android` / `ios`). Native mobile apps report rage clicks but zero dead clicks, error clicks and U-turns, so frustration comparisons between web and mobile are not like for like.
- The native SDK's visitor fields (`visitor.agent.mobileplatformos`, `mobilewhitelabelid`, `mobileappversion`, `mobilebuildnumber`, mirrored under `visitor.custom.*`) hold **lowercase** values (`"android"`, `"ios"`). They are current metadata: a web visitor who has ever used the app carries them too (about 4,000 of 459,000 web visitors in one week). To count native-app use, scope by the mobile appIds, not by these fields.
- `visitor.auto.lastoperatingsystem` is title case, reflects the visitor's latest browser OS, and includes mobile web. It does not identify native app use.

**Metadata filters**
- `propertyFilters` and `groupByMetadata` take string, number and boolean comparisons on `current.visitor.*` / `current.account.*` keys. (The old "numeric filters only" limit belonged to a retired tool.)
- `historic.*` keys work only for promoted fields. In this subscription almost no visitor field is promoted, so historic filters fail with "is not currently promoted". Use `current.*` and say that it reflects today's value, or use a segment.
- Check field names and values with `visitorMetadataSchema` / `accountMetadataSchema` before filtering; they list every value for low-cardinality fields.

**Lookups**
- Resolve page, feature and track-event names with `listPagesFeaturesAndEvents` (try `searchType: "substring"` first). It returns page URL rules and feature CSS `elementPathRules`, which is what `quality-pendo-tag-audit` needs. `searchEntities` is deprecated for accounts, pages and features; use it for guides, replays and clips.
- Resolve account names with `listAccounts` `mode: "search"`. Account IDs are short codes, not company names, and fuzzy matches return near-neighbours (searching one code returned two similar codes as well): confirm the right one.

**Listen (feedback and ideas)**
- Every Listen call returns at most 30 items (insights 50) and a `summary` line such as "Showing the most recent 30 of 250 total items". Report that total, not the count you received.
- `getIdeas`: `similaritySearchTerms` does **not** narrow results; it returns the newest ideas on any topic. Use `exactMatchSearchTerms` with short word stems (`"invoic"`, `"approv"`), plus `productAreaIds` or `labels`.
- `getFeedbackInsights` / `getFeedbackItems`: similarity search does rank relevant items first, but the summary total counts everything matching the other filters, not only the relevant items. Read the items before quoting a count.
- Ideas: rank by `voteCount` (demand) and `accountVoteCount` (breadth). `accountVoteCount` can be 0 or far below `voteCount` when votes carry no account ID, which is common on older ideas; say so rather than reading it as one account voting many times.

## Query patterns for common questions

**"How many customers turned on / use feature X?"** Go to Pendo first, not transcripts or other sources. Resolve the ID with `listPagesFeaturesAndEvents`, then `entityUsage` with `groupBy: "account"`, `limit: 1`, and an absolute date range starting no earlier than the feature's launch; read `summary.totalNumAccounts`. Say that this counts customers with usage, a stand-in for customers who turned it on. If the number looks too high or too low, run `quality-pendo-tag-audit` before trusting it.

**Feature or page reach.** `entityUsage` (one entity) for visitors, accounts and events; divide by `appUsage` `summary.totalNumVisitors` for the same app and window to get a reach rate. For a bundle of features as one population, one `aggregateEntityUsage` call with an inline `productArea` list and read its `summary`.

**Ranking pages or features.** `aggregateEntityUsage` with `entityType`, `appId`, `sortBy`. Add `includeUnused: true` to find zero-use entities. Add `compareToDateRange` to rank by change between two periods. The `summary` covers every entity of the type, not just the rows returned.

**Trend.** `entityUsageTimeSeries` (one entity, or every entity of a type when `entityId` is omitted) or `appUsageTimeSeries` (whole app), `period: "weekly"` for anything longer than a month.

**Segment or cohort comparison.** Same call per segment with `segmentPipeline`, or one `appUsage` call with `groupByMetadata`. For board members versus residents, use the saved segments rather than a metadata flag.

**One account (CS prep, escalations).** `listAccounts` search → account ID; `appUsage` with `accountId` and `appIds` for visitors, events and time; `aggregateEntityUsage` with a `buildPendoSegment` account pipeline for its top features; `getFeedbackItems` with `filters.accountIds`; `productEngagementScore` with `accountId` (max 180 days, app-level).

**Native mobile usage.** `appUsageTimeSeries` per mobile appId, or one `appUsage` with both mobile `appIds` and `groupByMetadata: "current.visitor.agent.mobileplatformos"` for a deduplicated platform split.

**Feedback on a topic (context briefs).** `getFeedbackInsights` then `generateFeedbackTopics` with `similaritySearchTerms` and a date range; drill into `getFeedbackItems`. For ideas, `getIdeas` with stems as above, and fetch ideas linked from relevant feedback with `filters.ideaIds`. Each insight, quoted item or idea becomes a cited evidence row.

**Friction.** `sessionReplayList` (max 31 days, 50 replays) with `frustrationTypes` entries such as `{frustrationType: "rageClick", fact: "occurredOn", id: "<pageId>"}`; `sessionReplaySummarize` for a closer look.

**AI agents.** `listAiAgents` for IDs, then `agentAnalyticsKeyMetrics`, `listUseCases`, `listAiAgentIssues`.

## Reading the numbers

- **Bound the window to the thing measured.** For a recent launch, start the window at launch and use weekly measures capped at its age. Monthly or six-month retention for a ten-week-old feature is survivorship, not signal. State the window.
- **Time on site is not engagement by default.** For task-oriented features, more time can mean slower or harder. Pair time with what people did (pages, features, completions) and consider the persona; board members and residents paying a bill have different normal session lengths.
- **No data is not zero use.** The feature may be untagged or mistagged; say which you suspect.

## Output

1. State the date range, the app (by its profile name) and whether anonymous visitors are included.
2. Give rates and comparisons, not only raw counts; compare to the prior period when it helps the decision.
3. Cite the source: "Pendo, {app name} app, 2026-11-22 to 2026-11-28".
4. Flag gaps: untagged features, current-versus-historic metadata, Listen caps.

## When something fails

| Problem | Do |
|---|---|
| Pendo tools missing from the session | Tell the operator to reconnect the Pendo server (`/mcp`). Do not estimate numbers. |
| A call times out | Retry it alone; parallel Pendo calls time out more often. |
| Entity not found | Retry `listPagesFeaturesAndEvents` with `fuzzy` or `semantic`; do not conclude it is absent from a ranking. |
| "not currently promoted" | Switch the `historic.` key to `current.` and note the difference. |
| Wrong or ambiguous app | `listAllApplications`, then confirm with the operator. |
