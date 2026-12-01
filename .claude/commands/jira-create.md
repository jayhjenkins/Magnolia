Use the **workflow-jira-home** skill (`.claude/skills/workflow-jira-home/SKILL.md`), in direct mode: the operator is present.

Read the board target first: `python3 scripts/profile_lib.py --jira-config`.

Arguments: none (asks which type fits), or `--feature "name"`, `--unit "summary"`, `--bug "summary"`, `--regression "summary"`, `--spike "summary"`, `--hotfix "summary"`, `--epic "name"`, `--story "summary"`.
