# CLAUDE.md — repo router

This is the team-portable **PM-OS engine**: a calm chief-of-staff system built from markdown + git + simple Python + a headless-Claude harness. Workflows are decomposed into auto-discovered skills under `.claude/skills/`. This file is a router — it leads with the invariants and points you at the canonical reference docs. Read the relevant doc before acting.

## ⚠️ Invariants (read first)

1. The engine never hardcodes person/team identity — it reads from `profile/` via `scripts/profile_lib.py`.
2. Gates stay green before any commit (`pytest`, `card_schema.py`, `test_engine_no_jay.py`).
3. Card definitions reference theme tokens ONLY — never a hardcoded color, radius, or transition.
4. Capture team/person nuance to the PROFILE, never into a generated artifact.
5. Anything that writes to the outside world is Tier-2: exactly one plain-language confirm before its first external action.
6. Iterating on an artifact edits it in place — revise the file the card points at; make a new copy only when the operator asks. Never delete a generated artifact unless asked.
7. `~/pm-os` (port `8742`) is retired and no longer in use — this repo, on `localhost:8744`, is the only install.

Full laws + enforcing commands: [`docs/reference/invariants.md`](docs/reference/invariants.md) — read before acting on the engine.

## Where to look (question → source)

| If you need to… | Read |
|---|---|
| Build a new feature or epic | run **`/magnolia-build`** — loads the operating context and runs the brainstorm→plan→build→ship loop |
| Know the rules that must never break | [`docs/reference/invariants.md`](docs/reference/invariants.md) |
| Understand how the system fits together | [`docs/reference/architecture.md`](docs/reference/architecture.md) |
| Understand or extend **Cadence** (the standing-loop "second organ": programs, sentinels, the reconciler, lifecycle, the tab) | [`docs/reference/cadence.md`](docs/reference/cadence.md) |
| Work the right way (the loop, git mechanics, timing) | [`docs/reference/conventions.md`](docs/reference/conventions.md) |
| Add or change a card type / theme (the rules) | [`docs/reference/design-system.md`](docs/reference/design-system.md) |
| `.claude/` config (skills, packs, commands) | [`.claude/CLAUDE.md`](.claude/CLAUDE.md) |
| Board UI internals (server, routes, JS, Moods) | [`ui/task-board/CLAUDE.md`](ui/task-board/CLAUDE.md) |
| Profile schema & API | [`profile/README.md`](profile/README.md) |
| Project history / past design decisions | `docs/plans/` — the maintainer's local design archive; gitignored, not in a fresh clone |
| Start a product package (Phase 1 discovery → `context-brief.md`) | the **`workflow-context-brief`** skill (`/context-brief`; Phase 1 of `/ship-it` and `/prep`) |

Skill and command instructions invoke Python as `python3` (on Windows the installer provides a `python3` shim).

## Workspace Layout

- `datasets/product/` — Roadmaps, backlog, PRDs, epics, customer briefs, agent-output
- `datasets/research/` — External sources organized by strategic topic
- `datasets/strategy/` — Strategy sessions and formal memos
- `datasets/meetings/` — Synced meeting transcripts (`.txt`, `{domain}/YYYY-MM/`) with YAML frontmatter
- `datasets/tasks/` — Unified task queues (human, agent, collab, waiting)
- `datasets/programs/` — Cadence program instances (`PROG-NNNN.md`); `archive/` holds retired programs (version-suffixed)
- `datasets/cron/` — Recurring job definitions
- `cadence/programtypes/registry.json` — Cadence program-type registry (gated by `program_schema.py`); `cadence/starter-sets.yaml` — onboarding bundles
- `scripts/workers/` — Worker definitions for agent task dispatch
- `scripts/sentinels/` — Cadence sentinel definitions (read-only observers)
- `logs/` — Automation execution logs

## Search Tool Selection

| Need | Tool | Why |
|---|---|---|
| Conceptual/topic search | `context-search` skill (qmd) | Semantic search; transcripts use conversational language that doesn't match grep |
| Exact string lookup | Grep | Customer names, task IDs, error messages |
| File structure | Glob | Find files by path pattern |
| YAML frontmatter | Grep | Structured field matching |

**Default for transcript research: qmd first.** People say "it's really slow" not "performance issue."

## MCP Data Sources

Two MCP servers supplement local datasets; steps that use them are optional and degrade gracefully when unavailable. Tool prefixes depend on how each person connected the server (currently `mcp__pendo__*` and `mcp__claude_ai_Vantaca_DataBricks__*`); use whichever is present.

- **Pendo** — product analytics, feature usage, segments, Listen feedback, session replays. IDs come from the profile; query patterns live in the `context-pendo-analytics` skill.
- **Vantaca DataBricks** — Gong sales calls, Zendesk tickets, Azure DevOps work items, read with `execute_sql_read_only`. Schema and SQL templates live in the `context-databricks-analytics` skill.

## Meeting files

Synced transcripts are `.txt` files at `datasets/meetings/{domain}/YYYY-MM/YYYY-MM-DD_HH-MM_{title}.txt`, with YAML frontmatter: `title`, `date`, `duration_minutes`, `domain` (e.g. `customer`, `strategy`, `product/<area>`, `general`), `participants`, `participant_emails`, `otter_id`. The sync and classify pipeline is `scripts/transcript_sync.py` → `transcript_post.py`.

## Task system, cron, observability

- **Tasks, queues and agent dispatch:** [`docs/reference/architecture.md`](docs/reference/architecture.md) §9 + §3. Output standards for dispatched workers: `scripts/prompts/house-style.md`.
- **Cron (recurring agent tasks):** architecture §8.
- **Judge, trust ladder, LangFuse (opt-in):** architecture §7.

In an interactive session, don't pick up queued tasks on your own; the operator is here for something specific. Reference and update tasks when the work touches them.

## Working rules

- Edit artifacts in place; make a copy or delete one only when asked (invariant #6). Default to markdown.
- Ask before deleting files, overwriting large files you didn't produce, running batch operations, or anything that writes to the outside world (Tier-2, invariant #5).
- Stay inside this repo unless told otherwise.
- Magnolia runs natively on macOS and Windows. A script that fails on Windows is a portability bug to fix through `scripts/platform_lib.py`, never a reason to recommend WSL or a Linux VM.
