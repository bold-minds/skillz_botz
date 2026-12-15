# skillz

Skills for writing skills.

## How a skill is built here

- A skill's `SKILL.md` teaches how to do the work: the method, the judgment calls, which tool to use, and examples.
- A rule that a script or linter can decide from the output is a check, and never a sentence in `SKILL.md`, except what the check holds the output to: `## Out` states it once, so the output comes out right the first time, and no step repeats it. Each check has a unit test, with a broken output for every rule that it must fail.
- A skill makes one thing. An action that can't be undone, such as a push, a post or a merge, is a step of the workflow that calls the skill, after the skill's check passes.
- A skill verifies itself. Its frontmatter names its inputs, model and effort, and a `Stop` hook runs its check when Claude says it is finished, so a check that was skipped still runs: a broken reply goes back to be fixed, once. The skill is started by name, as `/<plugin>:<skill> <input>=<value> ...`.
- A skill replies in one of three ways: the output, `Missing:` lines for inputs it can't work without, or `Q<n>:` questions, each with a pick.

## write-skill

`/write-skill` writes a skill, or revises one. It needs [uv](https://docs.astral.sh/uv/), and takes two folders:

- `sources`: `job.md`, what the skill does and when it is used, and the owner's words about it in any other `.md` file. It sits outside the skill's folder.
- `out`: the skill's folder in its plugin, `<plugin>/skills/<name>`, where its hook finds its check. To revise a skill, give the folder that holds it. The skill is rewritten in place, even when the run then fails, so keep it in git.

`tools/call_skill.py` runs the steps of `skills/write-skill/skill.json` in order, printing each line as it happens. Scripts decide what is done; Claude does only the three judgment steps.

1. `tools/list_rules.py` lists every sentence of the sources and the old skill as a row.
2. Claude rules each row `teach`, `check` or `drop`; a dropped row, or a dropped action in a kept one, gets a question with a pick (`work-sort.md`). It also settles the skill's model and effort, and asks when no words give them.
3. `scripts/check_sort.py` fails a row with no ruling, a drop with no question, or no model and effort. Claude fixes what it prints.
4. Claude writes the skill by the rules in `references/skill.md`, what makes a good skill: `SKILL.md`, a reference file for each area of the work, and a check script with its `rules.json` (`work-write.md`). The script starts as a copy of `scripts/blank.py`, which already reads the reply and the hook and prints what breaks; Claude writes only what its rules decide.
5. `scripts/check_sort.py --written` holds the written skill to the rulings and to its shape. `skills/write-skill/rules.json` lists every rule it fails, with its fix. Claude fixes what it prints.
6. Claude writes the check's unit tests (`work-tests.md`): a copy of `scripts/blank_tests.py`, which already runs the check and its hook, filled in with replies that must pass and, for every rule, replies that must fail. Where a test shows the check doesn't do what its rule says, Claude fixes the check.
7. `scripts/check_tests.py` runs those tests, and fails a check with no tests, or with tests that fail, as they do when a rule has no case. Claude fixes what it prints. Then `scripts/check_sort.py --written` runs once more, since the check may have changed.

The run ends with the questions, then `call-skill: success` or the step it failed at. To overturn a ruling, change it in `sources/rulings.json`, or say so in the owner's words, and run again.

Each script's first lines say what it does and how to run it. The settings are in `tools/config/`: the runner's model, the shape of a `skill.json`, the old skill's folders the listing skips, and the abbreviations that don't end a sentence. write-skill's own `SKILL.md` is one step that calls the runner.

## Checks

`task validate` runs the same checks as CI. You need [Task](https://taskfile.dev) and [uv](https://docs.astral.sh/uv/); uv fetches the pinned Python, ruff and coverage. Each step also runs alone:

- `task lint`: ruff with every rule on, preview rules included (`ruff.toml`). The only rules off clash with another rule or with unittest, or cost more than they give, each with its reason beside it.
- `task unit`: the tools' unit tests, `tools/tests/test_*.py`, then each skill's, `skills/<name>/tests/test_*.py`. A skill with a check script and no tests fails.
- `task coverage`: the tools and the skills' scripts covered by their unit tests, lines and branches, at least 80%.

CI also runs `claude plugin validate --strict .`.

`task e2e` runs write-skill with the real `claude` on each made-up case in `skills/write-skill/tests/e2e/`: `write-standup` writes a skill from scratch, `name-branch` revises an old one that ends in a push, and `write-test` writes a skill with a reference file for one area. The skills it writes land in `.e2e/`, to be read. It costs money, so neither `task validate` nor CI runs it.

## Install

```
claude plugin marketplace add bold-minds/skillz_botz
claude plugin install skillz@skillz
```
