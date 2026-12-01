---
name: meta-create-worker
description: Use when the operator asks to build, add, or scaffold a new background worker / agent for a kind of task - generates a profile-driven scripts/workers/<name>.md, validates it, and emits a Keep/Undo receipt card
---

# Create Worker

Scaffold a new background worker (`scripts/workers/<name>.md`) that the dispatcher
matches and runs. **Read `meta-factory-core` first** — this skill is its worker
specialization. Reuses `meta-create-skill`'s RED-GREEN-REFACTOR spine.

## When to Use

- The operator wants a new kind of task handled autonomously ("build me a worker that
  files bugs", "add an agent that drafts release notes").
- **Not** for a new card type (use `meta-create-card-type`) or a new external
  integration (use `meta-create-adapter`).

## What dispatch supplies (don't write it into the worker)

A worker body is a short template. `scripts/task_dispatch.py` fills these placeholders
at run time, so the body only says what is specific to this worker:

| Placeholder | Filled with |
|---|---|
| `{skills_catalog}` | One line per skill in the worker's `skills:` list. An empty list means no catalog, and dispatch also drops the one-line lead-in above the placeholder. |
| `{house_style}` | `scripts/prompts/house-style.md`, the shared output standard (length, leading with the answer, sources, tone). |
| `{assignment}` | `build_assignment()`: the full task (frontmatter, description, activity log), the resolved source meeting, rerun feedback and prior output, where the output file goes, how to finish (`agent:complete` / `agent:ask` / `agent:fail`, plus card comments), and conditional notes. |

So the worker never tells the model to read CLAUDE.md (the session loads it), run
`task.sh show` (the task is already in the prompt), or run `agent:start` (dispatch marks
the task running). It doesn't restate the house style or the finish commands either.

Set `deliverable: card` in the frontmatter when the result lives on the card itself (a
drafted message, slot options, a ticket draft) rather than in a file. The assignment
then omits the output path and tells the worker to complete without `--output`.
Leave it out for a file deliverable (the default).

## The Gate (must be green before commit)

1. `python3 scripts/factory_lib.py validate-worker scripts/workers/<name>.md` → `ok`
   (frontmatter parses, required fields present, body non-empty and receives the task).
2. `python3 -m pytest tests/test_engine_no_jay.py tests/test_worker_skills_resolve.py -q`
   → passes (denylist-clean, and every name in `skills:` is a skill folder on disk).
3. The dispatcher loads it: `python3 -c "import sys; sys.path.insert(0,'scripts'); import task_dispatch; print(any(w['name']=='<name>' for w in task_dispatch.load_workers()))"` → `True`.

## Workflow

1. **Capture the spec.** Ask what tasks it handles, the title/description keywords
   that should route to it, which tier (`light`/`standard`/`deep`), tools, whether the
   deliverable is a file or the card, and which skills it needs. List only skills the
   work actually uses; `skills: []` is a fine answer.
   For team-specific nuance with no profile field (required fields, title format,
   labels), write it to the profile — do **not** put it in the worker:
   `python3 -c "import sys; sys.path.insert(0,'scripts'); import profile_lib; profile_lib.set_integration_conventions('project_management', '<nuance>', provider='jira')"`
   (use the relevant category/provider). Structured targets (board/project/assignee)
   are already in `profile/integrations.yaml` — the worker reads them at runtime.
2. **Scaffold** `scripts/workers/<name>.md` from the skeleton below. Write the body as
   a few plain paragraphs: who the worker is and who reads its output, then what this
   deliverable needs on top of the house style. Keep the three placeholders at the end.
3. **Gate** — run all three gate checks above. Fix until green.
4. **Commit + receipt** — `python3 scripts/factory_lib.py commit-and-receipt --summary "a <name> worker" --kind worker scripts/workers/<name>.md`
   (add any profile file you changed to the same command's file list).
5. **Hand back** — tell the operator: *"Built you a `<name>` worker → it's on the
   Workers tab and there's a receipt card. Keep / Undo."* Never mention git.

## Worker Skeleton (profile-driven, denylist-clean)

```yaml
---
name: <worker-name>
description: <one-line trigger — what tasks this worker handles>
priority: 10
tier: standard          # light | standard | deep — cheapest model that does the job well
match:
  task_type: []
  domains: []
  title_patterns:
    - "(?i)<keyword>"
  description_patterns: []
allowed_tools:
  - "Bash(*)"
  - "Read(*)"
  - "Write(*)"
skills: []              # skill folder names; [] shows the worker no catalog
# deliverable: card     # uncomment when the result lives on the card, not in a file
langfuse_prompt: "worker-<worker-name>"
timeout: 300
max_turns: 15
---

You are Magnolia's <role> worker. You <what it produces> for the operator, who will <what they do with it>. Nobody is watching while you work, so either finish the job or stop with one clear question.

<Where the evidence or inputs are, and which skill to read for the procedure, if any.>

Read team and identity specifics from `profile/` at runtime, never from this file: the target system from `profile/integrations.yaml`, free-form team conventions from the relevant `conventions` field, and the operator's voice from `profile/voice/*` when drafting. If a field is unset, proceed without it and say so in a card comment.

What this deliverable needs on top of the house style:
- <the one or two things specific to this kind of output>
- <when to ask instead of guessing>

These skills are available; use one when the task calls for that workflow:

{skills_catalog}

{house_style}

{assignment}
```

## Iron Laws

1. **The worker reads team/identity specifics from `profile/`** — never hardcoded.
2. **Dispatch supplies the task, the output path and the finish commands** — the worker
   body says only what is specific to its deliverable.
3. **Gate green before commit** (validate-worker + test_engine_no_jay + dispatcher loads it).
4. **Stage only the worker file (+ any profile change)** via `factory_lib`.

## Common Mistakes

| Mistake | Fix |
|---|---|
| Numbered steps: read CLAUDE.md, `task.sh show`, `agent:start`, … | Delete them; `{assignment}` covers the task and the lifecycle |
| Restating length, tone or sourcing rules | Already in `{house_style}`; add only what differs for this deliverable |
| Listing every skill "just in case" | List the few it uses; `skills: []` gets no catalog |
| Hardcoding the board/project/assignee in the worker | Read from `profile/integrations.yaml` at runtime |
| Hardcoding "always set Sprint" in the prompt | Capture it to `conventions` in profile |
| Committing before `test_engine_no_jay` passes | Run the gate first |
| Telling the operator about the commit | Speak in Keep / Undo |

## Related Skills

- **meta-factory-core**: the shared lifecycle + capture-to-profile rule (read first).
- **meta-create-skill**: the TDD spine.
- Current examples: `scripts/workers/_default.md`, `researcher.md` (file deliverable),
  `message-writer.md` (card deliverable).
