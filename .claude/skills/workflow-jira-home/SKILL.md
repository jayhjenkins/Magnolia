---
name: workflow-jira-home
description: Create Jira issues (Features, Units, Bugs, Regression Defects, etc.) on the team's Jira board (site, project, component, lane label and custom fields from profile) via the Jira MCP. Use when the user wants to log a bug, file a feature request, draft a unit, or create a PRD-linked Feature.
triggers:
  - jira
  - create ticket
  - log bug
  - file bug
  - create feature
  - create unit
  - feature request
---

# Jira Issue Creation

The complete reference for the team's Jira issues: board target, issue types, fields, lane labels, and the draft and update blocks that `scripts/jira_publish.py` parses. Site, project, component, board, lane label and custom-field ids are per-team values in the profile, never in this skill.

## 1. Read the board target first

```bash
python3 scripts/profile_lib.py --jira-config
```

Prints `profile/integrations.yaml` → `project_management.jira` as JSON (secrets removed). Placeholders in `{braces}` below refer to these keys.

| Key | Meaning |
|---|---|
| `cloud_id` | Jira site. Pass as `cloudId`; browse links are `https://{cloud_id}/browse/<KEY>`. |
| `project_key` | Project issues are created in. |
| `component_id` | Default component; makes the issue eligible for the team's boards. Empty → omit `components`. |
| `board_id` | The team's board, wherever a board id is needed. |
| `auto_label` | Lane label (see Lane rule). Empty → no default label at all. |
| `product_area` | Display name of the lane `auto_label` routes to. |
| `unlabeled_lane` | Display name of the lane unlabeled issues land in (may be empty). |
| `default_assignee` | Jira accountId Features default to. Empty → leave assignee blank. |
| `conventions` | Free-form team nuance: client-commitment values, fields required before leaving the first status, process notes. Honor it. |
| `fields.<name>` | This site's custom-field id per semantic field. Empty → the field does not exist on this site: omit it, never guess an id. |

No `project_key`/`cloud_id` means Jira is not configured: say so and point at the `workflow-doctor` skill. Never guess a site or project.

## 2. Draft mode vs direct mode

- **Draft mode** (the ticket-creator worker, or any headless task): do not create, edit, comment on or transition issues. Reading Jira to find a parent or check an issue is fine. Write a `JIRA_DRAFT` (new issue) or `JIRA_UPDATE` (existing issue) block into the task file; the operator reviews it on the card and publishes with the Publish button, which runs `jira_publish.py`. Publishing is the reviewed step.
- **Direct mode** (interactive `/jira-create`, operator present): call the Jira MCP `createJiraIssue` yourself. The operator's request is the confirm.

## 3. Issue types

Pass type names as `issueTypeName`; type ids differ per site, never hardcode them.

| Type | Level | When it applies | Where it appears |
|---|---|---|---|
| Unit | 0 | Small enhancement, improvement or single engineering change; independently buildable and deployable. **The default.** Replaces Story. | Team board backlog + kanban |
| Bug | 0 | Problem reported by a client (Zendesk, a customer). | Team board |
| Regression Defect | 0 | Regression found internally (QA, internal testing). | Team board |
| Feature | 1 | Larger net-new, PRD-scale capability; product-owned; contains Units. Replaces Epic. | Roadmap boards, usually not the team kanban |
| Spike | 0 | Time-boxed investigation before scoping. | Team board |
| Hotfix | 0 | Emergency fix. | Team board |
| Work Item / Performance / Security Defect | 0 | Defect blocking a work item / performance-class / security-class. Direct mode only (the draft parser does not list them). | Team board |
| Epic | 1 | Legacy; only when explicitly asked. Mirrors Feature, plus Epic Name. | Roadmap boards |
| Story | 0 | Legacy; only when explicitly asked. Mirrors Unit. | Team board |

A Unit is parented to a Feature (preferred) or Epic; Jira rejects other parent types. If the site rejects a type name, list the project's types (`getJiraProjectIssueTypesMetadata`). Normalize variants (`unit` → `Unit`, `regression defect` → `Regression Defect`) before failing.

**Finding the parent** (Units almost always have one), in order: an issue key named in the task or source meeting; a Cadence program for the same area (`datasets/programs/*.md` outside `archive/`, a `bindings:` entry with `role: truth`, `kind: project_management`, whose `anchor` is the key, once you've confirmed the program covers this area); a Jira or qmd search for the Feature by name; `default_parent` in the profile. Nothing fits → leave the parent empty and say so.

**PRD before ticket.** New or changed requirements for a feature that already has a PRD (`datasets/product/packages/*/*/PRD_*.md`, or qmd `product_artifacts`) belong in that PRD, not a ticket, unless it is a bug in shipped code or an explicit ask to file against a named issue.

## 4. Custom-field reference

Resolve each id from `fields.<name>`; if empty, leave the field out.

| Semantic field | Profile key | Type | Applies to / notes |
|---|---|---|---|
| Epic Name | `fields.epic_name` | string | **Epic only**; the Feature create screen rejects it. From `JIRA_FEATURE_NAME` (legacy `JIRA_EPIC_NAME`). A Feature's title is its summary. |
| GTM / GA Date | `fields.ga_date` | date `YYYY-MM-DD` | Feature / Epic |
| EA Date | `fields.ea_date` | date `YYYY-MM-DD` | Feature / Epic; early access, usually before GTM |
| Spec Reference | `fields.spec_reference` | URL | Feature / Epic. Optional: set it only when the operator gives a URL. The description carries the summary of the work, so nothing depends on this link. |
| Client Commitment | `fields.client_commitment` | labels array | Feature / Epic; values from profile `conventions` |
| Release Notes | `fields.release_notes` | select | `None` / `Internal Only` / `External` |
| Regression Area | — | multiselect | Not set from PM-OS; set in the Jira UI |
| Priority | `priority` | `{"name": ...}` | `Highest` / `High` / `Medium` / `Low` / `Lowest` |
| Labels | `labels` | string array | Lane routing; see Lane rule |
| Parent | `parent` | `{"key": "PROJ-123"}` | Unit / Story / Sub-task |
| Assignee | `assignee` | `{"accountId": ...}` | Features: profile `default_assignee` unless the request names someone. Others: unset unless named. Draft mode: leave blank; `jira_publish.py` applies the default at publish. Never invent one. |
| Components | `components` | `[{"id": "{component_id}"}]` | All types, when `component_id` is set |

Dates accept empty or `TBD` to leave the Jira field blank. New issues take the project's initial status; some workflows require Release Notes, Regression Area and Components before leaving it (check `conventions` and mention it in the result).

## 5. Lane rule (labels)

Labels are routing metadata owned by engineering, not a tagging surface.

| Type | Default labels |
|---|---|
| Feature, Epic | `["{auto_label}"]` (initiative tag), or `[]` if `auto_label` is empty |
| Unit, Story | `[]`; mirror the parent's `{auto_label}` when parented to a Feature/Epic carrying it |
| Bug, Regression Defect, Spike, Hotfix, other defects | `[]` |

`{auto_label}` places backlog-tier work in the `{product_area}` lane; no labels places it in the `{unlabeled_lane}` lane.

**No-invent rule:** never derive labels from the topic, product area, customer or bug class. Add a non-default label only when the operator's request names it as a label. `jira_publish.py` sends labels exactly as written; there is no auto-prepend.

## 6. Writing for Jira

The description and comments are read by engineers, QA and stakeholders who can't see this workspace:

- No task IDs (`TASK-NNNN`), "sibling task" phrasing, local paths (`datasets/`, `scripts/`, `.claude/`), transcript file names, or engine vocabulary (cadence, program, sentinel, judge). Refer to a meeting by date, customer and attendees. Cross-link with Jira keys, Confluence URLs, customer names, dates and verbatim quotes. Task cross-links go in the task body above the draft.
- State what's needed; don't narrate how the decision was reached.
- Carry acceptance criteria, definition-of-done items and enumerated requirements over word for word.
- Bugs: context, steps to reproduce, expected vs actual. Units: what changes plus acceptance criteria. Features: a self-contained summary for executives, customer teams and engineering, following `datasets/product/templates/jira-feature-card.md` (use `####` headings inside a draft's description; `###` ends the block).

## 7. The JIRA_DRAFT block (new issue)

Insert under a `## Jira Draft` heading in the task file, after the description and before `## Activity Log`.

```markdown
<!-- JIRA_DRAFT -->
<!-- JIRA_TYPE:Unit -->
<!-- JIRA_SUMMARY:Short imperative summary -->
<!-- JIRA_PRIORITY:Medium -->
<!-- JIRA_LABELS: -->
<!-- JIRA_RELEASE_NOTES:Internal Only -->
<!-- JIRA_PARENT:PROJ-12345 -->
<!-- JIRA_FEATURE_NAME: -->
<!-- JIRA_GTM_DATE: -->
<!-- JIRA_EA_DATE: -->
<!-- JIRA_SPEC_REFERENCE: -->
<!-- JIRA_CLIENT_COMMITMENT: -->
<!-- JIRA_ASSIGNEE: -->

### Summary
Short imperative summary

### Description
Context, then steps to reproduce / acceptance criteria / outcome.

### Fields
- **Type:** Unit
- **Priority:** Medium
- **Labels:** (none)
- **Release Notes:** Internal Only
- **Parent:** PROJ-12345
<!-- /JIRA_DRAFT -->
```

Parser contract (`jira_publish.py`):
- Each `<!-- JIRA_X:value -->` must sit on its own line. `JIRA_SUMMARY` is required (no summary → no draft). Missing `JIRA_TYPE` defaults to Bug, so always set it.
- The issue body is `### Description` up to the next `### ` heading or the end of the block; anything under another `###` heading is dropped. An empty description is refused at publish. Use bold lines (e.g. **Acceptance Criteria**) for structure inside it.
- `JIRA_TYPE`: Bug, Regression Defect, Story, Unit, Epic, Feature, Spike, Hotfix. `JIRA_LABELS` is comma-separated.
- `JIRA_FEATURE_NAME`, `JIRA_GTM_DATE`, `JIRA_EA_DATE`, `JIRA_SPEC_REFERENCE`, `JIRA_CLIENT_COMMITMENT`: Feature/Epic only; leave empty for other types. `JIRA_ASSIGNEE` stays empty unless the task names someone.
- The draft carries semantic values; the publisher maps them onto `fields.<name>` ids and drops any the profile leaves unmapped.

## 8. The JIRA_UPDATE block (existing issue)

When the task names an existing issue and wants it updated or commented on (not a new related issue), draft this under `## Jira Update` instead:

```markdown
<!-- JIRA_UPDATE -->
<!-- JIRA_ISSUE_KEY:PROJ-45655 -->
<!-- JIRA_ACTION:comment -->
<!-- JIRA_PRIORITY: -->
<!-- JIRA_SUMMARY: -->
<!-- JIRA_LABELS: -->
<!-- JIRA_TARGET_STATUS: -->

### Comment
The comment, in markdown.

### Fields
- **Issue:** PROJ-45655
- **Action:** Comment
<!-- /JIRA_UPDATE -->
```

`JIRA_ACTION`: `comment` (default), `edit` (summary, priority, labels, description, and `JIRA_EA_DATE` / `JIRA_GA_DATE`), `comment_and_edit`, `transition` (with `JIRA_TARGET_STATUS`), `transition_and_comment`. Fill a field only if it changes. Add `### Description` only to replace the whole description. The writing rules apply to comments.

## 9. Direct mode (interactive)

1. Pick the type from the table (flags: `--feature`, `--unit`, `--bug`, `--regression`, `--spike`, `--hotfix`, `--epic`, `--story`). With no flag and no clear type, ask once which type fits.
2. Collect what the type needs, skipping anything already given: summary and description always; source (client vs internal) only if Bug vs Regression Defect is unclear; parent for Units; for Features the GTM/EA dates and client commitment (a Spec Reference URL only if offered). Priority and release notes are optional. Don't ask about Regression Area or volunteer labels.
3. Call the Jira MCP:

```
createJiraIssue(
  cloudId: "{cloud_id}", projectKey: "{project_key}",
  issueTypeName: "<type>", summary: "...", description: "...", contentFormat: "markdown",
  additional_fields: {
    "components": [{"id": "{component_id}"}],      // omit if empty
    "labels": [...],                                // per Lane rule
    "parent": {"key": "PROJ-XXXXX"},                // Units, if known
    "priority": {"name": "..."},                    // if given
    "{fields.release_notes}": {"value": "..."},     // if given and mapped
    "{fields.ga_date}": "YYYY-MM-DD", "{fields.ea_date}": "YYYY-MM-DD",
    "{fields.spec_reference}": "<url>", "{fields.client_commitment}": ["..."],  // Feature/Epic, if mapped
    "{fields.epic_name}": "...",                    // Epic only
    "assignee": {"accountId": "{default_assignee}"} // Features, if set
  })
```

4. Report the key, `https://{cloud_id}/browse/<KEY>`, type, initial status, any field skipped because the profile has no id for it, any fields `conventions` says must be set before the issue moves on, and, for an unparented Unit, that it still needs a parent.

**Errors:** MCP unavailable → say the Jira MCP isn't connected. Permission denied → say so for `{project_key}`. Field rejected ("cannot be set") → show the error, drop the field (it may not be on that type's create screen), and suggest checking `fields.<name>` in `profile/integrations.yaml` if the id looks wrong. Component not found → check `component_id`. Invalid parent → show the error, suggest a Feature, offer to retry without the parent.

## Related

- `workflow-prd-creation`: PRDs that Features link to.
