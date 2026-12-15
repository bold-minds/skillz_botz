# Prove the check

Write the unit tests of the check in `{out}/scripts`, so every rule in `{out}/rules.json` is proven to catch what it says. When the frontmatter of `{out}/SKILL.md` has `metadata` with `starts`, the skill only starts a workflow: stop here.

1. Read `{out}/rules.json`, `{out}/SKILL.md` and the part of the check above its marker.
2. When `{out}/tests` holds tests of a check, read them, to take over each case whose rule still stands, then delete them. Copy `{skill}/scripts/blank_tests.py` to `{out}/tests/test_check_<output>.py` with `cp`.
3. Fill in the tables above its marker, each where it stands, and leave all from the marker down as it is. It runs every `SUCCEEDS` case, and every `FAILS` case that gives no inputs, twice: as a reply and as the hook. It adds the replies of only `Missing:` itself. What passes and what breaks comes from a rule or `## Out`, never from what the check happens to do; only where a rule broke, and the order, come from the check.
   - `SUCCEEDS`: each other form of reply `## Out` allows, one of only questions among them, with the files it names. Where a rule has a limit, the last value that still passes.
   - `FAILS`: for every rule, a case for each way its wording can be broken. Where it has a limit, the first value past it; where a file must be readable, one that isn't text. Give a case inputs only when its rule reads them. Change one thing at a time, so most cases break one rule, and list every rule a case breaks.
   - `FAILS_BARE`: for a rule that a linter is there. Leave it empty when the check runs none.
   - Name each case in plain words for its one behavior, no two the same. Make up small values; copy nothing from a real case. A value several cases share is a constant above the tables.
4. Run the tests: `uv run --no-project --python 3.14 --with-requirements {out}/scripts/check_<output>.py python -B {out}/tests/test_check_<output>.py`.
5. For each test that fails, go by the rule's wording: when the check doesn't do what the rule says, fix the check, above its marker only; when the case expects what no rule says, fix the case. Never change a rule, or a right case, so a test passes. Run them again until they pass. When they fail only because the linter the check runs isn't installed here, change nothing and stop: the run then ends with the line that says what to install.
