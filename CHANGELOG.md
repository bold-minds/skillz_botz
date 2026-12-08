# Changelog

## Unreleased

- New skill `write-reference`: write or revise one reference file for a skill from the sources the caller names, with a checker, a decision page for rules the sources leave open, and tiny use tasks that prove each rule (`scripts/use.sh`).

## 1.0.0 — 2026-12-08 — own repository; capture-intent and check-evidence moved in from foundations

- Moved into its own repository, `bold-minds/skillz_botz`, which is its own marketplace. Install with `claude plugin marketplace add bold-minds/skillz_botz`, then `claude plugin install skillz@skillz`.
- `capture-intent` and `check-evidence` moved in from the retired `foundations` plugin, with their history.
- Skills: `write-skill`, `check-work`, `settle-question`, `capture-intent`, `check-evidence`.
- README: how the skills are tested, and an example.
- CI: `claude plugin validate --strict` and the unit tests run on every push to `main` and every pull request.
