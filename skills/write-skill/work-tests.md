# Prove the check

Write the unit tests of the check in `{out}/scripts`, so every rule in `{out}/rules.json` is proven to catch what it says. When the frontmatter of `{out}/SKILL.md` has `metadata` with `starts`, the skill only starts a workflow: stop here.

1. Read `{out}/rules.json`, `{out}/SKILL.md` and the check. When `{out}/tests` holds the check's tests already, read them too, and in the steps below change only the cases of a rule that is new, changed or gone.
2. Write `{out}/tests/check_<output>.json`, named as the check is. It holds only the cases; the library the check runs on, `skill_check`, runs them; its source is `{skill}/../../skill_check/src/skill_check/testing.py`. It has this form:

   ```json
   {
     "succeeds": {
       "<name>": {"reply": "<reply>"}
     },
     "fails": {
       "<name>": {"reply": "<reply>", "breaks": [["<rule's id>", "<where>"]]}
     }
   }
   ```

   - A case has its `reply`, then only what it needs of: `"inputs": {"<input>": "<value>"}`; `"files": {"<path>": "<text>"}`, or what a JSON file holds, as it is, never as a text of escaped JSON; `breaks`, only in `fails`, every rule the reply breaks, in the order the check finds them; `"env": {"PATH": ""}`, for a rule that a linter is there. When the check runs a command, prove what it does with each answer by a stand-in: `"bin/<command>": "#!/bin/sh\necho <answer>\n"` in `files`, and `"PATH": "<root>/bin:/usr/bin:/bin"` in `env`. In every text, `<root>` is the folder the case's files are in; in a file, `"\udcff"` is a byte that isn't text.
   - What passes and what breaks comes from a rule or `## Out`, never from what the check happens to do. Only `<where>`, and the order, come from the check.
   - `succeeds`: each form of reply `## Out` allows, one of only `Q<n>: <question> Pick: <pick>` lines among them, with the files it names. Where a rule has a limit, the last value that still passes. A reply of only `Missing: <input>: a value` is tested already, for each input, as `only that <input> is missing`; a case you give of that name takes its place. Give one when a rule asks more of the line, or when the input may be none, with the reply that then comes instead.
   - `fails`: for every rule, one case for each way it can be broken, not for each way of writing the same mistake: a line that doesn't belong is one case, whatever the line says. More cases than that make the file hard to follow. Where a rule has a limit, the first value past it; where a file must be readable, one that isn't text. Change one thing at a time, so most cases break one rule.
   - A file that most cases need is given once, in a `"files"` beside `"succeeds"` and `"fails"`. A case has it unless its own `files` gives another, or null when it isn't there.
   - Every passing case also runs as the hook, and so does each broken one with no inputs. Give a case inputs only when its rule reads them.
   - Name each case in plain words for its one behavior, no two the same. Make up small values; copy nothing from a real case.
3. Run the tests: `uv run --no-project --python 3.14 --with-requirements {out}/scripts/check_<output>.py python -B -m skill_check.testing {out}/scripts/check_<output>.py`.
4. For each test that fails, go by the rule's wording: when the check doesn't do what the rule says, fix the check; when the case expects what no rule says, fix the case. Never change a rule, or a right case, so a test passes. Run them again until they pass. When they fail only because the linter the check runs isn't installed here, change nothing and stop: the run then ends with the line that says what to install.
5. When the repo that holds `{out}` has a linter or a formatter for scripts, run them on the check with the repo's settings, and fix what they print. Turn a rule off only for the one line that can't follow it, with the reason beside it. Run the tests once more.
