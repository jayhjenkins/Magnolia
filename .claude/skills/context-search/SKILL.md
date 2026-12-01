---
name: context-search
description: Unified semantic + keyword search across all PM-OS datasets (meetings, research, product artifacts, HTML pages such as roadmaps and pre-reads, tasks). Use when you need to find relevant context across collections without knowing which dataset contains it.
allowed-tools: Bash, Read, mcp__qmd__query, mcp__qmd__get, mcp__qmd__multi_get
---

# Context Search

qmd is the local hybrid search index over the PM-OS datasets. Use the qmd MCP tools (`query`, `get`, `multi_get`); the `qmd` CLI is the fallback (`qmd query "<q>" -c <collection> --json -n 10`, `qmd get <path>`). Collections are registered by `scripts/qmd-setup.sh`; `status` shows doc counts and freshness.

## qmd before grep for transcripts

People describe problems in their own words: they say "it's really slow", not "performance issue"; "my board can't find the vote", not "discoverability". Grep only finds the words you already guessed. For any concept, theme or question over meetings, search qmd first. Use grep/Glob for exact strings (customer names, task IDs, error text), YAML frontmatter fields, and file structure, or when qmd is unavailable.

## Collections

| Collection | Holds | Use for |
|---|---|---|
| `meetings_product` | Product team transcripts by squad (`datasets/meetings/product/<area>/`): standups, planning, roadmap, design reviews | Product decisions, feature requests, pain points, team signals |
| `meetings_customer` | Customer-facing calls: advisory board sessions, customer 1:1s, demos, product reviews with customers, trainings | Voice of customer, demo reactions, customer pain points |
| `meetings_leadership` | Leadership and cross-functional meetings | Strategic direction, priorities, exec decisions |
| `meetings_strategy` | Strategy meetings | Company direction, OKR planning, strategic initiatives |
| `meetings_general` | Catch-ups, onboarding, cross-team syncs | Relationship context, informal signals |
| `meetings_recruiting` | Interviews and hiring discussions | Candidates, hiring |
| `product_artifacts` | Everything under `datasets/product/` (`.md`): PRDs and packages, epics, backlog, roadmaps, strategies, customer briefs, agent output | Existing decisions and specs |
| `html_artifacts` | Plain-text mirror of HTML pages (roadmaps, pre-reads, dashboards) | Cite and open the `.html` path in the hit's `source:` field, not the mirror |
| `research` | `datasets/research/sources/`; frontmatter carries `expiry_date` | External research; check expiry |
| `tasks` | All task queues; frontmatter has status, priority, domain, queue | Work in progress, open decisions |

Meeting hits are `.txt` transcripts: YAML frontmatter (title, date, domain, participants), then `[HH:MM:SS] Speaker: text` lines. There is no summary section; read the relevant span (`get` accepts `file.txt:120:60` for 60 lines from line 120).

## Query types

Pass one or more sub-queries to `query` and always set `intent` (it disambiguates and sharpens snippets).

- **lex** (BM25): you know words that will literally appear: a customer name, feature name, acronym, "ARC", "QCC q2". Fast, exact.
- **vec** (semantic): a concept whose wording in the source you don't know: "frustration with setting up board voting".
- **hyde**: write a sentence or two that looks like the passage you hope to find, in the speaker's voice ("we keep getting calls from homeowners who can't find where to pay"). Best for transcripts and for pulling quotes.
- Combine lex + vec (or + hyde) for most real searches. Scope with `collections` when you know the dataset; use `minScore` (about 0.5) to drop weak hits.

## Beyond local data

qmd covers local files only. For live product usage and Pendo Listen feedback, see the `context-pendo-analytics` skill; for Gong calls, Zendesk tickets and Azure DevOps work items, see `context-databricks-analytics`.
