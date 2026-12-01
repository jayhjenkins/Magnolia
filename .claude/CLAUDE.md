# .claude/ Configuration Reference

Tooling reference for the `.claude/` directory — SKILL.md format, packs, slash commands, settings. For the system as a whole start at the repo-root [`CLAUDE.md`](../CLAUDE.md) router; architecture lives in [`docs/reference/architecture.md`](../docs/reference/architecture.md), the laws in [`docs/reference/invariants.md`](../docs/reference/invariants.md).

## Skills (`.claude/skills/`)

Skills auto-discover from `.claude/skills/<name>/SKILL.md` (flat — one level deep). They appear in the available-skills system reminder at session start with their `description` as the trigger. Drop a new SKILL.md into a new directory and it just works — no manifest, no registration step.

### Naming convention

Category prefix, then skill name:

| Prefix | Category |
|---|---|
| `meta-` | System / skill management |
| `quality-` | Validation gates |
| `context-` | Reusable context assembly |
| `workflow-` | End-to-end workflows |
| `metric-` | Metrics analysis |
| `task-` | Task management |

### SKILL.md format

```yaml
---
name: workflow-cs-prep
description: Use when [trigger condition] — [what the skill does]
allowed-tools: Read, Grep, Glob, Bash
---

# Skill body
```

Keep `description` action-oriented and trigger-led ("Use when…") so the skill matches against user intent.

### Skill packs

`.claude/packs.yaml` defines the packs (`core`/`pm`/`exec`/`eng`/`recruiting`/`ops`) as named sets of skill folders. To add a skill to a pack: drop the folder in `.claude/skills/` (auto-discovered), then add its folder name to a pack's `skills:` in `packs.yaml`. A skill in no pack stays always-available.

A background worker sees exactly the skills in its own `skills:` list (`scripts/workers/*.md`); packs group skills for the Profile and Workers screens. The active-list mechanism (`profile/config.yaml` `active_skill_packs`, with `core` always active) is in [`docs/reference/architecture.md`](../docs/reference/architecture.md) §2.

## Slash Commands (`.claude/commands/`)

Command files (`.claude/commands/<name>.md`) are thin wrappers that point at a skill. Auto-registered by Claude Code; appear as `/<namespace>:<name>` in the available-skills list. Adding a new command means dropping a new file — no registration.

Most commands say "MANDATORY: use the X skill" and reference the path. Auto-discovery means Claude can also invoke the underlying skill directly via the `Skill` tool when description matches.

## Settings

- `settings.local.json` — project-scoped settings. Today it only enables the `qmd` server from `.mcp.json` (`enabledMcpjsonServers`); it is also where permissions, env vars or hooks would go.
- `~/.claude/settings.json` — the user's global settings (enabled plugins, e.g. `superpowers@superpowers-marketplace`)
