# skillz

Skills for writing skills.

skillz is being rebuilt from scratch on the `rebuild` branch. The skills on `main`, tagged `pre-rebuild`, stay installable until the rebuild merges. Each skill comes back in its own pull request into `rebuild`.

## How a skill is built here

- A skill's `SKILL.md` teaches how to do the work: the method, the judgment calls, which tool to use, and examples.
- A rule that a script or linter can decide from the output is a check, never a sentence in `SKILL.md`. Each check has a unit test, with a broken output for every rule that it must fail.
- Nothing grades how the agent worked: no transcript readers, no graders of model trials.

## Checks

`task setup` once, then `task check`, which CI also runs on every pull request:

- `task lint`: ruff with every rule on (`ruff.toml`). A rule is off only with its reason beside it.
- `task unit`: each skill's unit tests, `skills/<name>/tests/test_*.py`.

CI also runs `claude plugin validate --strict .`.

## Install

```
claude plugin marketplace add bold-minds/skillz_botz
claude plugin install skillz@skillz
```
