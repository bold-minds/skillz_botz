# Changelog

## Unreleased: the rebuild

- skillz becomes one skill, `write-skill`, and the tools that check and run skills: a linter, a test runner, a workflow runner and two generators. What needs Claude's judgment is a skill; what a script decides is a tool; settings live in JSON. It starts with fresh history.
- Foundation: `task validate` runs ruff with every rule on (preview included, off only where two rules clash or unittest is the framework), then the skill checks, the unit tests and coverage at 80% or more. Python and ruff are pinned and fetched by uv. CI runs it on every pull request and every push to `main` and `rebuild`, beside `claude plugin validate --strict .`.
- `tools/lint_skill.py`, the linter: reads one skill folder and fails what breaks the shape every skill shares (rules L1–L9, in `tools/config/lint.json` with its settings): frontmatter, sections, the Done line, shouted words, check scripts, `rules.json` and the tests that name its rules, the files SKILL.md names, and the sample cases. It runs nothing. A pull request checks only the skills it changes; a change outside `skills/` checks them all.
- `tools/call_skill.py`, the workflow runner: runs a skill's steps in order from its `skill.json`, checked against `tools/config/skill.schema.json`. Two kinds of step, `script` and `claude`; a script's `status` entries say what follows success or fail, and `retry` runs the script again after the action. A fix by Claude continues the session its work ran in. Defaults are in `tools/config/run.json`.
- The README lists every file in the repo, built or coming, with its purpose and the flow between them.
