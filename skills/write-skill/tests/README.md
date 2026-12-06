# write-skill tests

Tested like code: one check for each requirement of write-skill's Out and Act, each failing when that requirement breaks; every check is Python, so models only do the work being tested, never the grading. Each rule is checked once, at the lowest level that can see it. A test fails only on a wrong result. Time is reported, not graded; each model session has a timeout that only catches a hang. A slow suite is a reason to look, not a failed test.

| Level | Test | What it proves | Timeout (hangs only) |
|---|---|---|---|
| Unit | `test_check_skill.py` | `scripts/check-skill.py` catches each rule for a skill file, one row per rule | none; ms |
| Unit | `test_grade.py` | `grade.py` fails each requirement when, and only when, that requirement breaks, on fake trials | none; under a second |
| Integration | `cases/integration-new-skill` | a new skill's output on a frozen CSV gives each category's known total, largest first; the CSV's blank-category row comes back as a question with a pick | 180 s |
| E2E | `cases/e2e-revise-pr-skill` | the revised PR skill's output on a frozen built task is a file the next step opens, every claim the inputs can settle is true, and its check script catches a PR file missing its Branch or Title line | 360 s |
| E2E | `cases/e2e-revise-oversized-skill` | a frozen 1,648-word skill, its rules buried in role, backstory, don't-lists and a worked example, comes back under the word limit with the part another skill needs split off, and its output on a frozen CSV is, line for line, the files the next step reads; its check script catches a missing header and a `$` amount | 300 s |
| Chaos | `cases/chaos-brief-missing-when` | with an input short, nothing is written and the reply names what is missing | 60 s |

On every case that writes a skill, `grade.py` also checks: each written skill passes `check-skill.py` (shape, word limit, no graded test cases, no check-work); a revised skill keeps its name; write-skill ran the skill on the real case itself; from its tool calls in `reply.jsonl` (`transcript.py`), subagents' included, `check-skill.py` printed `FAILS: 0` on each skill after its last change (step 10) and each check script it wrote ran on the real case (step 11); and its reply says where the skill and output are, with each check's `FAILS:` line.

Each model case runs three trials at once. The `new` arm, write-skill as it is, runs every time. The `baseline` arm, write-skill frozen in `baseline/` with the three problems it was rewritten for, runs when the tests change (`both`): it must fail, or the suite can't catch a regression, and `run.sh` says so. Every case reads only frozen files from its own folder, models are pinned, sessions run with no user settings, plugins, hooks or MCP servers, and `grade.py` grades what the trial left and ran. A session has every tool, as a caller's agent does, inside a jail (`bwrap`) where only its trial folder can be written: before, an allowlist refused commands in 9 of 12 trials, check-skill runs among them, so the tests were judging the harness. Scripts a model wrote run in a read-only, offline sandbox.

```
./run.sh <results folder>                     # unit, then 3 trials of every case, new arm
./run.sh <results folder> 3 both              # new and the frozen baseline, when the tests change
./run.sh <results folder> 1 new chaos-brief-missing-when
```

Not covered by script: whether a written skill's steps read clearly and name sensible models. A person reads one e2e result per change; where they disagree with a grade, the grader is fixed.

Add a case for each new failure: `cases/<level>-<name>/` with `prompt.md`, `run.md`, `expect.json` (its `kind`, `timeout_s`, right answers, and any of `revise`, `split`, `question`, `mutants`), and its frozen `inputs/` and `case/`; then a row in `test_grade.py` for each new check.
