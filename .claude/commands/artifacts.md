---
description: List the files in a product package by phase, with a one-line summary and last-modified date for each
argument-hint: [package path or slug]
---

# /artifacts

List what a product package contains. Read-only. Use the package from the argument; with none, list the packages under `datasets/product/packages/*/` and ask which one (or cover all of them if asked).

Group the files that exist by the phase that writes them, following the manifest in `datasets/product/templates/README.md`, and give each one line: path, a one-line summary from its opening lines (for the PRD, its status and launch size), and last-modified date. After the manifest files, list launch-monitor files (`rollout-monitor_{slug}.*`, `adoption-scorecard_{slug}.*`) and then anything else in the folder under "Other files".

Files that do not exist are left out; `/status` shows what is missing.

$ARGUMENTS
