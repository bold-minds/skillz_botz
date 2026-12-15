# Prove the check

Write the unit tests of the check in `{out}/scripts`, so every rule in `{out}/rules.json` is proven to catch what it says. When `{out}/scripts` holds no `check_*.py`, the skill only starts a workflow: stop here.

1. Read `{out}/rules.json`, `{out}/SKILL.md` and the part of the check above its marker.
2. Copy `{skill}/scripts/blank_tests.py` to `{out}/tests/test_check_<output>.py` with `cp`, in place of any that is there. Delete any other test of a check that is gone.
3. Fill in its two tables, and leave all from its marker down as it is: it runs each case as a reply and as the hook. Take each case from what a rule or `## Out` says, never from what the check happens to do:
   - `SUCCEEDS`: each form of reply `## Out` allows, one of only `Missing:` lines and one of only questions among them, with the files each names. Where a rule has a limit, the last value that still passes.
   - `FAILS`: for every rule, a case for each way its wording can be broken. Where it has a limit, the first value past it. Give a case inputs only when its rule needs them. List every rule the case breaks; change one thing at a time, so most break one.
   - Name a case in plain words for its one behavior. Make up small values; copy nothing from a real case. A value several cases share is a constant above the tables.
4. Run the tests: `uv run --no-project --python 3.14 --with-requirements {out}/scripts/check_<output>.py python -B -m unittest discover -s {out}/tests`.
5. For each test that fails, go by the rule's wording: when the check doesn't do what the rule says, fix the check, above its marker only; when the case expects what no rule says, fix the case. Never change a rule, or a right case, so a test passes. Run them again until they pass.
6. Reply with a line for each fix, `Fixed the check: <what>` or `Fixed the case: <what>`, or `Nothing to fix`.
