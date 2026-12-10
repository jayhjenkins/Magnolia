# Notion Publish: {Feature name}

**Hub:** [{hub page title}]({hub page URL})
**Folder:** [{folder page title}]({folder page URL})
**First published:** {YYYY-MM-DD}
**Last published:** {YYYY-MM-DD}

<!--
Reader: the PM, and any later sync tool. Written by the workflow-notion-publish skill (phase 9 of /ship-it) and revised in place on every publish; never by hand.
Great: a republish can find every Notion page for this package from this file alone, without searching the hub. Adequate: the pages are listed, but some must be found by title.
Length: one line per file. Keep the layout exactly as below so a tool can parse it.
-->

## Published

| File | Notion page | Last published |
|------|-------------|----------------|
| `PRD_{slug}.md` | [{page title}]({page URL}) | {YYYY-MM-DD} |
| `{file}` | [{page title}]({page URL}) | {YYYY-MM-DD} |

## Not published

- `{file}`: {one-line reason: working paper, not markdown, or failed}
