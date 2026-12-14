# skillz

Skills for writing skills.

skillz is being rebuilt from scratch on the `rebuild` branch. The skills on `main` stay installable until the rebuild merges. After that they live only at the `pre-rebuild` tag. Each skill comes back in its own pull request into `rebuild`.

## How a skill is built here

- A skill's `SKILL.md` teaches how to do the work: the method, the judgment calls, which tool to use, and examples.
- A rule that a script or linter can decide from the output is a check, and never a sentence in `SKILL.md`, except what the check holds the output to: `## Out` states it once, so the output comes out right the first time, and no step repeats it. Each check has a unit test, with a broken output for every rule that it must fail.
- Nothing grades how the agent worked: no transcript readers, no graders of model trials.

## write-skill

`/write-skill` writes a skill, or revises one. It needs [uv](https://docs.astral.sh/uv/), and takes two folders:

- `sources`: `job.md`, what the skill does and when it is used, and the owner's words about it in any other `.md` file. It sits outside the skill's folder.
- `out`: the skill's folder. To revise a skill, give the folder that holds it. The skill is rewritten in place, even when the run then fails, so keep it in git.

`tools/call_skill.py` runs the steps of `skills/write-skill/skill.json` in order, printing each line as it happens. Scripts decide what is done; Claude does only the two judgment steps.

1. `tools/list_rules.py` lists the sources and the old skill in `sources/sentences.json`, a row each: every sentence of a `.md` file; every `#` heading and code block, as written; any other line of it that holds a letter or a digit, such as a table's; every other file of the old skill, by its name. A row listed on an earlier run keeps its id, and its ruling in `sources/rulings.json`. It stops when the skill's folder isn't named `action-object`, two lowercase words and a hyphen.
2. Claude rules each row that has no ruling yet: `teach`, `check` or `drop`. A dropped row gets a question with a pick. A taught row that is a rule of one area of the work, such as a language, names a reference file for it, `references/<area>.md` (`work-sort.md`).
3. `scripts/check_sort.py` fails each row that has no ruling, or was dropped with no question. Claude gets the failing lines and fixes them, up to twice. When it passes, it prints the questions.
4. Claude reads `references/skill.md`, the rules a written skill follows, then writes the new `SKILL.md` from the teach rows: a title, then its sections, In, Out, Think when there is something to ask, and Act, with Out stating what the check holds the output to; each reference file from the rows that name it and the check rows of its area, with a step in `SKILL.md` that prints it before the work it is for; and, for what a script can decide, a check script and its `rules.json`. It notes, for each teach row, the line that says it, and for each check row, the rule in `rules.json` that enforces it (`work-write.md`).
5. `scripts/check_sort.py --written` runs step 3's check again. It fails each teach row whose line isn't in `SKILL.md` or in the reference its ruling names, each reference `SKILL.md` doesn't name, and each check row whose rule `rules.json` doesn't hold. It also fails a `SKILL.md` whose name isn't its folder's name, that has no description, whose headings aren't a title then those sections, each once, in order, or whose Think section holds no question, or a line that isn't one. Claude fixes those the same way.

The run ends with the questions, then `call-skill: success` or the step it failed at. To overturn a ruling, change it in `sources/rulings.json`, or say so in the owner's words, and run again.

| File | What it does |
|---|---|
| `skills/write-skill/SKILL.md` | One step: run `call_skill.py` on the skill, then reply with what it prints. |
| `skills/write-skill/skill.json` | The skill's inputs and its steps in order. |
| `skills/write-skill/work-sort.md` | Claude's instructions for ruling each row. |
| `skills/write-skill/work-write.md` | Claude's instructions for writing the new `SKILL.md`, its reference files and its check script. |
| `skills/write-skill/references/skill.md` | The rules a written skill follows: what makes a good skill. Claude reads it before it writes one. write-skill's own `SKILL.md` is one step that calls the runner, so it doesn't have this shape. |
| `skills/write-skill/scripts/check_sort.py`, `rules.json` | The check, and each rule's wording and fix. |
| `tools/list_rules.py`, `tools/config/sort.json` | The listing, which reads markdown with [markdown-it-py](https://github.com/executablebooks/markdown-it-py), as the check does, and its settings: the old skill's folders it skips, and the abbreviations that don't end a sentence. |
| `tools/call_skill.py`, `tools/config/skill.schema.json`, `tools/config/run.json` | The runner, the shape of a `skill.json`, and the runner's defaults: the model, and a script's time limit. |

What it doesn't do yet:

- The check confirms each check row names a rule in `rules.json`. Nothing runs the written check script, or tests it.
- A row gets one ruling, even when it holds several rules.
- An old file that isn't `.md`, such as a check script, is one row. What it holds carries over by Claude's reading of it, not rule by rule.
- It writes a `SKILL.md`, its reference files, a check script and a `rules.json`. A reference gets an example only when the sources give one. It can't write a skill that has its own `skill.json` steps, so it can't revise itself.
- It doesn't run the new skill on a real case, write unit tests for the check script it writes, or load `skill-creator`.
- A revise rewrites `SKILL.md` and the reference files, so on the next run their lines are new rows, to rule again.

## Checks

`task validate` runs the same checks as CI. You need [Task](https://taskfile.dev) and [uv](https://docs.astral.sh/uv/); uv fetches the pinned Python, ruff and coverage. Each step also runs alone:

- `task lint`: ruff with every rule on, preview rules included (`ruff.toml`). The only rules off clash with another rule or with unittest, each with its reason beside it.
- `task unit`: the tools' unit tests, `tools/tests/test_*.py`, then each skill's, `skills/<name>/tests/test_*.py`. A skill with a check script and no tests fails.
- `task coverage`: the tools and the skills' scripts covered by their unit tests, lines and branches, at least 80%.

CI also runs `claude plugin validate --strict .`.

`task e2e` runs write-skill with the real `claude` on each made-up case in `skills/write-skill/tests/e2e/`: `write-standup` writes a skill from scratch, `name-branch` revises an old one, and `write-test` writes a skill with a reference file for one area. The skills it writes land in `.e2e/`, to be read. It costs money, so neither `task validate` nor CI runs it.

## Install

```
claude plugin marketplace add bold-minds/skillz_botz
claude plugin install skillz@skillz
```
