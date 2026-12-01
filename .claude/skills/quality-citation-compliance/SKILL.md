---
name: quality-citation-compliance
description: Use when finishing or reviewing a document that makes factual claims (memo, PRD, research, analysis) - checks every claim is traceable, nothing is invented, quotes are verbatim and no "(source needed)" marker is left
allowed-tools: Read, Grep, WebFetch
---

# Citation Compliance

This check agrees with the house style (`scripts/prompts/house-style.md`): claims are accurate and traceable, the body stays clean, and sources go in a compact end note or the card comment. It does not require inline citations, footnotes on every sentence, or provenance narration in the body.

## The check

Before a document is complete:

1. **Every factual claim can be traced.** For each number, quote, customer statement, date or decision, you can name where it came from (a file, meeting, query, URL). You don't have to show it in the body; you have to be able to.
2. **Nothing is invented.** No made-up numbers, names, metrics, quotes, links or success stories. An estimate is labelled as one; a gap is stated plainly or marked TBD; plans aren't presented as settled unless the source says so.
3. **Quotes are verbatim** and attributed to the person who actually said them. Paraphrase goes without quote marks.
4. **Links are real.** No placeholder URLs. When a link's accuracy matters to the reader, open it and confirm it resolves to what you claim.
5. **No `(source needed)` markers remain.** Resolve each one by finding the source, or by removing or softening the claim. A document with an unresolved marker is not complete.

## Where sources go

- When the reader may want to verify (research, data, numbers): a short **Sources** note at the end, one line per source.
- Otherwise: sources, method and confidence go in the card comment.
- In the body, name a source only when the reader needs it to weigh the claim ("two customers asked for this"). Refer to meetings by date, title and attendees, not local file paths, in anything that leaves the workspace.

If the check fails and you can't fix it from the available material, say what is missing in the card comment rather than completing with the gap hidden.
