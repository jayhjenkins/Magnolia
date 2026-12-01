---
name: context-databricks-analytics
description: Query Gong sales calls, Zendesk support tickets, and Azure DevOps work items via Databricks SQL — use when gathering support/sales/engineering data for PM workflows
allowed-tools: mcp__claude_ai_Vantaca_DataBricks__execute_sql_read_only, mcp__claude_ai_Vantaca_DataBricks__poll_sql_result
---

# Databricks Analytics

Read-only SQL against the operator's warehouse for support tickets (Zendesk), sales and CS calls (Gong) and engineering data.

## Connection

- **Tool:** the Databricks `execute_sql_read_only` tool, for every query. Its full name carries a prefix that depends on how the server was connected (today `mcp__claude_ai_Vantaca_DataBricks__execute_sql_read_only`); use whichever Databricks prefix your session has, and update `allowed-tools` above if yours differs. Never use the server's writable `execute_sql` tool from this skill. A long query returns a `statement_id`; poll it with the same server's `poll_sql_result`.
- **Catalog:** `python3 scripts/profile_lib.py --databricks-catalog` (or `profile/integrations.yaml` → `analytics.databricks.catalog`). If `analytics.databricks.provider` is `none` or the value is empty, Databricks is not configured: say so and stop. Never guess a catalog.
- **Schemas:** `analytics.databricks.sources` in the same file maps a source name (`gong`, `zendesk`, ...) to its fully qualified `catalog.schema`. Prefer those values. The SQL below writes `{catalog}.<schema>`; substitute the resolved values.
- **Syntax:** Databricks SQL. Always use three-part names. `DESCRIBE TABLE` or `SHOW TABLES IN` when unsure of a column.

## Schemas (checked 2026-11-30)

### Zendesk (`{catalog}.zendesk`)

| Table | Key columns | Notes |
|---|---|---|
| `ticket` | id, subject, description, status, priority, type, created_at, updated_at, organization_id, requester_id, assignee_id, group_id, custom_product_field, custom_intent, custom_sentiment, custom_confirmed_bug, custom_escalated_client, custom_management_company_id, custom_sme_team, custom_platform, custom_hoai_root_cause | `custom_product_field` is tagged on only part of the real volume; for a product count, classify by support group and subject line instead. `custom_confirmed_bug` is almost never set (17 tickets ever), so do not report it as a bug count. |
| `ticket_comment` | ticket_id, body | Conversation threads |
| `ticket_tag` | ticket_id, tag | |
| `group` | id, name | Support group names |
| `organization` | id, name | Customer mapping |
| `satisfaction_rating` | ticket_id, score, created_at | `score` is a string: `offered` (survey sent, no answer), `good`, `bad` |

`custom_sentiment` values: `sentiment__very_negative`, `sentiment__negative`, `sentiment__neutral`, `sentiment__positive`, `sentiment__very_positive`, plus null and empty.

`{catalog}.zendesk_clean` holds the same core tables (`ticket`, `group`, `organization`, `satisfaction_rating`, ...) from a separate cleaned pipeline; the templates here use `zendesk` and have not been checked against it. The old modeled schema (`zendesk_zendesk`) is retired (`zendesk_zendesk_deprecated_20260427`); do not use it.

### Gong (`{catalog}.gongio`)

| Table | Key columns | Notes |
|---|---|---|
| `call` | id (string), title, started, duration, purpose, brief, direction, call_outcome_category, call_outcome_name, _fivetran_deleted | One row per call |
| `call_key_point` | call_id, text | AI key points |
| `call_participant` | call_id, name fields | Who was on the call |
| `call_tracker` | call_id (bigint), name, phrase, speaker_id, start_time, count, _fivetran_deleted | **One row per mention.** `count` is the tracker's total for the whole call, repeated on every row; never `SUM(count)` |
| `transcript` | call_id, speaker_id, topic, sentence | Full transcript |
| `call_topic`, `call_highlight`, `call_outline`, `scorecard*`, `tracker*`, `users` | | Supporting tables |

`call_tracker.call_id` is a bigint and `call.id` a string: join with `CAST(ct.call_id AS STRING) = c.id`.

### Engineering

`{catalog}.azure_devops` exists but this principal has no `USE SCHEMA` on it (permission denied, 2026-11-30). Jira data is readable in `{catalog}.jira` (`issue`, `issue_field_history`, `sprint`, `status`, ...); the Jira MCP is usually simpler for engineering questions.

## SQL templates

Fill `{days}`, `{customer_name}` and the catalog before running.

**1. Tickets by product field**
```sql
SELECT custom_product_field,
       COUNT(*) AS tickets,
       SUM(CASE WHEN priority IN ('urgent','high') THEN 1 ELSE 0 END) AS high_priority,
       SUM(CASE WHEN custom_escalated_client = true THEN 1 ELSE 0 END) AS escalated
FROM {catalog}.zendesk.ticket
WHERE created_at >= DATE_SUB(CURRENT_DATE(), {days})
  AND custom_product_field IS NOT NULL
GROUP BY custom_product_field
ORDER BY tickets DESC
```

**2. One customer's tickets**
```sql
SELECT t.id, t.subject, t.status, t.priority, t.custom_product_field,
       t.custom_intent, t.custom_sentiment, t.created_at
FROM {catalog}.zendesk.ticket t
JOIN {catalog}.zendesk.organization o ON t.organization_id = o.id
WHERE LOWER(o.name) LIKE LOWER('%{customer_name}%')
  AND t.created_at >= DATE_SUB(CURRENT_DATE(), {days})
ORDER BY t.created_at DESC
LIMIT 50
```

**3. Daily ticket volume**
```sql
SELECT DATE(created_at) AS day, COUNT(*) AS tickets,
       SUM(CASE WHEN custom_sentiment IN ('sentiment__negative','sentiment__very_negative') THEN 1 ELSE 0 END) AS negative
FROM {catalog}.zendesk.ticket
WHERE created_at >= DATE_SUB(CURRENT_DATE(), {days})
GROUP BY DATE(created_at)
ORDER BY day
```

**4. CSAT by month** (CSAT = good / (good + bad); `offered` means no answer)
```sql
SELECT DATE_TRUNC('month', created_at) AS month,
       SUM(CASE WHEN score = 'good' THEN 1 ELSE 0 END) AS good,
       SUM(CASE WHEN score = 'bad'  THEN 1 ELSE 0 END) AS bad,
       ROUND(SUM(CASE WHEN score = 'good' THEN 1 ELSE 0 END)
             / NULLIF(SUM(CASE WHEN score IN ('good','bad') THEN 1 ELSE 0 END), 0), 3) AS csat,
       SUM(CASE WHEN score = 'offered' THEN 1 ELSE 0 END) AS unanswered
FROM {catalog}.zendesk.satisfaction_rating
WHERE created_at >= DATE_SUB(CURRENT_DATE(), 365)
GROUP BY DATE_TRUNC('month', created_at)
ORDER BY month
```

**5. Recent Gong key points**
```sql
SELECT c.id, c.title, c.started, c.brief, c.call_outcome_category, ckp.text AS key_point
FROM {catalog}.gongio.call c
JOIN {catalog}.gongio.call_key_point ckp ON c.id = ckp.call_id
WHERE c.started >= DATE_SUB(CURRENT_DATE(), {days})
  AND c._fivetran_deleted = false
ORDER BY c.started DESC
LIMIT 100
```

**6. Gong tracker mentions** (one row = one mention)
```sql
SELECT ct.name AS tracker, ct.phrase,
       COUNT(*) AS mentions,
       COUNT(DISTINCT ct.call_id) AS calls
FROM {catalog}.gongio.call_tracker ct
JOIN {catalog}.gongio.call c ON CAST(ct.call_id AS STRING) = c.id
WHERE c.started >= DATE_SUB(CURRENT_DATE(), {days})
  AND ct._fivetran_deleted = false
GROUP BY ct.name, ct.phrase
ORDER BY mentions DESC
LIMIT 30
```

**7. Gong calls with a customer**
```sql
SELECT DISTINCT c.id, c.title, c.started, c.brief, c.duration,
       c.call_outcome_category, c.call_outcome_name
FROM {catalog}.gongio.call c
JOIN {catalog}.gongio.call_participant cp ON c.id = cp.call_id
WHERE (LOWER(cp.name) LIKE LOWER('%{customer_name}%') OR LOWER(c.title) LIKE LOWER('%{customer_name}%'))
  AND c.started >= DATE_SUB(CURRENT_DATE(), {days})
  AND c._fivetran_deleted = false
ORDER BY c.started DESC
```
Participant names are people, not companies; matching on the title as well catches calls named after the customer.

**8. Intent and sentiment mix**
```sql
SELECT custom_intent, custom_sentiment, COUNT(*) AS tickets
FROM {catalog}.zendesk.ticket
WHERE created_at >= DATE_SUB(CURRENT_DATE(), {days})
  AND custom_intent IS NOT NULL
GROUP BY custom_intent, custom_sentiment
ORDER BY tickets DESC
LIMIT 30
```

## Output

State the window and the row count ("47 tickets in the last 30 days"), cite the table, give rates rather than bare counts, and say when a field is mostly null.

## Errors

| Problem | Do |
|---|---|
| Databricks tools missing | Tell the operator to reconnect the server (`/mcp`). Do not estimate. |
| `INSUFFICIENT_PERMISSIONS` / `USE SCHEMA` | Name the schema that is blocked and continue without it. |
| `statement_id` with no rows yet | Poll with `poll_sql_result`. |
| Column or table not found | `DESCRIBE TABLE` / `SHOW TABLES IN`; the retired `zendesk_zendesk` schema is a common cause. |
| No rows | Widen the window or check the filter spelling; say the data may not be populated. |
