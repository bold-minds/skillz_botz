# skillz

How to write skills and run them well, plus the two skills that bracket any piece of work.

## Skills

- `write-skill` - write, revise, split or review a skill as a function, inputs in and output back to its caller, using `skill-creator` plus its own rules for skills.
- `write-reference` - write or revise one reference file for a skill: rules taken only from the sources the caller names, each with a good and a bad example and its source, loaded by a step of the skill that runs its `scripts/guides.sh` for the area (a script runs every time, a "read" line gets skipped), plus tiny tasks that prove each rule is worth keeping (a rule is cut only after 3 tries).
- `check-work` - check work against the skill or skills it followed, from a fresh subagent, and fix every miss before the work is handed on.
- `settle-question` - decide whether to settle a question yourself or return it to the caller with a pick.
- `capture-intent` - before work starts: what is being asked, every element of it, and how each will be met.
- `check-evidence` - before calling anything done: trace the work back to the request and check it, not just say it.

`write-skill` also needs Anthropic's `skill-creator` skill, installed separately.

## Tested like code

A skill's rules are checked by Python, never by a model grading a model.

- `scripts/check-*.py` checks the shape of what a skill writes and prints each FAIL, then `FAILS: <n>`. `write-skill` has `check-skill.py`; `settle-question` has `check-result.py`.
- `tests/grade.py` grades saved model trials: one check per requirement of the skill's Out and Act, each failing only when that requirement breaks.
- `tests/baseline/` holds a frozen copy of the old skill. When the tests change, it runs too and must fail, or the suite could not catch a regression.
- Unit tests prove the checkers and the grader on fake trials. No model, no cost:

  ```
  python3 -m unittest discover -s skills/write-skill/tests
  python3 -m unittest discover -s skills/settle-question/tests
  python3 -m unittest discover -s skills/write-reference/tests
  ```

- Model trials run through `tests/run.sh`, pinned models, every session jailed to its trial folder. They cost money, so they run on a change, not in CI. Each run's results and cost are in `tests/RESULTS.md`.

| Skill | Unit tests | Model trials |
|---|---|---|
| `write-skill` | yes | yes, graded by `grade.py` |
| `settle-question` | yes | yes, graded by `grade.py` |
| `write-reference` | yes | writing runs graded by `grade.py`; use runs (`scripts/use.sh`) prove each rule of a reference it writes |
| `check-work` | none | eval cases in `evals/` (the `claude plugin eval` format), graded by a model |
| `capture-intent` | none yet | none yet |
| `check-evidence` | none yet | none yet |

CI runs `claude plugin validate --strict .` and every skill's unit suite, each in its own job side by side, on every push to `main` and every pull request; a newer run cancels an older one on the same branch.

## Example

Ask for a skill and give it a real case:

```
Use write-skill. The skill: total a CSV of expenses by category, one line per
category with its total, largest first. Real case: expenses.csv. Output to out/.
```

What comes back, illustrative:

```
Skill: skills/total-expenses/SKILL.md
Check: skills/total-expenses/scripts/check-totals.py
Output: out/totals.md
check-skill.py: FAILS: 0
check-totals.py on out/: FAILS: 0
Question: row 14 has no category. Pick: "uncategorised".
```

The skill has `## In`, `## Out`, `## Think` and `## Act`; it was run on the real case before it came back, and both checks ran on the final files.

## Install

```
claude plugin marketplace add bold-minds/skillz_botz
claude plugin install skillz@skillz
```
