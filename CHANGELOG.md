# Changelog

## Unreleased

- `write-reference`: a served skill loads its references by running a script, never by a "read" line (a model skipped the read line in 1 or 2 of 3 tries). The skill gets one `scripts/guides.sh` (from `templates/guides.sh`, shared by all its references; `scripts/guides.sh go svelte` prints those references) and one step at the work's start that runs it with the areas the task touches. `check-reference.py`'s `link` check now needs that step with the area and when, no read line left, one executable `scripts/guides.sh`, and runs it to see it print the reference. `use.sh` and `use_results.py` count "the script ran" (a Bash call running `guides.sh` with the area, from the transcript) where they counted "opened": required in every with-reference try of a rule task, absent in the control.
- `write-reference`: the link to a reference goes in the served skill's own steps (`## Act`), at the step before the work it is for, never only in `## In` (`check-reference.py`'s `link` check); `use.sh` can run only some tasks (`<task>[:<tries>]`), and a rule is cut only when both arms follow it in every one of 3 or more tries, fewer tries print `both followed in <n> of <n> tries; run 3 before cutting`.
- New skill `write-reference`: write or revise one reference file for a skill from the sources the caller names, with a checker, a decision page for rules the sources leave open, and tiny use tasks that prove each rule (`scripts/use.sh`).

## 1.0.0 — 2026-12-08 — own repository; capture-intent and check-evidence moved in from foundations

- Moved into its own repository, `bold-minds/skillz_botz`, which is its own marketplace. Install with `claude plugin marketplace add bold-minds/skillz_botz`, then `claude plugin install skillz@skillz`.
- `capture-intent` and `check-evidence` moved in from the retired `foundations` plugin, with their history.
- Skills: `write-skill`, `check-work`, `settle-question`, `capture-intent`, `check-evidence`.
- README: how the skills are tested, and an example.
- CI: `claude plugin validate --strict` and the unit tests run on every push to `main` and every pull request.
