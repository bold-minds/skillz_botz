# skillz

A skill for making skills, and the tools that check them: write, lint, run.

| Part | Like | What it does |
|---|---|---|
| `skills/write-skill` (coming) | writing the code | Claude writes a skill: `SKILL.md` for what takes judgment, a check script for every rule a script can decide |
| `tools/lint_skill.py` | a linter | reads a skill folder and fails what breaks the shape every skill shares; runs nothing |
| `tools/run_skill.py` (coming) | a test runner | runs a skill's unit tests, then the skill on its sample case, graded by its own check script |

What needs Claude's judgment is a skill; what a script decides is a tool. skillz is being rebuilt from scratch on the `rebuild` branch, one pull request at a time: the linter, the test runner, then write-skill. The rebuilt repo starts with fresh history.

## A skill

```
skills/<name>/
  SKILL.md                          the steps Claude follows
  references/                       only what SKILL.md names
  scripts/check_<output>.py         its validator: --inputs before the work, the output after it
  tests/test_check_<output>.py      good and broken outputs, built in code
  tests/cases/<case>/               a sample case: prompt.md and the input files it names
```

Claude's work is the one part that varies from run to run. Every pass or fail is decided by a script.

## Checks

`task validate` runs the same checks as CI. You need [Task](https://taskfile.dev) and [uv](https://docs.astral.sh/uv/); uv fetches the pinned Python, ruff and coverage. Each step also runs alone:

- `task lint`: ruff with every rule on, preview rules included (`ruff.toml`). The only rules off clash with another rule or with unittest, each with its reason beside it.
- `task skills`: `tools/lint_skill.py` on each skill.
- `task unit`: the tools' unit tests, then each skill's.
- `task coverage`: the tools and each skill's scripts covered by their unit tests, lines and branches, at least 80%.

`SKILLS` picks the skills: every skill by default, or `task validate SKILLS="write-skill"`. A pull request checks only the skills it changes. A change outside `skills/` (the tools included) checks them all; a change to only `README.md` or `CHANGELOG.md` checks none. CI also runs `claude plugin validate --strict .`.

Scripts run on the pinned Python through uv: each starts with `#!/usr/bin/env -S uv run --no-project --python 3.14 python` and runs as `<path>/script.py`.

## Install

```
claude plugin marketplace add bold-minds/skillz_botz
claude plugin install skillz@skillz
```
