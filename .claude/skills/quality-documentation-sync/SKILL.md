---
name: quality-documentation-sync
description: Use when creating, renaming, retiring or changing the interface of a skill, command or worker - checks the few places that actually reference skills so nothing points at a name that no longer exists
---

# Documentation Sync

Skills auto-discover from `.claude/skills/<name>/SKILL.md` and commands from `.claude/commands/<name>.md`. No file keeps a per-skill registry, so adding a skill needs no doc edits. What can go stale is anything that names a skill. After a create, rename, retirement or interface change, check:

1. **Packs**: `.claude/packs.yaml`. Add a new skill to the pack it belongs in (a skill in no pack stays always-available); remove a deleted or renamed folder.
2. **Workers**: the `skills:` list in `scripts/workers/*.md`. Every entry must be an existing flat folder (`tests/test_worker_skills_resolve.py`).
3. **Commands**: `.claude/commands/*.md` that point at the skill. A command is a short pointer; the skill holds the procedure.
4. **Cross-references**: other skills, workers and `docs/reference/*.md` that mention the old name (`grep -rn "<name>" .claude scripts/workers docs/reference`).
5. **Router docs**: root `CLAUDE.md`, `.claude/CLAUDE.md` and `docs/reference/architecture.md` only when the change alters a convention, routing entry or subsystem they describe. They do not list skills individually. `README.md` and `AGENTS.md` do not enumerate skills either.

Then run the gates: `python3 -m pytest tests -q` and `python3 -m pytest tests/test_engine_no_jay.py -q` (no person or team names in skills, commands or workers).
