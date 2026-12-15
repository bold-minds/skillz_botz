# skillz

Skills for writing skills.

## How a skill is built here

- A skill's `SKILL.md` teaches how to do the work: the method, the judgment calls, which tool to use, and examples.
- A rule that a script or linter can decide from the output is a check, and never a sentence in `SKILL.md`, except what the check holds the output to: `## Out` states it once, so the output comes out right the first time, and no step repeats it. Each check has a unit test, with a broken output for every rule that it must fail.

## write-skill

`/write-skill` writes a skill, or revises one. It needs [uv](https://docs.astral.sh/uv/), and takes two folders:

- `sources`: `job.md`, what the skill does and when it is used, and the owner's words about it in any other `.md` file. It sits outside the skill's folder.
- `out`: the skill's folder. To revise a skill, give the folder that holds it. The skill is rewritten in place, even when the run then fails, so keep it in git.

`tools/call_skill.py` runs the steps of `skills/write-skill/skill.json` in order, printing each line as it happens. Scripts decide what is done; Claude does only the two judgment steps.

1. `tools/list_rules.py` lists every sentence of the sources and the old skill as a row.
2. Claude rules each row `teach`, `check` or `drop`; a dropped row gets a question with a pick (`work-sort.md`).
3. `scripts/check_sort.py` fails a row with no ruling, or a drop with no question. Claude fixes what it prints.
4. Claude writes the skill by the rules in `references/skill.md`, what makes a good skill: `SKILL.md`, a reference file for each area of the work, and a check script with its `rules.json` (`work-write.md`).
5. `scripts/check_sort.py --written` holds the written skill to the rulings and to its shape. `skills/write-skill/rules.json` lists every rule it fails, with its fix. Claude fixes what it prints.

The run ends with the questions, then `call-skill: success` or the step it failed at. To overturn a ruling, change it in `sources/rulings.json`, or say so in the owner's words, and run again.

Each script's first lines say what it does and how to run it. The settings are in `tools/config/`: the runner's model, the shape of a `skill.json`, the old skill's folders the listing skips, and the abbreviations that don't end a sentence. write-skill's own `SKILL.md` is one step that calls the runner.

## run-skill

`run-skill` is the runner for a workflow, a chain of skills. It runs one skill as one step, in a fresh Claude session, and says whether the step is done:

```
run-skill <plugin folder> <skill> --reply <file> [<input>=<value> ...]
```

- The skill's frontmatter names its inputs (`arguments`), its `model` and its `effort`. A wrong or missing input stops the step before any session starts.
- The session may do what your own Claude Code settings allow. Nobody is there to ask, so anything they would ask about is refused.
- The skill's check, its one `scripts/check_*.py`, gets the reply file and the inputs. A failure goes back to the same session to fix.
- A reply of only `Q<n>: <question>` lines stops the step for the owner. The last lines say where the answer goes; the next run hands it to the session that asked.
- The step's state sits beside the reply file. Running the same command again goes on from there, after a crash too. A finished step isn't run again until what it was given changes.

The last line and the exit code give the result: `success`, `failed`, `broke`, `missing` or `waiting`. A workflow in any plugin calls it by name, since the plugin puts it on the path in Claude Code. `tools/run_skill.py` starts with the details.

## Checks

`task validate` runs the same checks as CI. You need [Task](https://taskfile.dev) and [uv](https://docs.astral.sh/uv/); uv fetches the pinned Python, ruff and coverage. Each step also runs alone:

- `task lint`: ruff with every rule on, preview rules included (`ruff.toml`). The only rules off clash with another rule or with unittest, or cost more than they give, each with its reason beside it.
- `task unit`: the tools' unit tests, `tools/tests/test_*.py`, then each skill's, `skills/<name>/tests/test_*.py`. A skill with a check script and no tests fails.
- `task coverage`: the tools and the skills' scripts covered by their unit tests, lines and branches, at least 80%.

CI also runs `claude plugin validate --strict .`.

`task e2e` runs write-skill with the real `claude` on each made-up case in `skills/write-skill/tests/e2e/`: `write-standup` writes a skill from scratch, `name-branch` revises an old one, and `write-test` writes a skill with a reference file for one area. The skills it writes land in `.e2e/`, to be read. It costs money, so neither `task validate` nor CI runs it.

## Install

```
claude plugin marketplace add bold-minds/skillz_botz
claude plugin install skillz@skillz
```
