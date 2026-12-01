---
name: workflow-cs-prep
description: Use when preparing customer success materials (QBR briefs) - synthesizes customer-specific meeting history, extracts signals, quotes, and pain points for strategic discussions
---

# CS Prep

## Purpose

Compile customer context for QBR or strategic CS meetings:
- Customer-specific meeting history
- Signal synthesis (asks, problems, wins)
- Key quotes and testimonials
- Pain points and friction areas
- Feature request timeline

## When to Use

Activate when:
- User invokes `/project:cs-prep`
- Preparing for QBR
- Customer check-in planning

## Workflow

### 1. Determine Customer and Time Window

**Inputs:**
- `customer`: Customer name (required)
- `days`: Lookback window (default: 90 for QBRs)

### 2. Synthesize Customer Meetings

**Invoke:** `meeting-synthesis` skill

**Inputs:**
- include_customers: {specified customer only}
- Time window: {days}
- No thresholds (include all signals for this customer)

**Outputs:**
- All signals from this customer
- Chronological meeting list
- Verbatim quotes

### 2b. MCP Data Enrichment (Optional)

After synthesizing customer meetings, optionally enrich with live external data for a comprehensive QBR brief. Skip if MCP tools are unavailable.

#### Pendo Account Usage

Pull product usage data for the specific customer account:

Resolve `subId` with `python3 scripts/profile_lib.py --pendo-subid` and app IDs from the profile `app_ids` map. See `context-pendo-analytics` for this subscription's quirks.

1. **Account identification**: Pendo `listAccounts` with `mode: "search"`, `search: "{customer_name}"`. Account IDs are short codes and the search returns near-neighbours, so confirm the match (with the operator if more than one is plausible).

2. **Account metadata**: Pendo `listAccounts` again with the same search and `select` set to the fields you need (ARR, tier and so on; get exact names from `accountMetadataSchema`).

3. **Account activity**: Pendo `appUsage` with `accountId: "{account_id}"`, `appIds` (the apps the customer uses), `dateRange: {type: "relative", lastNDays: {days}}`, `limit: 1`. Read `summary.totalNumVisitors`, `totalNumEvents` and `avgDailyTime`. Run it again for the prior period to get the trend. Treat time as context, not as a health signal on its own.

4. **Feature adoption**: Pendo `buildPendoSegment` with `[[{"entityType": "account", "entityId": "{account_id}"}]]`, then `aggregateEntityUsage` with `entityType: "feature"`, the app's `appId`, that pipeline as `segmentPipeline`, `sortBy: "totalEvents"` (and `sortOrder: "asc"` with `includeUnused: true` for features they do not use).

5. **Engagement score (optional)**: Pendo `productEngagementScore` with `appId`, `accountId` and a date range of at most 180 days.

#### Pendo Account Feedback

Use Pendo `getFeedbackItems` (subId from the profile, `filters: {accountIds: ["{account_id}"]}`) to surface feedback the customer has submitted through Pendo Listen. Also check Pendo `getFeedbackInsights` with the same filter for AI-extracted insights.

#### Zendesk Ticket History (via Databricks)

Run with the Databricks `execute_sql_read_only` tool; resolve `{catalog}` with `python3 scripts/profile_lib.py --databricks-catalog` (see `context-databricks-analytics`).

```sql
SELECT t.id, t.subject, t.status, t.priority, t.custom_product_field,
       t.custom_intent, t.custom_sentiment, t.created_at, t.updated_at
FROM {catalog}.zendesk.ticket t
JOIN {catalog}.zendesk.organization o ON t.organization_id = o.id
WHERE LOWER(o.name) LIKE LOWER('%{customer_name}%')
  AND t.created_at >= DATE_SUB(CURRENT_DATE(), {days})
ORDER BY t.created_at DESC
LIMIT 50
```

Also pull CSAT for the customer:
```sql
SELECT sr.score, sr.created_at, t.subject   -- score is 'good', 'bad' or 'offered' (no answer)
FROM {catalog}.zendesk.satisfaction_rating sr
JOIN {catalog}.zendesk.ticket t ON sr.ticket_id = t.id
JOIN {catalog}.zendesk.organization o ON t.organization_id = o.id
WHERE LOWER(o.name) LIKE LOWER('%{customer_name}%')
  AND sr.created_at >= DATE_SUB(CURRENT_DATE(), {days})
  AND sr.score IN ('good','bad')
ORDER BY sr.created_at DESC
```

#### Gong Call Summaries (via Databricks)

```sql
SELECT c.id, c.title, c.started, c.brief, c.duration,
       c.call_outcome_category, c.call_outcome_name
FROM {catalog}.gongio.call c
WHERE LOWER(c.title) LIKE LOWER('%{customer_name}%')
  AND c.started >= DATE_SUB(CURRENT_DATE(), {days})
  AND c._fivetran_deleted = false
ORDER BY c.started DESC
```

For key points from those calls:
```sql
SELECT c.title, c.started, ckp.text as key_point
FROM {catalog}.gongio.call c
JOIN {catalog}.gongio.call_key_point ckp ON c.id = ckp.call_id
WHERE LOWER(c.title) LIKE LOWER('%{customer_name}%')
  AND c.started >= DATE_SUB(CURRENT_DATE(), {days})
  AND c._fivetran_deleted = false
ORDER BY c.started DESC
```

#### QBR Brief Template Additions

When MCP data is available, add these sections to the QBR brief output:

```markdown
## Product Usage (Pendo)
- **Active users ({days}d)**: {unique_visitors} across {apps_used} apps
- **Top features**: {top_3_features_by_usage}
- **Engagement trend**: {increasing/decreasing/stable} vs prior period
- **PES score** (if pulled): {score} (Adoption: {a}, Stickiness: {s}, Growth: {g})

## Customer Feedback (Pendo Listen)
- **Feedback submitted**: {count} items in the last {days} days
- **Key themes**: {top_feedback_topics}
- **Alerts**: {churn_risk/high_frustration flags if any}

## Support History (Zendesk)
- **Tickets (90d)**: {total_count} ({open_count} open, {high_priority_count} high/urgent)
- **Top issues**: {top_3_product_fields_by_volume}
- **CSAT**: {good / (good + bad)} ({trend} vs prior period)
- **Escalations**: {escalated_count}

## Sales Call Insights (Gong)
- **Recent calls**: {call_count} in the last {days} days
- **Key themes**: {top_key_points_summarized}
- **Outcome trends**: {outcome_categories}
```

### 3. Organize by Category

**Group signals:**
- **Wins**: Positive feedback, success stories
- **Pain Points**: Friction, challenges, blockers
- **Feature Requests**: Asks for new capabilities
- **Onboarding/Setup**: Implementation challenges
- **Performance/Scale**: Technical concerns

### 4. Extract Key Quotes

**For each category:**
- Select 2-3 most impactful quotes
- Include speaker, date, context

### 5. Build Timeline

**Feature request timeline:**
```
2025-08-15: Requested Google Sheets export
2025-09-02: Asked about real-time sync
2025-10-10: Followed up on export feature
```

### 6. Generate CS Brief

**Output:** `datasets/product/customer-briefs/{Customer}_{YYYYMMDD}_qbr.md`

**Format:**
```markdown
# QBR Brief: {Customer}

**Date**: {YYYY-MM-DD}
**Time Window**: Last {N} days
**Meetings Reviewed**: {N}

## Wins
- {Quote/signal 1}
- {Quote/signal 2}

## Pain Points
- {Quote/signal 1}
- {Quote/signal 2}

## Feature Requests
- {Request 1} (mentioned {N} times)
- {Request 2} (mentioned {N} times)

## Timeline of Key Events
- {Date}: {Event}
- {Date}: {Event}

## Recommended Discussion Topics
1. {Topic 1}
2. {Topic 2}
```

## Success Criteria

- Customer-specific signals synthesized
- Quotes extracted and categorized
- Timeline of requests built
- CS brief written to customer-briefs/

## Related Skills

- `meeting-synthesis`: Extracts customer signals
