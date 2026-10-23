---
description: Set up launch monitoring for a feature — a rollout-health page (goal metric, do-no-harm metrics, verified Pendo tagging, baseline, sample-size target, recurring /loop check) and an adoption scorecard page (the PRD's adoption/outcome metrics, baselined, refreshed by a Schedules job that leaves a review card)
---
MANDATORY: Use the `workflow-launch-monitor` skill at `.claude/skills/workflow-launch-monitor/SKILL.md`.

Set up launch monitoring for the feature named or pathed in the argument below. This builds two HTML pages in the feature's product package, each rendered from a JSON data file by `scripts/launch_monitor_lib.py`:

1. **Rollout health** (Part A). Identify what's launching and choose a goal metric plus do-no-harm metrics. Validate the Pendo tagging for each one before trusting it, then establish a baseline. Compute how many observations are needed for statistical significance and how long that will take. Write `rollout-monitor_<slug>.json`, render it, and set up a recurring check (via the `loop` skill) that tracks it and evaluates once the target is hit.
2. **Adoption scorecard** (Part B). Take the adoption and outcome metrics from the package's PRD and metrics doc and give each one a fixed query recipe. Baseline them, write `adoption-scorecard_<slug>.json`, render it, and schedule a refresh on the board's Schedules tab. Each refresh updates the data, re-renders the page, and leaves a review card, until the target date.

If a monitor already exists for this feature, running this again does a targeted correction pass instead of starting over. An older markdown `rollout-monitor_<slug>.md` is converted to the data file and page, and the `.md` is left in place.

$ARGUMENTS
