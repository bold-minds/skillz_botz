# write-reference test results

## December 8th, 2026: built to the owner's contract (unit only, no model trial run yet)

write-reference built to `contract.md`, approved the same day, following `write-skill` and modelled on the rebuilt appz skills' tests (contract, fixed lines printed by one `finish.py`, one check per contract line each with a failing row, a grader of saved trials, jailed pinned-model trials with the cost summed). No `run.sh` trial and no `use.sh` run has been made, as asked: nothing here is measured against a model.

- `check-skill.py`: `FAILS: 0`; `claude plugin validate --strict .`: passed.
- Unit: `test_check_reference.py` 55 rows, `test_grade.py` 28, `test_decisions.py` 11, `test_use_results.py` 10: 104 tests, about 17 s, all passing (the rows that run the use tasks' graders, including the sandbox, take most of it).
- The Go fixture's use tasks are proven by script, without a model: each grader passes its `good/` output and fails its `bad/` output and the untouched `files/`.

### Cost estimates, one try per case, not measured

From the shape of each session (calls, context size) at assumed list prices for a Sonnet-class model: $3 per million uncached input tokens, $3.75 cache writes, $0.30 cache reads, $15 output. A session can't pass `BUDGET` (default $0.50): `--max-budget-usd` stops it.

| Run | Sessions | Estimate |
|---|---|---|
| One writing run, `write-go` (reads 2 sources and a config; writes 3 rules, 4 use tasks of about 5 files each, a decisions file; about 25 calls, about 25k tokens of context at the end) | 1 | about $0.30 to $0.45 |
| `revise-go` (reads the reference and its tasks, edits 2 rules, adds a use task; about 15 calls) | 1 | about $0.20 to $0.30 |
| `chaos-no-source` (reads the skill, finds the input short, returns two lines; about 5 calls) | 1 | about $0.03 to $0.06 |
| All three cases at 1 try | 3 | about $0.55 to $0.80 |
| One use run of a reference with 3 rule tasks and a control, 1 try per arm (each task is 6 to 9 calls on a few thousand tokens: about $0.03 without the reference, $0.05 with it) | 8 | about $0.25 to $0.35 |
| One task, both arms, 1 try | 2 | about $0.08 |

`run.sh` sums the real cost from each session's result event; `use_results.py` prints `Cost:` the same way. After the first real runs, replace these estimates with the sums.

## December 8th, 2026: first trials, fixes, rerun, first use run

Runs: `write-reference-2026-12-08-v1` (3 cases, 1 try), `-v2` (the two failing cases, 1 try), `write-reference-use-2026-12-08-v1` (the Go fixture, 1 try per arm).

| Case, v1 | Failed | Cause | Fix | After |
|---|---|---|---|---|
| chaos-no-source | none | | | pass |
| write-go | `SKILL.md changed by the link line only` | skill unclear: the model rewrote step 2 of the served `SKILL.md` to hold the link instead of adding a line | SKILL.md step 5: one new line, every other line as it is; contract says the same | v2 pass |
| write-go | the reply's `Files:` lines (two checks) | grader wrong: finish.py was run from the trial folder and printed `case/skills/...`; the grader compared with the absolute path | `grade.py norm()` resolves a `Files:` path relative to the trial folder; rows: relative passes, another file fails | regraded: pass |
| write-go | `a rule holds 'name of the function'` | grader wrong: the rule said "the name of the wrapping function", the same rule | pattern `name of the (\w+ )?function`; rows: the wrapping wording passes, a rule without it still fails | regraded: pass |
| revise-go | `check-reference changes`, `prints no FAIL`, the reply's lines (two) | skill unclear: the model ran finish.py with only `notes.md`, not `calls.md`, so a call (`Q1: pick`) was never a note to it; the grader's finish.py then failed on the unquoted call and `Ready: no` | SKILL.md `## In`: calls are notes, every notes file to `--notes`; step 7: changes.md quotes each call whole; contract and README say the same; row: a changes.md that skips the call fails | v2 pass |
| revise-go | `Q1 answered on December 9th, 2026` | skill unclear: the model wrote `2026-12-09` for `decisions.py apply` | SKILL.md step 7: the date as the caller gave it | v2 pass |

Regrade of the v1 trials with the fixed grader: write-go left 1 fail (the SKILL.md rewrite, a real miss), revise-go 5 (all real). v2 (the reworded skill): both `FAILS: 0`.

Use run on `tests/fixtures/go/write-go` (the use.sh folder argument is the served skill, not `fixtures/go`):

| Task | with | without | opened | Verdict |
|---|---|---|---|---|
| 1 R1 | 1/1 follow | 0/1 | 1/1 | PASS |
| 2 R2 | 1/1 | 0/1 | 1/1 | PASS |
| 3 R3 | 1/1 | 0/1 | 1/1 | PASS |
| 4 control | 1/1 | 1/1 | 0/1 | PASS |

No rule `CUT`; `FAILS: 0`. Cost: v2 $0.2672, use run $0.3411, new total $0.6083 (v1 trials $0.34 for the two failing cases, earlier).
