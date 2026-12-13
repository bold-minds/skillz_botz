# skillz

Skills for writing skills.

skillz is being rebuilt from scratch on the `rebuild` branch. The skills on `main` stay installable until the rebuild merges. After that they live only at the `pre-rebuild` tag. Each skill comes back in its own pull request into `rebuild`.

## How a skill is built here

- A skill's `SKILL.md` teaches how to do the work: the method, the judgment calls, which tool to use, and examples.
- A rule that a script or linter can decide from the output is a check, never a sentence in `SKILL.md`. Each check has a unit test, with a broken output for every rule that it must fail.
- Nothing grades how the agent worked: no transcript readers, no graders of model trials.

## Files

```
tools/                          scripts, no Claude judgment
  call_skill.py                 the runner: runs a skill's steps in order, from its skill.json
  list_rules.py                 lists every sentence of a skill's sources as a row to rule
  run_e2e.py                    runs a skill on its made-up cases and judges each output against its case.json
  tests/                        the tools' unit tests, with a fake claude
  config/
    skill.schema.json           the shape every skill.json must have
    run.json                    the runner's defaults: model, budget, permissions, the fix prompt
    sort.json                   the rulings file's name and fields, and the three places a rule goes
skills/
  write-skill/                  the skill that writes skills
    SKILL.md                    one step: run call_skill.py on write-skill, reply with what it prints
    skill.json                  its inputs (sources, out) and its five steps
    work-sort.md                Claude: rule each row teach, check or drop
    work-write.md               Claude: write the skill from the rulings
    rules.json                  check_sort's rules: id, rule, fix
    scripts/check_sort.py       the check: every row ruled, every ruling carried into the skill
    tests/test_check_sort.py    a good sort and skill pass; each rule fails a broken one with its id
    tests/e2e/
      new/                      from scratch: a made-up job and owner's words, no skill yet
      existing/                 revising: a made-up skill in the old shape, and the owner's changes to it
        inputs/                 what the skill is given
        case.json               the inputs to pass, and what the output must meet
Taskfile.yml                    task validate (lint, unit, coverage); task e2e SKILL=<name>
.github/workflows/checks.yml    task validate and the plugin's validation on every pull request
ruff.toml                       the Python lint: every rule on
.claude-plugin/                 the plugin and marketplace manifests
README.md, CHANGELOG.md, LICENSE, .gitignore
```

`task e2e SKILL=write-skill` runs every case side by side, each in a fresh `.e2e/<skill>/<case>/` holding a copy of its inputs, and writes `call.log` and `eval.txt` there. It costs a real Claude run per case, so it runs when the skill changes, not in `task validate`.

Every skill write-skill writes has the same shape: `SKILL.md`, `skill.json`, a `work-<what>.md` per Claude step, and, when it has checks, `rules.json`, `scripts/check_<output>.py` and `tests/test_check_<output>.py`. A revision keeps the skill's `tests/e2e/`.

## How write-skill runs

`/write-skill` with `sources`, a folder holding `job.md` and the owner's words in any other `.md` file, and `out`, the skill's folder:

1. **list_rules** writes `sources/rulings.json`: a row per sentence of the job and the owner's words, and, the first time, of the skill as it is in `out`.
2. **Claude, work-sort.md** rules each row: teach, check or drop, with why. Dropping the owner's words takes a question with a pick.
3. **check_sort sort** confirms every sentence has its row and every row its ruling. On a fail, Claude fixes what it names, up to twice.
4. **Claude, work-write.md** writes the skill in `out`, and names, on each row, the file and line that carry it.
5. **check_sort written** confirms each teach rule is a whole line of `SKILL.md` or a work file, each check rule is in `rules.json` and a check script that `skill.json` runs, and each check script has unit tests naming every rule. On a fail, Claude fixes, up to twice.

It prints a line per step, then the questions, then `call-skill: success` or the step it stopped at. Run again with more words in `sources`: rulings already made stay, new sentences get rows.

## Checks

`task validate` runs the same checks as CI. You need [Task](https://taskfile.dev) and [uv](https://docs.astral.sh/uv/); uv fetches the pinned Python, ruff and coverage. Each step also runs alone:

- `task lint`: ruff with every rule on, preview rules included (`ruff.toml`). The only rules off clash with another rule or with unittest, each with its reason beside it.
- `task unit`: the tools' unit tests, `tools/tests/test_*.py`, then each skill's, `skills/<name>/tests/test_*.py`. A skill with a check script and no tests fails. They run with no Claude: a check script gets a good output and a broken one per rule, the runner a fake `claude`.
- `task coverage`: the tools and the skills' scripts covered by their unit tests, lines and branches, at least 80%.

CI also runs `claude plugin validate --strict .`.

## Install

```
claude plugin marketplace add bold-minds/skillz_botz
claude plugin install skillz@skillz
```
