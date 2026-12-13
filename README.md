# skillz

One skill for writing skills, and the tools that check and run them.

- **What needs Claude's judgment is a skill.** There is one: `write-skill`.
- **What a script can decide is a tool.** The tools lint a skill, test it, and run its steps in order.
- **Settings live in JSON; logic lives in Python.** What changes per skill, or per the owner's taste, is a JSON file. How it is applied is a script.

skillz is being rebuilt from scratch on the `rebuild` branch, one pull request at a time, each part before what depends on it: the workflow runner (it defines what a skill is), the linter, the test runner, the generators, then `write-skill`. The rebuilt repo starts with fresh history. Parts not built yet are marked *(coming)*.

## Every file and what it is for

```
skillz_botz/
├── skills/
│   └── write-skill/                     (coming) the one skill: Claude writes or revises a skill
│       ├── SKILL.md                     one step: run tools/call_skill.py write-skill and reply with what it prints
│       ├── skill.json                   its inputs, and its steps in order: scripts and Claude steps, and what follows each script's success or fail
│       ├── work-sort.md                 judgment for one Claude step: decide where each rule goes
│       ├── work-write.md                judgment for one Claude step: write the teaching text and each check's logic
│       ├── work-review.md               judgment for one Claude step: a fresh reviewer's questions
│       ├── rules.json                   its check's rules: id, rule, fix
│       ├── scripts/check_sort.py        its check: every source sentence placed, the work files match the skill rows,
│       │                                the sort and the review well formed
│       ├── references/                  the forms Claude follows: the sort, checks, reference files
│       └── tests/
│           ├── test_check_sort.py       a good output and one broken output per rule, built in code
│           └── cases/<case>/            a sample case: prompt.md and the input files it names
├── tools/
│   ├── lint_skill.py                    the linter: reads one skill folder, runs nothing, prints FAIL lines
│   ├── run_skill.py                     (coming) the test runner: a skill's unit tests, then its sample case
│   ├── call_skill.py                    the workflow runner: runs any skill's steps in order, from its skill.json
│   ├── list_rules.py                    (coming) splits the sources into sentences, one sort row each
│   ├── new_skill.py                     (coming) writes a skill's skeleton from the sort
│   ├── config/
│   │   ├── lint.json                    the linter's rules and settings: sections, shouted words, limits, folder names
│   │   ├── run.json                     the runner's defaults: model, budget, permissions, allowed tools, the fix prompt
│   │   ├── sort.json                    (coming) the sort's columns, its six destinations, the source id prefixes
│   │   └── skill.schema.json            the shape every skill.json must have; call_skill.py checks it before running
│   └── tests/
│       └── test_lint_skill.py           the linter's tests: a good skill, and one broken copy per rule
├── Taskfile.yml                         task validate (everything CI runs); task check-skill SKILL=<name> (coming)
├── .github/workflows/checks.yml         CI: task validate on the skills a pull request changes, and plugin validation
├── .claude-plugin/                      plugin.json and marketplace.json, so Claude Code can install skillz
├── ruff.toml                            the Python linter: every rule on
├── CHANGELOG.md
├── LICENSE
└── .gitignore
```

## Every skill has the same shape

In skillz or in any repo that uses it, such as appz. `lint_skill.py` still checks the older shape, where SKILL.md holds `## In`, `## Out`, `## Think` and `## Act` and ends `## Out` with a `Done:` line (rules L3 and L4). Those two rules move to this shape before the linter merges.

| File | What it is |
|---|---|
| `SKILL.md` | The entry point Claude Code loads: one step that runs `tools/call_skill.py <skill folder> <input>=<path> …` and replies with what it prints. |
| `skill.json` | The workflow: the inputs it needs, and its steps in order. |
| `work*.md` | The judgment for each Claude step. Only the Claude that the runner starts reads it. |
| `rules.json` | The check's rules: `{"C1": {"rule": "…", "fix": "…"}}`. |
| `scripts/check_<output>.py` | The check. With `--inputs`, it prints a `Missing:` line per short input. On the output, it prints `FAIL C<n>: <what>. Fix: <how>` per break, then `FAILS: <n>`. |
| `tests/test_check_<output>.py` | One good output, and one broken output per rule, each failing with its own rule only. |
| `tests/cases/<case>/` | A sample case: the request a caller would make (`prompt.md`), and its input files. |

## skill.json: the workflow

For example, appz's `write-requirements`:

```json
{
  "inputs": [
    {"name": "design", "must": "said.md, round-<N>/board.md, and decisions.md with nothing open"},
    {"name": "output", "must": "a folder to write the requirements in"}
  ],
  "steps": [
    {"type": "script", "cmd": "{skill}/scripts/check_requirements.py --inputs {design}"},
    {"type": "claude", "cmd": "work.md", "model": "sonnet", "effort": "medium", "budget_usd": 5},
    {
      "type": "script",
      "cmd": "{skill}/scripts/check_requirements.py {output} {design}",
      "status": [
        {"type": "fail", "action": "claude", "cmd": "work.md", "retry": 3}
      ]
    }
  ]
}
```

There are two kinds of step:
- **`script`:** runs a command. Exit 0 is `success`; anything else is `fail`.
- **`claude`:** a fresh Claude session, headless, given one `work*.md`.

A script step can have `status` entries saying what to do on `success` or `fail`: run a `script` or a `claude` step (`action`, `cmd`).
- **With `retry`:** the script runs again after the action, up to that many times. A `claude` action on `fail` gets the script's FAIL lines.
- **With no `status` entry:** `success` goes on to the next step, and `fail` stops the run and prints the script's lines.
- **A fail action without `retry`** runs once, then the run stops. Beside an entry with `retry`, it acts on the first fail only.
- **`retry` is for fail only;** the schema refuses it on a success entry.

A `claude` action on a work file a step already ran continues that same session, so Claude fixes its own work with what it already knows. On fail it gets the script's lines, or `(no output)`.

A `cmd` can name `{skill}`, the skill's folder, and `{<input>}` for each input; each placeholder must stand as its own word, not inside the cmd's own quotes. A work file's other `{words}` are left as written. Steps run in the folder the runner is started from.

Before any step runs, the runner stops at step 0 on a skill.json the schema refuses, an input named twice or not given, a placeholder that isn't an input, a cmd that doesn't split into words, or a work file that isn't there.

Any `Q<n>: <question> Pick: <pick>` line in Claude's replies is printed at the end of the run, for the owner.

## How the files flow

### Using any skill, for example write-requirements

```
owner:  /write-requirements <design folder>
  SKILL.md          → tools/call_skill.py <its folder> design=<design folder> output=<folder>
  call_skill.py     → reads skill.json, checks it against config/skill.schema.json, reads config/run.json
    script          → check_requirements.py --inputs     fail: prints the Missing lines and stops
    claude          → claude -p with work.md             writes requirements.md and decisions.md
    script          → check_requirements.py              fail: the same Claude session gets the FAIL lines,
                                                         then the check again, up to 3 times
  call_skill.py     → prints a line per step, any questions with picks, then call-skill: success or fail
```

The steps are run by a script, so Claude can't skip the checks or report done before they pass.

### Writing or revising a skill with write-skill

```
owner:  /write-skill <job> <said.md> [the old skill's folder]
  call_skill.py reads write-skill/skill.json:
    script  check_sort.py --inputs        the sources exist; fail stops the run
    script  tools/list_rules.py           sources.md, and one sort.md row per sentence of the sources
    claude  work-sort.md                  fills the sort: where each rule goes
    script  tools/new_skill.py            the skill's skeleton from the sort
    claude  work-write.md                 the teaching text and each check's logic
    script  check_sort.py                 every source sentence placed; the work files hold exactly the skill rows
                                          fail: claude work-write.md with the FAIL lines, then again, up to 3 times
    script  task check-skill              tools/lint_skill.py, then tools/run_skill.py; fail: same as above
    claude  work-review.md                a fresh, read-only reviewer writes review.md
    script  check_sort.py, check-skill    again, after the fixes
  prints    the lines for the pull request's "How to check", and at most three questions with picks
```

`sources.md`, `sort.md`, `review.md` and the sample-case results go to a notes folder outside the repo and are never committed.

### Checking a change

```
task validate                 what CI runs
  task lint                   ruff on every Python file
  task skills                 tools/lint_skill.py on each skill
  task unit                   the tools' unit tests, then each skill's
  task coverage               the tools' and skills' scripts covered by their tests, at least 80%
```

## What lives in JSON, and what in Python

| JSON: what changes per skill or per taste | Python: how it is applied |
|---|---|
| A skill's inputs, steps, model, effort, budget and fix rounds (`skill.json`) | Running the steps in order (`call_skill.py`) |
| A check's rule ids, wording and fixes (`rules.json`) | Deciding whether each rule holds (`check_*.py`) |
| The linter's rules, sections, shouted words, limits and folder names (`config/lint.json`) | Reading a skill folder and applying them (`lint_skill.py`) |
| The runner's model, budget, permissions, allowed tools and fix prompt (`config/run.json`) | Starting and resuming Claude (`call_skill.py`) |
| The shape of every skill.json (`config/skill.schema.json`) | Checking a skill.json against it (`call_skill.py`, with jsonschema) |
| The sort's columns and destinations (`config/sort.json`) | Splitting sentences and matching rows (`list_rules.py`, `check_sort.py`) |

## Checks

`task validate` runs the same checks as CI. You need [Task](https://taskfile.dev) and [uv](https://docs.astral.sh/uv/); uv fetches the pinned Python, ruff and coverage. Each step also runs alone: `task lint`, `task skills`, `task unit`, `task coverage`.

- `SKILLS` picks the skills: every skill by default, or `task validate SKILLS="write-skill"`.
- A pull request checks only the skills it changes.
- A change outside `skills/`, the tools included, checks every skill.
- A change to only `README.md` or `CHANGELOG.md` checks none.
- CI also runs `claude plugin validate --strict .`.

Scripts run on the pinned Python through uv and run as `<path>/script.py`. One with no dependencies starts with `#!/usr/bin/env -S uv run --no-project --python 3.14 python`. One with dependencies, such as `call_skill.py` with jsonschema, starts with `#!/usr/bin/env -S uv run --script` and pins them in its `# /// script` block; the Taskfile's `JSONSCHEMA_VERSION` matches, for the tools' tests.

## Install

```
claude plugin marketplace add bold-minds/skillz_botz
claude plugin install skillz@skillz
```
