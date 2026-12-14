# skillz

Skills for writing skills.

skillz is being rebuilt from scratch on the `rebuild` branch. The skills on `main` stay installable until the rebuild merges. After that they live only at the `pre-rebuild` tag. Each skill comes back in its own pull request into `rebuild`.

## How a skill is built here

- A skill's `SKILL.md` teaches how to do the work: the method, the judgment calls, which tool to use, and examples.
- A rule that a script or linter can decide from the output is a check, never a sentence in `SKILL.md`. Each check has a unit test, with a broken output for every rule that it must fail.
- Nothing grades how the agent worked: no transcript readers, no graders of model trials.

## write-skill

`/write-skill` writes a skill, or revises one. It needs [uv](https://docs.astral.sh/uv/), and takes two folders:

- `sources`: `job.md`, what the skill does and when it is used, and the owner's words about it in any other `.md` file.
- `out`: the skill's folder. To revise a skill, give the folder that holds it. The skill is rewritten in place, even when the run then fails, so keep it in git.

`tools/call_skill.py` runs the steps of `skills/write-skill/skill.json` in order. Scripts decide what is done; Claude does only the two judgment steps.

1. `tools/list_rules.py` lists the sources and the old skill in `sources/sentences.json`, a row each: every sentence of a `.md` file; every code block, table line and HTML block, whole; any other line of it that holds a letter or a digit; every other file of the old skill, by its name. Only a `#` heading gets no row. It stops when `job.md` says nothing, when `sources` holds anything but `.md` files, or when a `.md` file isn't UTF-8 text.
2. Claude rules each row `teach`, `check` or `drop` in `sources/rulings.json`, and gives each dropped row a question with a pick (`work-sort.md`).
3. `scripts/check_sort.py` fails each row that has no ruling, or was dropped with no question. Claude gets the failing lines and fixes them, up to twice.
4. Claude writes the new `SKILL.md` from the teach rows and, for what a script can decide, a check script and its `rules.json`. It notes, for each teach row, the line of `SKILL.md` that says it (`work-write.md`).
5. `scripts/check_sort.py --written` runs step 3's check again, and fails each teach row whose noted line the new `SKILL.md` doesn't hold. Claude fixes those the same way.

The run prints a line per step, then the questions, then `call-skill: success` or the step it failed at.

| File | What it does |
|---|---|
| `skills/write-skill/SKILL.md` | One step: run `call_skill.py` on the skill, then reply with what it prints. |
| `skills/write-skill/skill.json` | The skill's inputs and its steps in order. |
| `skills/write-skill/work-sort.md` | Claude's instructions for ruling each row. |
| `skills/write-skill/work-write.md` | Claude's instructions for writing the new `SKILL.md` and its check script. |
| `skills/write-skill/scripts/check_sort.py`, `rules.json` | The check, and each rule's wording and fix. |
| `tools/list_rules.py`, `tools/config/sort.json` | The listing, which reads markdown with [markdown-it-py](https://github.com/executablebooks/markdown-it-py), and its settings: the old skill's folders it skips, and the abbreviations that don't end a sentence. |
| `tools/call_skill.py`, `tools/config/skill.schema.json`, `tools/config/run.json` | The runner, the shape of a `skill.json`, and the runner's defaults. |

What it doesn't do yet:

- Nothing checks the written check script: that it is there, or that it enforces each check row.
- The check holds a teach row to the line Claude noted for it. It can't tell whether that line says the rule.
- The checks catch a row Claude missed. They don't stop Claude from changing the files that judge it.
- A question reaches the owner only when Claude ends its reply with it, in the runner's `Q<n>: ` form; the check confirms it is in `rulings.json`.
- A row gets one ruling, even when it holds several rules. A sentence that starts with a small letter joins the one before it.
- An old file that isn't `.md`, such as a check script, is one row. What it holds carries over by Claude's reading of it, not rule by rule.
- It writes one `SKILL.md`, a check script and a `rules.json`. An old skill's other `.md` files are folded into the `SKILL.md`. It can't write a skill that has its own `skill.json` steps, so it can't revise itself.
- Every run lists and rules all the rows again.

## Checks

`task validate` runs the same checks as CI. You need [Task](https://taskfile.dev) and [uv](https://docs.astral.sh/uv/); uv fetches the pinned Python, ruff and coverage. Each step also runs alone:

- `task lint`: ruff with every rule on, preview rules included (`ruff.toml`). The only rules off clash with another rule or with unittest, each with its reason beside it.
- `task unit`: the tools' unit tests, `tools/tests/test_*.py`, then each skill's, `skills/<name>/tests/test_*.py`. A skill with a check script and no tests fails.
- `task coverage`: `tools/list_rules.py` and the skills' scripts covered by their unit tests, lines and branches, at least 80%. `tools/call_skill.py` has no unit tests here yet, so it is left out.

CI also runs `claude plugin validate --strict .`.

`task e2e` runs write-skill with the real `claude` on each made-up case in `skills/write-skill/tests/e2e/`: `write-standup` writes a skill from scratch, and `name-branch` revises an old one. The skills it writes land in `.e2e/`, to be read. It costs money, so neither `task validate` nor CI runs it.

## Install

```
claude plugin marketplace add bold-minds/skillz_botz
claude plugin install skillz@skillz
```
