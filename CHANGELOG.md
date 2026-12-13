# Changelog

## Unreleased: the rebuild

- skillz becomes one skill and two tools, like writing code, a linter and a test runner: `tools/lint_skill.py` (here), then `tools/run_skill.py` and `skills/write-skill` (coming). What needs Claude's judgment is a skill; what a script decides is a tool. It starts with fresh history.
- Foundation: `task validate` runs ruff with every rule on (preview included, off only where two rules clash or unittest is the framework), then the skill checks, the unit tests and coverage at 80% or more. Python and ruff are pinned and fetched by uv. CI runs it on every pull request and every push to `main` and `rebuild`, beside `claude plugin validate --strict .`.
- `tools/lint_skill.py`: reads one skill folder and fails what breaks the shape every skill shares (rules L1–L9): frontmatter, the four sections, the Done line, shouted words, check scripts and their tests files, the files SKILL.md names, and the sample cases. It runs nothing. `task skills` runs it on each skill. A pull request checks only the skills it changes; a change outside `skills/` checks them all.
