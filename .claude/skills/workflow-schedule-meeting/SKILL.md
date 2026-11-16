---
name: workflow-schedule-meeting
description: Find available meeting times via Microsoft 365 MCP and write structured time slot options into a collab task for human selection
---

# Schedule Meeting Workflow

## Purpose

Automate the scheduling legwork: find mutually available times for meeting attendees using the Microsoft 365 MCP, format them as selectable options in the task, and let the operator pick one in the web UI.

## When to Use

- Task has `task_type: schedule-meeting` in its frontmatter
- Task is in the `collab` queue with status `open`

## Core Rule (MANDATORY)

You ALWAYS deliver 3–4 selectable slots and end with `agent:complete`. The web UI renders a slot picker — the operator's interaction is clicking, not answering questions.

Never use `agent:ask` to:
- Ask which slot is best
- Ask permission to widen the search
- Ask whether to propose imperfect options (soft calendar conflicts are fine — note them inline)
- Ask whether to propose despite missing attendee availability (use the operator-only fallback in Step 4)

`agent:ask` is reserved for hard blockers only: unresolvable attendee email, mgc auth failure, or genuinely zero operator availability across 10 business days.

## Workflow

### 1. Read the Task

```bash
./scripts/task.sh show {TASK_ID}
```

Extract from frontmatter:
- `meeting_attendees` — list of email addresses
- `meeting_duration` — minutes (default 30)
- `meeting_title` — calendar event title
- `meeting_description` — event body text
- `source_meeting` — transcript that spawned this task (if any)

**Validate `meeting_description` for calendar appropriateness.** The `meeting_description` field becomes the calendar invite body that all attendees see. If it is empty, reads like internal task notes (e.g., "the operator mentioned wanting to..." or "At end of catch-up, Zach suggested..."), or describes how the task was created rather than what the meeting is *for*, rewrite it:

1. Derive the meeting's purpose from the task title, task description, and source meeting transcript (if available)
2. Write 1-2 concise sentences describing what the meeting is about from the attendees' perspective
3. Update the `meeting_description` frontmatter field with the rewritten version before proceeding

Examples of rewrites:
| Original | Rewritten |
|---|---|
| *(empty)* | "Biweekly sync to review Home product roadmap progress and discuss blockers" |
| "During standup the operator said they'd set up time with Brandon to align on HOAi rollout" | "Align on HOAi rollout plan, timeline, and next steps" |
| "Zach suggested standardizing a recurring touch base to stay aligned on Pay" | "Recurring sync to stay aligned on Pay priorities and surface blockers early" |

**Working sessions, reviews, and sign-offs need an outcome and prep.** If the meeting is a working session, review, sign-off, or reconcile/decide session (not a recurring sync or 1:1), the description must also:
- Name what the session should produce or decide (e.g. "Output: a JTBD map for the five admin flows and a list of UX inconsistencies", "Decide which PRs must land before the demo").
- List the concrete items in scope when the ask names them as a set ("the five flows", "everyone's hypotheses") — spell them out from the source transcript rather than referring to them by count.
- Point at any pre-read that exists (survey data, PRD, doc path or link from the transcript or task). If none is known, omit the line; do not invent one.
If the source names prep someone owes before the meeting ("send the MC list over", "pull the association counts"), add a `Before:` line naming who brings what, so the meeting is spent deciding. If the source states the operator's position on the question (e.g. "own home services, Thumbtack as secondary"), open the agenda with it so the group starts from it.
Keep it to 2-5 short lines total.

### 1b. Detect Recurring Series

Check the task title, description, and source meeting transcript for signals that this is a **recurring** meeting rather than a one-off:
- Keywords: "recurring", "weekly", "biweekly", "bi-weekly", "monthly", "standing", "series"
- A specified count: "5 weeks", "for the next 8 sessions", "through end of quarter"
- Calendar cadence language: "every Monday", "each Tuesday afternoon"

If the meeting is recurring:
1. Note the **frequency** (weekly, biweekly, monthly) and **count** (number of occurrences, or an end date to compute it from). Honor the exact count the task specifies — if it says "5 weeks", propose a 5-occurrence series, not 4.
2. Find slots for the **first occurrence only** — propose 3–4 options for when the series should start.
3. In the `## Suggested Times` output (Step 5), add a recurrence marker above the slots:

   ```markdown
   <!-- RECURRENCE:weekly|5 -->
   **Recurring:** Weekly for 5 weeks
   ```

   The `<!-- RECURRENCE:frequency|count -->` comment tells the UI to create a recurring calendar event, not N independent invites. Supported frequencies: `weekly`, `biweekly`, `monthly`.

4. Each slot's display line should reflect the series start: e.g., "**Option 1:** Starting Tuesday, March 25 at 10:00 AM ET, recurring weekly for 5 weeks _(all attendees free for first session)_"

If the meeting is one-time (no recurrence signal found), skip this step entirely.

### 2. Gather Time Preferences (Optional)

If `source_meeting` exists, read the transcript and look for scheduling hints:
- **Urgency / same-day / next-day:** "this afternoon", "today", "ASAP", "right now", "tomorrow", "tomorrow morning"
- "next week", "this Thursday", "before Friday"
- "30 minutes", "an hour"
- "morning", "afternoon"

Use these to narrow the search window. If no hints, default to **next 5 business days**.

**Need-by date.** Also read the task and transcript for the date the meeting is FOR, even when nobody names a meeting day: "build is ready Oct 29", "Home moves into Orchestra next week", "before the demo", "test Oct 29-Nov 5". The meeting is useful only before (or inside) that window. Write the need-by date in your notes, end the first search at it, and run the Step 4 expansion only after the window has been searched in full, including the 30-minute duration retry. Slots after the need-by date count as compromised for Rule 8, and Rule 9 says how to label them.

**Same-day and next-day urgency.** When the task or transcript says "today",
"this afternoon", "ASAP", or "tomorrow", the request is time-critical — the
operator wants the meeting on THAT day, not next week. Set `--start` to
**today's date** (or tomorrow's, for "tomorrow") and `--end` to the day after.
Search the urgent window FIRST. Only widen beyond those 1-2 days if zero slots
exist, and when you do widen, say so explicitly in the slot notes ("no
availability today/tomorrow — earliest open slot is ..."). Never silently skip
the requested day(s) because the default 5-business-day window happens to start
later.

If the task or transcript mentions alternative days ("Monday or Tuesday", "this week or next"), search ALL mentioned alternatives — do not limit to the first one. When the ask names two consecutive days, set `--start` and `--end` to span both.

### 3. Resolve Attendee Emails

If any attendee entry looks like a name (no `@`), attempt to resolve it in this order:

1. **Check the source transcript** — if `source_meeting` exists, read it and look for the `participant_emails:` frontmatter field. This maps participant names to corporate emails (resolved at ingest via Microsoft Graph). Match attendee names against this mapping.
2. **Check the email cache** — read `datasets/people/email_cache.json` which accumulates all resolved name→email mappings across transcripts.
3. **Search Outlook** — use MCP tool `outlook_email_search` to search your mailbox for messages from/to that person's name and extract their email from the results.
4. **If all fail** — use `agent:ask` to request the email from the operator:
   ```bash
   ./scripts/task.sh agent:ask {TASK_ID} "I need the email address for {name}. Who should I invite?"
   ```
   Then STOP. Do not continue.

**Every attendee must be an email before Step 4.** Never pass a bare name (e.g. `Joshua`) to `find_meeting_times.py`, and never silently drop one. A name you cannot resolve through steps 1-3 is the hard blocker above: `agent:ask` and STOP.

**Write resolved emails back.** Once a name resolves, replace it in the `meeting_attendees` frontmatter with the email, so the invite created from the slot picker reaches them. An email guessed from a naming pattern (e.g. `first.last@`) is NOT resolved: treat it as unresolved and list it under **Attendees to confirm**.

**Group references and inferred attendees.** If the task or transcript invites a group ("the team", "Joshua and others", "everyone from standup"), expand it from the source transcript's `participants:` / `participant_emails:` frontmatter. If the group still can't be fully named, or an attendee was inferred from an `Unknown` speaker label, propose slots for the attendees you have AND add an `**Attendees to confirm:**` line under the slot list naming who is missing or unconfirmed and why. Repeat that in the `agent:complete` comment. Do not present an inferred list as final.

**Invite who the ask names.** Required attendees are the operator plus the people the task names as attending. Someone who proposed or suggested the meeting in the source (e.g. "she suggested the three of them sit down") is not an attendee unless the ask names them as one. If you think they should be there, add them as Optional (see below), never required, and say why under **Attendees to confirm**. An optional or added person's calendar never sets the ranking, never shortens the meeting, and never pushes it later: a slot where only they are busy is a clean slot, noted "{name} (optional) busy".

**Organizer as attendee.** Always include the operator (their email from `python3 -c "import sys; sys.path.insert(0,'scripts'); import profile_lib; print(profile_lib.email())"`) as an explicit attendee in the `--attendees` list so they appear on the invite — do not assume the calendar provider adds the organizer automatically.

**Optional attendees.** If the task mentions someone with hedging language ("possibly", "maybe", "if available"), note them in the `## Suggested Times` output as "Optional: {name} ({email})" beneath the slot list. Do not block on their availability when finding slots, but do not silently drop them — they should appear on the calendar invite as optional.

### 4. Find Available Times

Run the `find_meeting_times.py` script (uses `mgc` CLI to call Microsoft Graph findMeetingTimes):

```bash
python3 ./scripts/find_meeting_times.py \
  --attendees "email1@co.com,email2@co.com" \
  --duration 30 \
  --max-slots 4
```

The script defaults to the next 5 business days. To narrow by transcript hints:
```bash
python3 ./scripts/find_meeting_times.py \
  --attendees "email@co.com" \
  --duration 30 \
  --start "2026-03-25" \
  --end "2026-03-28" \
  --max-slots 4
```

If the result has zero slots (`"slots": []`) OR `empty_reason` indicates `AttendeesUnavailableOrUnknown` (Graph can't see an attendee's calendar — permissions, free/busy not shared, etc.):

1. **Expand once.** Add 5 more business days via `--start`/`--end` and retry. If that returns slots, use them.

2. **Operator-only fallback.** If still zero/unknown, propose 4 slots from the operator's preferred ad hoc windows (Tue/Thu afternoons, Mon 2:00–4:00 PM ET) that do not conflict with the operator's calendar. Run `find_meeting_times.py` with `--attendees "<the operator's email only>"` to confirm the operator is free, then format those as the suggested times. In the display line for each slot, append `(attendee calendar not visible — they'll RSVP)` instead of the normal `(all attendees free)` parenthetical.

3. **Hard block only.** Only call `agent:ask` if the operator themselves has zero availability across the next 10 business days — that is a real scheduling failure. Do NOT ask whether to widen, whether to propose anyway, or which option is best.

**Day-pinned asks.** If the ask names a day ("Friday", "tomorrow"), search that whole day first (use `--start`/`--end` for just that date) and, when it is tight, retry with the shorter duration the ask allows (e.g. 30-45 min) before looking at other days. Only if that day has no clean slot (Rule 8) offer the nearest alternative days, and say so in the completion comment ("Friday had no clean slot; Options 3-4 are Thursday").

**Do NOT use MCP tools for availability lookup** — the headless dispatch environment does not have MCP access. Always use the `find_meeting_times.py` script.

### 5. Format Suggested Times

Write a `## Suggested Times` section into the task description. Each slot MUST include an HTML comment with machine-parseable data followed by a human-readable line.

**Slot quality rules:**
0. **No past or imminent slots.** Check the current time (`date -u`) before formatting. Discard any slot that starts less than 60 minutes from now. A slot that has already passed must never appear as an option.
1. **No weekends or out-of-hours.** Every proposed slot must fall within Monday–Friday, 9:30 AM – 5:00 PM ET. Discard any Graph-returned slot outside this window.
2. **Prefer conflict-free for required attendees.** Rank slots where ALL required (non-operator) attendees are free above slots with attendee conflicts. If 3+ conflict-free slots exist, do not include conflicted ones. If fewer than 3 are conflict-free, fill to 4 total with conflicted slots ranked LAST and prefix the availability note with a warning (e.g., "Dennis has a conflict — Trisha free").
3. **Operator soft conflicts are fine.** The operator's own tentative/soft conflicts may be noted inline but do not deprioritize the slot.
4. **The Thursday 1:00-3:00 PM 1:1 block is for 1:1s.** Only a 1:1 (exactly one non-operator attendee AND framed as a 1:1 / check-in) may be ranked first inside it. Any other meeting (team debriefs, reviews, sign-offs, demos, group syncs) goes in the block only when no clean slot exists in the requested window: rank it below clean slots and note "inside your 1:1 block, protected for 1:1s". Never describe a block slot as "good" for a non-1:1 meeting.
5. **Describe the window accurately.** If the ask was "today or tomorrow" and only some options fall in that window, say exactly which ones in the slot notes and in the completion comment (e.g. "Options 1-2 are Thursday, inside the ask; 3-4 are Friday, one day late"). Do not summarize the set as covering days it does not cover.
6. **Protected blocks are exclusions, not soft conflicts.** Graph often reports the operator as free during holds, so check every slot against the Calendar Structure Reference yourself. Drop any slot that overlaps a Focus Time block, the Friday 2:00-5:00 PM protected block, the Lunch Hold, or the 9:00-9:30 AM drop-off buffer. Rule 3 does not apply to these. Use one only if Rule 8's widened search still leaves fewer than 3 slots: rank it last and note "gives up your protected {block}".
7. **Overlapping a fixed meeting is a conflict.** If a slot's time range intersects any meeting listed in the Calendar Structure Reference (Daily Anchors or Day Characters, e.g. Wed 2:00-3:00 PM vs Home L10 at 2:30), drop it or label it "overlaps {meeting}" and rank it with conflicted slots. "Right before" / "tight transition" is only for a slot that ends at or before the next meeting starts.
8. **Widen before padding.** A clean slot = all required attendees free, no protected block (Rule 6), no fixed-meeting overlap (Rule 7). If the window has fewer than 3 clean slots, run the Step 4 expansion once (add 5 business days, or for same-day/next-day asks, the next 1-2 business days) before filling with compromised slots. Say in the completion comment how many clean slots were found and why any compromised ones remain.
9. **Inside the need-by window first.** When Step 2 found a need-by date, rank clean slots inside the window first. A slot after the need-by date is labelled "after {need-by event}" and ranked below every in-window slot. If no option falls inside the window, the completion comment names each business day in the window and the reason it has no option (e.g. "Nov 3-4: you are busy all afternoon; Nov 5: Sagar busy"). Never skip days without a reason.
10. **The requester and the work's owner are required.** The person who asked for the meeting (the operator, or a named attendee who asked to meet; not someone who only suggested that other people meet), or who owns the work being reviewed, must be free. A slot where that person is busy is not an option. Drop it, don't pad with it. Tentative is a conflict for Rule 2 ranking. Before falling back to slots where they are busy, retry the window at 30 minutes and across the full 9:30 AM-5:00 PM day. If they are still busy in every slot, use `agent:ask` with the closest two times and the reason.
11. **Urgent asks: offer a trade-off before going past the need-by.** When the ask is same-day/next-day, or the need-by date is within 3 business days, and the urgent window plus Rule 8's 1-2 day widening still has fewer than 3 clean slots, look for slots where every required attendee is free and the only problem is one of the operator's own movable commitments: the Thursday 1:00-3:00 PM 1:1 block, L10 Follow-Ups, an optional or tentative standup, or a recurring 1:1 that could move. Offer up to 2 of them labelled "trade-off: move/skip {meeting}" and rank them above any slot more than 2 business days past the need-by. These stay excluded: Focus Time, the Friday 2:00-5:00 PM block, the Lunch Hold, the drop-off buffer, and team or leadership meetings the operator runs or attends as a core member (Home L10, Product L10, Payments L10, exec reviews). A slot where a required attendee is busy is not a trade-off. In the completion comment, say which options are trade-offs and which are past the need-by.

**For each slot, cross-reference the ET time against the Operator's Calendar Structure Reference (below) and append a short contextual note** after the availability info. The note should help the operator evaluate soft tradeoffs at a glance. Keep each note to 1 short sentence max.

Context notes should cover whichever of these is most relevant to that slot:
- Whether it falls in a designated block (1:1 block, focus time, etc.)
- Back-to-back risk with adjacent meetings ("follows your Pay L10 — tight transition")
- Day character ("Tuesday is already your heaviest day")
- Policy fit for recurring meetings ("inside your Thursday 1:1 block" or "outside 1:1 block — fine for ad hoc")
- Clean openings ("open slot, no adjacency issues")

```markdown
## Suggested Times

<!-- SLOT:1|2026-03-25T14:00:00Z|2026-03-25T14:30:00Z -->
**Option 1:** Tuesday, March 25 at 10:00 AM - 10:30 AM ET _(all attendees free)_ — overlaps Home Standup window

<!-- SLOT:2|2026-03-26T18:00:00Z|2026-03-26T18:30:00Z -->
**Option 2:** Wednesday, March 26 at 2:00 PM - 2:30 PM ET _(all attendees free)_ — right before Home L10 at 2:30

<!-- SLOT:3|2026-03-27T15:00:00Z|2026-03-27T15:30:00Z -->
**Option 3:** Thursday, March 27 at 11:00 AM - 11:30 AM ET _(all attendees free)_ — open slot, no adjacency issues

<!-- SLOT:4|2026-03-27T18:00:00Z|2026-03-27T18:30:00Z -->
**Option 4:** Thursday, March 27 at 2:00 PM - 2:30 PM ET _(all attendees free)_ — inside your 1:1 block, protected for 1:1s (ranked last)
```

**Critical format requirements:**
- `<!-- SLOT:N|startISO|endISO -->` — the web UI JavaScript parses these HTML comments to render the time picker. They must be on their own line, exactly this format.
- Start/end times in the comments are UTC (ISO 8601 with Z suffix)
- Display times are converted to ET (America/New_York) for readability
- Include day of week + date + time range in the display text
- Context note goes after the availability parenthetical, separated by " — " (em dash is OK here in UI display text, not in prose content)

### 6. Update the Task

Append the suggested times to the task description:

```bash
./scripts/task.sh update {TASK_ID} \
  --comment "Found {N} available time slots for: {attendee list}. Select a slot in the task board UI to create the calendar event."
```

Also update the description body to include the `## Suggested Times` section. Use `task_lib.update_task_description()` or write the updated body directly.

### 7. Complete Agent Work

**Gate before completing.** Re-read the task frontmatter. If any `meeting_attendees` entry has no `@`, go back to Step 3 (resolve it or `agent:ask` and STOP). If any slot violates Slot quality rules 0, 6, or 7 without the required note, fix the slot list first.

**Per-slot check (write it out before completing).** For each slot, list in your own notes: (a) the fixed meetings and protected blocks from the Calendar Structure Reference that fall on that day, and whether the slot's start-to-end range intersects any of them (compare end time to the next meeting's start, not just the start); (b) whether the day matches the day the ask named; (c) whether the slot is on or before the need-by date (Rule 9); (d) whether the requester / owner is free (Rule 10). Any slot that intersects must be dropped or labelled "overlaps {meeting}" per Rule 7. Make sure the option numbers in your completion comment match the `<!-- SLOT:N -->` numbers exactly.

```bash
./scripts/task.sh agent:complete {TASK_ID}
```

The task stays in the `collab` queue with `agent_status: complete` for the operator to review and select a time slot in the web UI.

## The Operator's Calendar Structure Reference

Use this reference when annotating suggested time slots in Step 5.

### Work Hours & Hard Constraints
- **Work hours:** 9:00 AM - 5:00 PM ET, Monday-Friday
- **Hard start:** 9:30 AM (school drop-off buffer before 9:30)
- **Hard end:** 5:00 PM
- **Lunch Hold:** Noon-1:00 PM daily
- **School pickup windows:** 11:45 AM-12:15 PM (early) or 12:45-1:15 PM (standard) — variable days, avoid 11:45 AM-1:15 PM when uncertain

### Daily Anchors (Every Day)
- 9:00-9:30 AM — School drop-off buffer (no meetings)
- 10:00-10:30 AM — Home Standup (tentative)
- 10:30-11:00 AM — Pay Standup (tentative)
- 2:00-2:25 PM — HOAi Voice Sync (optional daily standup)

### Focus Time Blocks (Hard-Protected)
- **Monday 11:00 AM-Noon** — Focus Time
- **Wednesday 9:30 AM-Noon** — Extended Focus Time (most protected block of the week)
- **Friday 9:30 AM-Noon** — Focus Time
- **Friday 2:00-5:00 PM** — Protected (no new meetings unless urgent)

### Day Characters
- **Monday** — Leadership & Strategy. Key meetings: Weekly Prep (9:30), RE Product Collab (1 PM), Product Leadership Connect (2:30), AI-DLC/CMP L10 (3 PM bi-weekly), Haoyu 1:1 (4 PM bi-weekly). 3rd Monday: exec-facing monthly reviews.
- **Tuesday** — Team Operations (heaviest day). Morning packed: Dave RE Q&A + Payments L10 (9 AM), Release Planning (10), Pay Triage (11 bi-weekly). Afternoons lighter but use sparingly.
- **Wednesday** — Deep Work & Home L10. Morning fully protected (focus). Afternoon: RE/Portal Refinement (1 PM), Home L10 (2:30-4), L10 Follow-Ups (4:30-5:30).
- **Thursday** — People & Product Rhythm. CS Standup (9:30), Product L10 (10 bi-weekly), Sprint Demo (11 bi-weekly). **1:1 Block: 1:00-3:00 PM** (designated home for all recurring 1:1s). Trisha 1:1 (4 PM bi-weekly).
- **Friday** — Light & Reset. Focus until noon. One recurring check-in (1:30 PM). Afternoon protected.

### 1:1 Scheduling Policy
- **Recurring 1:1s** must go in the **Thursday 1:00-3:00 PM block** (exceptions: Haoyu Mon 4 PM, Trisha Thu 4 PM — already established)
- **Ad hoc / one-off 1:1s** are flexible — prefer Tuesday or Thursday afternoons, or Monday mid-afternoon. Avoid Wednesday mornings and Friday afternoons.

### Preferred Scheduling Slots (for ad hoc meetings)
- **Best:** Tuesday afternoon, Thursday afternoon (outside 1:1 block), Monday 2:00-4:00 PM
- **Avoid:** Wednesday before noon, Friday after 2 PM, any Focus Time block

## Error Handling

| Error | Action |
|-------|--------|
| `mgc` not found | `agent:fail` with install instructions |
| mgc auth expired | `agent:fail` — "Run `mgc login --scopes 'Calendars.ReadWrite User.Read.All'`" |
| No attendee emails resolvable | `agent:ask` the operator for email addresses |
| Zero availability found | Expand range once, then fall through to operator-only fallback (Step 4). Do not ask. |
| `AttendeesUnavailableOrUnknown` | Same — propose against the operator's calendar, tag each slot "(attendee calendar not visible — they'll RSVP)". |
| All slots have soft conflicts | Propose them anyway with conflict notes inline. Do not ask "want to widen?". |

## Success Criteria

- Task updated with 2-4 selectable time slots, none in the past
- Option numbers in the completion comment match the SLOT numbers; day named in the ask was searched in full before other days
- Every attendee is an email; missing or inferred attendees are named under **Attendees to confirm**
- No slot sits in a protected block or overlaps a fixed meeting unless it is ranked last with that stated
- When the context implies a need-by date, the first options fall before it, or the completion comment gives a reason for each skipped day in the window
- No option has the requester or the work's owner busy
- Required attendees are the operator plus the people the ask names; anyone added is Optional and does not drive ranking or length
- For urgent asks, a movable operator commitment is offered as a labelled trade-off before any slot more than 2 business days past the need-by
- Working sessions, reviews, and sign-offs name the expected output or decision in `meeting_description`
- HTML comments in exact `<!-- SLOT:N|start|end -->` format
- Display times in ET with day-of-week
- Agent status set to `complete`
- Task remains in collab queue for human selection
