# Changelog

## Unreleased: the rebuild

- Rebuilt from scratch on the `rebuild` branch; each skill comes back in its own pull request. The old skills, and the changes listed below, are on `main`, tagged `pre-rebuild`.
- `write-skill`: writes or revises a skill from its job and the owner's words. `tools/list_rules.py` lists each sentence, code block and table line, and each other file of the old skill, as a row; Claude rules each row teach, check or drop; `scripts/check_sort.py` fails a row with no ruling, a drop with no question, and a teach row whose noted line the new `SKILL.md` doesn't hold. `tools/call_skill.py` runs the steps from `skill.json`. Two made-up cases run it end to end with `task e2e`. The README lists what it doesn't do yet.
- Foundation: `task validate` runs ruff with every rule on (preview included, off only where two rules clash or unittest is the framework), each skill's unit tests (a skill with a check script and no tests fails), then coverage of the scripts at 80% or more. Python and ruff are pinned and fetched by uv. CI runs it on every pull request and every push to `main` and `rebuild`, beside `claude plugin validate --strict .`. The model-trial suites and their CI matrix are gone.

## Before the rebuild (tagged `pre-rebuild`)

- `capture-intent` and `check-evidence` retired: no skill in skillz or appz calls either.
- Tests: the baseline arm is gone (`tests/baseline/` in `settle-question` and `write-skill`, and `run.sh`'s `arm` argument). The frozen old skill failed trivially, so it proved nothing; a regression is caught by the graders' own unit tests on fake trials. `run.sh` now takes `<results folder> [trials] [case ...]`.
- `check-work` retired: its only caller was appz's old `build-app` chain, which appz is deleting, and it graded work with a model where this repo's skills are checked by Python.
- `write-skill`: a skill's unit tests run side by side and fast, nothing skipped or weakened for speed: an expensive fixture built once per module or class and copied for each test that changes it; a table's independent rows run at once, each asserted in its own `subTest` (in processes when the code under test swaps `sys.argv`, stdout, the working folder or the environment); no sleeps, a wait on the condition instead.
- Tests: the `grade.py` tables of `write-reference`, `write-skill` and `settle-question` run their rows side by side (`write-reference`'s 46 rows in processes, since `finish.py` swaps `sys.argv` and stdout), each row its own `subTest`. `write-reference`'s `test_grade.py` went from 20 s to under 3 s.
- CI: one job per skill's unit suite, found by itself, side by side, each with a timeout; Claude Code's npm downloads cached; a branch is checked through its pull request and `main` on push, and a newer run cancels an older one.
- `write-reference`: cheaper use runs. A rule task's with arm gets the task and the rules the served skill's `scripts/guides.sh` prints for the area, in the prompt (never the whole served skill, which a session walked step by step for a tiny task: about $0.14 over 16 to 18 turns against $0.05 to $0.09 without); the without arm gets the task alone; sessions run 6 at a time. "The script ran" is no longer checked per rule. A loading check, once for a served skill, replaces it: `scripts/use.sh --load <results> <skill> <area>` runs the whole served skill on the area's first rule task and on the control, and `use_results.py --load` passes when the guides script ran with the area for the first and not for the control. A rule is still cut only when both arms follow it in 3 or more tries.

- `write-reference`: a served skill loads its references by running a script, never by a "read" line (a model skipped the read line in 1 or 2 of 3 tries). The skill gets one `scripts/guides.sh` (from `templates/guides.sh`, shared by all its references; `scripts/guides.sh go svelte` prints those references) and one step at the work's start that runs it with the areas the task touches. `check-reference.py`'s `link` check now needs that step with the area and when, no read line left, one executable `scripts/guides.sh`, and runs it to see it print the reference. `use.sh` and `use_results.py` count "the script ran" (a Bash call running `guides.sh` with the area, from the transcript) where they counted "opened": required in every with-reference try of a rule task, absent in the control.
- `write-reference`: the link to a reference goes in the served skill's own steps (`## Act`), at the step before the work it is for, never only in `## In` (`check-reference.py`'s `link` check); `use.sh` can run only some tasks (`<task>[:<tries>]`), and a rule is cut only when both arms follow it in every one of 3 or more tries, fewer tries print `both followed in <n> of <n> tries; run 3 before cutting`.
- New skill `write-reference`: write or revise one reference file for a skill from the sources the caller names, with a checker, a decision page for rules the sources leave open, and tiny use tasks that prove each rule (`scripts/use.sh`).

## 1.0.0 — 2026-12-08 — own repository; capture-intent and check-evidence moved in from foundations

- Moved into its own repository, `bold-minds/skillz_botz`, which is its own marketplace. Install with `claude plugin marketplace add bold-minds/skillz_botz`, then `claude plugin install skillz@skillz`.
- `capture-intent` and `check-evidence` moved in from the retired `foundations` plugin, with their history.
- Skills: `write-skill`, `check-work`, `settle-question`, `capture-intent`, `check-evidence`.
- README: how the skills are tested, and an example.
- CI: `claude plugin validate --strict` and the unit tests run on every push to `main` and every pull request.
