# skillz

Skills for writing skills.

skillz is being rebuilt from scratch on the `rebuild` branch. The skills on `main` stay installable until the rebuild merges. After that they live only at the `pre-rebuild` tag. Each skill comes back in its own pull request into `rebuild`.

## How a skill is built here

- A skill's `SKILL.md` teaches how to do the work: the method, the judgment calls, which tool to use, and examples.
- A rule that a script or linter can decide from the output is a check, never a sentence in `SKILL.md`. Each check has a unit test, with a broken output for every rule that it must fail.
- Nothing grades how the agent worked: no transcript readers, no graders of model trials.

## Checks

`task validate` runs the same checks as CI. You need [Task](https://taskfile.dev) and [uv](https://docs.astral.sh/uv/); uv fetches the pinned Python, ruff and coverage. Each step also runs alone:

- `task lint`: ruff with every rule on, preview rules included (`ruff.toml`). The only rules off clash with another rule or with unittest, each with its reason beside it.
- `task unit`: each skill's unit tests, `skills/<name>/tests/test_*.py`. A skill with a check script and no tests fails.
- `task coverage`: the skills' scripts covered by their unit tests, lines and branches, at least 80%.

CI also runs `claude plugin validate --strict .`.

## Install

```
claude plugin marketplace add bold-minds/skillz_botz
claude plugin install skillz@skillz
```
