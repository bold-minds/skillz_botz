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

## December 8th, 2026: cheaper use runs (owner: "go")

Why: a with-reference session cost about $0.14 over 16 to 18 turns because it loaded the whole served skill and walked its steps for a tiny task; a without session $0.05 to $0.09.

Changed: a rule task's with arm gets the task and the rules the served skill's `scripts/guides.sh` prints for the area, in the prompt; the without arm the task alone; both the same opening words and tools, 6 sessions at a time (`xargs -P 6`). `use_results.py` no longer reads "the script ran" per rule. One loading check per served skill replaces it: `use.sh --load <results> <skill> <area>` runs the whole served skill on the area's first rule task and on the control (`load/<task>/try-1`), `use_results.py --load` passes when the transcript shows a Bash call running `guides.sh` with the area for the first and none for the control. CUT still needs 3 or more tries with both arms following. Contract, `SKILL.md`, README, CHANGELOG updated.

- Unit: 145 tests passing (23 s); `check-skill.py`: `FAILS: 0`. New rows, each proven to fail when its line breaks: the loading check (rule task ran no script, read the reference only, ran it for another area, the control ran it, a session missing for either, the script's printed lines and exit code), and `use.sh` with a fake jail and fake `claude` (with prompt holds exactly what `guides.sh` prints and no skill, without prompt the task alone in the same opening, own tries per task, `--load` two sessions with the whole skill and tasks left out, failing when the skill never runs the script, `-P 6`). The four per-rule "script ran" rows were replaced by one row proving it is not looked at.
- Measured on write-code's `astro` (appz `tests/RESULTS.md`): a session $0.046 to $0.089 over 3 to 7 turns; 24 rule sessions plus 2 loading sessions $1.5873.

## December 8th, 2026: a reference loads by script, not by a read line

Why: in the first use runs of write-code's `go.md`, the model skipped the step "read `references/go.md`" in 1 or 2 of 3 tries, even as a step in `## Act`. Anthropic's guidance: when something must happen every time, a script beats an instruction. Owner: "go".

Changed: the served skill gets one `scripts/guides.sh` (`templates/guides.sh`, shared by all its references; `scripts/guides.sh go svelte` prints those references in order, an unknown area prints nothing and exits 1 naming the areas, none exits 2) and one step that runs it with the areas the task touches. `check-reference.py`'s `link` check now fails on: no step running the script with the area; a read line alone; a step with no area; no when; the step only in `## In` or before the first section; a read line left beside it; no script; not executable; a script printing nothing for the area or another area's file; a second guides script. It runs the script, read-only, to see it print the reference. `use.sh` and `use_results.py` count "the script ran" (a Bash call running `guides.sh` with the area, from the transcript) where they counted "opened"; reading the reference or running the script for another area is not it. `grade.py` (the writing runs) checks `SKILL.md` changed by the guides step only, `scripts/guides.sh` the template's, executable and the skill's only one, and none written when nothing is. Contract, `SKILL.md`, README, CHANGELOG updated.

- Unit: 132 tests passing (about 23 s): `test_check_reference.py` 69 rows (15 on `link`, each proven to fail with its own row, and the script's own behavior), `test_use_results.py` 17, `test_grade.py` 35, `test_decisions.py` 11. `check-skill.py`: `FAILS: 0`.
- Not rerun: the writing cases (`run.sh`), whose `SKILL.md` and `grade.py` changed; no model has written a reference with the new step yet.
- Measured on a real reference: write-code's `go.md` (appz), use run `write-code-go-use-2026-12-08-v3`: the script ran in 9 of 9 with-reference tries and in 0 of 1 in the control (see appz's `tests/RESULTS.md` for the table). Cost $1.4152.

`2026-12-08-v3`, after the guides script replaced the read line, 1 try per case: 2 of 3 ($0.31). revise-go missed one fact, the grader's: the trial ran finish.py from inside `case/` and copied its `Files: skills/…` line as printed; the grader resolved relative paths only against the trial folder. It now tries the case folder too (a row that failed on the old grader). Regraded on the saved trial: FAILS: 0.
