---
name: workflow-notion-publish
description: Use when a PM wants a finished product package shared with engineering and go-to-market (phase 9 of /ship-it, /ship-it --publish, or /publish-notion) - publishes the PRD and supporting documents to the team's Notion hub from the profile, updates pages in place on a republish, and records what was published in the package
---

# Publish a package to Notion

Engineers and go-to-market staff read the package in the team's Notion hub, by hand or through an MCP. This skill copies the package there when the PM decides it is ready, and records what it published so a republish updates the same pages. After publishing, the Notion copy is what engineering reads.

It runs as phase 9 of `/ship-it`, as `/ship-it --publish <package>`, or as `/publish-notion <package>`. It is interactive only. Never run it in a background run or from a sub-agent; in a background run, skip it and say how to publish later.

Package layout, the published set and the record file are in `datasets/product/templates/README.md` (Publishing to Notion). Read it first.

## Tools

Use the Notion MCP server's fetch, create-pages and update-page tools. Their names end in `notion-fetch`, `notion-create-pages` and `notion-update-page`; the prefix depends on how the server was connected. Before writing any page content, read the server's markdown spec by fetching `notion://docs/notion-flavored-markdown-spec`.

If no Notion tool is available, say so, tell the PM to connect the Notion MCP server, and stop without changing any local file.

## Step 1: Destination

```bash
python3 scripts/profile_lib.py --notion-config
```

It prints `hub_page`, `packages_page`, `guide_page` and `conventions`. If `packages_page` is empty, this is the first publish for this PM:

1. Ask the PM for their team's hub page URL, and fetch it.
2. Find where packages belong: a child page for product packages. If the hub has a page of instructions for agents, read it.
3. Confirm the choice with the PM. If the hub has no obvious place, ask the PM which page to use; never create structure in their hub.
4. Save the pages:

```bash
python3 scripts/profile_lib.py --set-notion hub_page=<url> packages_page=<url> guide_page=<url>
```

Leave out `guide_page` when the hub has no instructions page.

## Step 2: Hub conventions

If `guide_page` is set, fetch it and follow it for the package folder name, page names, page header and anything else it specifies. The profile's `conventions` text adds to it. The hub's conventions win over the defaults below.

Defaults when the hub says nothing:

- The package folder is a page titled `{YYYY-MM-DD} {Feature name}`, using the date the package was first published.
- Each document is a child page titled `{Artifact} — {Feature name}`, for example `PRD — Dynamic Forms`.
- No header block.

## Step 3: What is published

The conventions README owns the default published set and the working papers that stay local. The PM can add or remove files at the confirm, with one exception: `expansion-proposals.md`, `red-team-report.md` and `run-decisions.md` are never published, so do not offer them. This version publishes markdown documents only; list any other files (images, HTML) in the final report as not published.

## Step 4: Existing copy

- **Record exists.** If `{package}/notion-publish.md` exists, this is a republish. Update the recorded pages in place and never create duplicates. Create pages only for files that were not published before.
- **No record.** Fetch `packages_page` and look for a folder for this package, by name and by meaning. If one exists, adopt it: match its child pages to files by title, update those, and create the missing ones. Do not create a second folder.
- **Working papers already in Notion.** If the folder holds a page for a file that is never published (expansion proposals, red-team report, run decisions), or for a file kept local that the PM did not add this time (the business case, the Jira draft), do not update it. Name it at the confirm and offer to move it to Notion's Trash; do so only if the PM agrees, then turn any link to it in the other pages into plain text.
- **Edited in Notion.** On a republish or an adoption, fetch each target page first. If it was last edited after its recorded publish date, or there is no record, tell the PM which pages were edited in Notion and ask before overwriting them, because the Notion copy is what engineering reads.

## Step 5: Confirm

This is the one plain-language confirm before anything is written to Notion. In one message, tell the PM:

- where it will go: the hub and the folder name;
- the pages to create and the pages to update;
- what stays local;
- the PRD's status, and how many decisions are still Parked in `run-decisions.md`.

The status and parked decisions inform the PM; they do not block. On no, change nothing and say: "Publish later with `/publish-notion {package}`."

## Step 6: Write

1. **Folder.** Create the folder page under `packages_page`, or use the existing one. Give it a short intro: the PRD is the canonical document and the others support it. Add the Jira links when the package or the PRD records them.
2. **Pages.** Create or update the child pages, the PRD first, then in the order of the manifest.
3. **Convert each file.**
   - The title goes in the page title, not repeated as an H1.
   - Strip HTML comments.
   - Keep `[E#]` citations, IDs, tables and the PRD status line as written. Do not rewrite, summarize or drop any content.
4. **Fix links** once every page exists. A relative link to another published package file becomes a link to that file's Notion page. A link to a file that was not published, or to a local path (a transcript, `_research/`), becomes plain text.
5. **Header.** If the hub guide defines a page header, use its fields. Take the values from the profile and the PRD: Owner from the display name and role (`profile_lib.display_name()` and `profile_lib.role()`), Status Draft while the PRD is 🚧 Drafting and Final when it is 🏃 Actionable or 🔒 Closed, and an initiative or type only if known. Without a guide, add no header.

Never delete a Notion page, apart from a working-paper page the PM agreed to remove in Step 4. Never touch pages outside this package's folder.

## Step 7: Record locally

1. Write or update `{package}/notion-publish.md` from `datasets/product/templates/notion-publish.md`.
2. In `PRD_{slug}.md`, add or update one line directly under the `**Status:**` line: `**Published:** [Notion]({PRD page URL}), {YYYY-MM-DD}`. Do not change the status. Status is the PRD's lifecycle; published is a separate fact.
3. Add one PRD changelog line, for example "Published to Notion".

If some pages failed, record only what succeeded, and report the failures plainly.

## Step 8: Report

Tell the PM:

- the folder URL;
- the PRD page URL, which they can paste into the Jira Feature's spec field;
- the pages created and the pages updated;
- the files left local, and anything skipped or failed.

End with: "Later edits to local files do not reach Notion until you publish again."

## Errors

| Problem | Action |
|---|---|
| No Notion tool available | Say so, name the Notion MCP server to connect, stop. No local change. |
| A page in the profile cannot be fetched | Say which, ask the PM for the right page, and save it with `--set-notion`. |
| The hub has no place for packages | Ask the PM which page to use. Do not create one. |
| A page in the record was deleted or moved in Notion | Tell the PM. Recreate it only if they agree, and update the record. |
| A page fails to write | Continue with the rest, record only what succeeded, report the failure. |
| Run in the background or from a sub-agent | Do nothing. Say "Publish to Notion with `/ship-it --publish {package}` when the package is ready to share." |

There is no automatic sync in either direction. Edits made in Notion do not come back to the package, and local edits do not reach Notion until the PM publishes again.
