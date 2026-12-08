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
