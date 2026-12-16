# Prove the check

Write the unit tests of the check in `{out}/scripts`, so every rule in `{out}/rules.json` is proven to catch what it says. When the frontmatter of `{out}/SKILL.md` has `metadata` with `starts`, the skill only starts a workflow: stop here.

1. Read `{out}/rules.json`, `{out}/SKILL.md` and the check. When `{out}/tests` holds the check's tests already, read them too, and in the steps below change only the cases of a rule that is new, changed or gone.
2. Write `{out}/tests/test_check_<output>.py`. It holds only the cases; the library the check runs on, `skill_check`, runs them; its source is `{skill}/../../skill_check/src/skill_check/testing.py`. It has this form, and the check's copyright line, when it has one:

   ```python
   """The replies check_<output>.py must pass, and those it must fail."""

   from typing import ClassVar

   from skill_check import testing
   from skill_check.testing import Case


   class TestCheck(testing.CheckTests):
       """Each reply, run on the check."""

       SUCCEEDS: ClassVar = {"<name>": Case("<reply>")}
       FAILS: ClassVar = {"<name>": Case("<reply>", breaks=[("<rule's id>", "<where>")])}
   ```

   - A `Case` takes the reply, then what it needs of: `inputs={"<input>": "<value>"}`; `files={"<path>": "<text>"}`; `breaks`, every rule the reply breaks, in the order the check finds them; `env={"PATH": ""}`, for a rule that a linter is there. In every text, `<root>` is the folder the case's files are in; in a file, `"\udcff"` is a byte that isn't text.
   - What passes and what breaks comes from a rule or `## Out`, never from what the check happens to do. Only `<where>`, and the order, come from the check.
   - `SUCCEEDS`: each form of reply `## Out` allows, one of only `Q<n>: <question> Pick: <pick>` lines among them, with the files it names. Where a rule has a limit, the last value that still passes. A reply of only `Missing: <input>: a value` is tested already, for each input, as `only that <input> is missing`; give a case of that name when a rule asks more of the line.
   - `FAILS`: for every rule, a case for each way its wording can be broken. Where it has a limit, the first value past it; where a file must be readable, one that isn't text. Change one thing at a time, so most cases break one rule.
   - Every passing case also runs as the hook, and so does each broken one with no inputs. Give a case inputs only when its rule reads them.
   - Name each case in plain words for its one behavior, no two the same. Make up small values; copy nothing from a real case. A value several cases share is a constant above the class.
3. Run the tests: `uv run --no-project --python 3.14 --with-requirements {out}/scripts/check_<output>.py python -B -m unittest discover -s {out}/tests -p test_check_<output>.py`.
4. For each test that fails, go by the rule's wording: when the check doesn't do what the rule says, fix the check; when the case expects what no rule says, fix the case. Never change a rule, or a right case, so a test passes. Run them again until they pass. When they fail only because the linter the check runs isn't installed here, change nothing and stop: the run then ends with the line that says what to install.
5. When the repo that holds `{out}` has a linter or a formatter for scripts, run them on the check and its test file with the repo's settings, and fix what they print. Turn a rule off only for the one line that can't follow it, with the reason beside it. Run the tests once more.
