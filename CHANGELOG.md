# Changelog

## Unreleased: the rebuild

- skillz becomes three skills, like writing code, a linter and a test runner: `lint-skill` (here), then `run-skill` and `write-skill` (coming). It starts with fresh history.
- Foundation: `task validate` runs ruff with every rule on (preview included, off only where two rules clash or unittest is the framework), then each skill's checks, then coverage of the scripts at 80% or more. Python and ruff are pinned and fetched by uv. CI runs it on every pull request and every push to `main` and `rebuild`, beside `claude plugin validate --strict .`.
- `lint-skill`: reads one skill folder and fails what breaks the shape every skill shares (rules L1–L9): frontmatter, the four sections, the Done line, shouted words, check scripts and their tests files, the files SKILL.md names, and the sample cases. It runs nothing. `task skills` runs it on each skill. A pull request checks only the skills it changes; a change outside `skills/`, or to lint-skill, checks them all.
