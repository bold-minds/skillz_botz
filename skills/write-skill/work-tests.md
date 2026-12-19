# Test the check

Write unit tests for the check in `{out}/scripts`, to prove that every rule in `{out}/rules.json` catches what it says it catches. If the frontmatter of `{out}/SKILL.md` has `metadata` with `starts`, the skill only starts a workflow, so stop here.

1. Read `{out}/rules.json`, `{out}/SKILL.md` and the check. If `{out}/tests` already contains tests for the check, read them too, and in the steps below change only the cases for a rule that is new, changed or removed.
2. Write `{out}/tests/check_<output>.json`, with the same name as the check. It contains only the test cases. They are run by `skill_check`, the library the check is built on, whose source is in `{skill}/../../skill_check/src/skill_check/testing.py`. The file looks like this:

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

   - Each case has its `reply`, plus only the fields it needs from this list:
     - `"inputs": {"<input>": "<value>"}`.
     - `"files": {"<path>": "<text>"}`. For a JSON file, give its content as JSON, never as a string of escaped JSON.
     - `breaks`, only in `fails`: every rule the reply breaks, in the order the check finds them.
     - `"env": {"PATH": ""}`, for a rule that requires a linter to be installed.

     When the check runs a command, test what it does with each answer the command can give by putting a stand-in command in its place: `"bin/<command>": "#!/bin/sh\necho <answer>\n"` in `files`, and `"PATH": "<root>/bin:/usr/bin:/bin"` in `env`. In any text, `<root>` stands for the folder that holds the case's files, and in a file, `"\udcff"` stands for a byte that isn't text.
   - Decide what passes and what breaks from a rule or from `## Out`, never from what the check happens to do. Only `<where>` and the order of `breaks` come from the check.
   - `succeeds`: one case for each form of reply that `## Out` allows, with the files the reply names. One of them is a reply made only of `Q<n>: <question> Pick: <pick>` lines. Where a rule has a limit, use the last value that still passes. A reply that is only `Missing: <input>: a value` is already tested for each input, under the name `only that <input> is missing`, and a case you write with that name replaces it. Write one when a rule asks more of that line, or when the input is allowed to be none, with the reply the skill gives instead.
   - `fails`: for every rule, one case for each way it can be broken, not for each way of writing the same mistake. A line that doesn't belong is one case, whatever the line says, because more cases than that make the file hard to follow. Where a rule has a limit, use the first value past it, and where a file must be readable, use one that isn't text. Change one thing per case, so most cases break only one rule.
   - Give a file that most cases need only once, in a `"files"` next to `"succeeds"` and `"fails"`. Every case gets that file, unless the case's own `files` gives a different one, or null to say the file isn't there.
   - Every passing case also runs as the hook, and so does every failing case that has no inputs. Give a case inputs only when its rule reads them.
   - Keep every case fast, so the suite stays quick as it grows, but never make it faster by weakening what it proves. A stand-in command answers at once, and no case sleeps or waits on a timer.
   - Name each case in plain words after the one behavior it tests, and give no two cases the same name. Names follow "How every sentence reads" in `{skill}/references/skill.md`: a phrase a person would say, such as "a quote that isn't in the owner's words", not shorthand. Make up small values, and don't copy anything from a real case.
3. Run the tests: `uv run --no-project --python 3.14 --with-requirements {out}/scripts/check_<output>.py python -B -m skill_check.testing {out}/scripts/check_<output>.py`.
4. For each failing test, go by what the rule says. If the check doesn't do what the rule says, fix the check, and if the case expects something no rule says, fix the case. Never change a rule, or a correct case, just to make a test pass. Run the tests again until they pass. If they fail only because the linter the check runs isn't installed on this machine, change nothing and stop, because the run then ends with a line that says what to install.
5. If the repo that contains `{out}` has a linter or a formatter for scripts, run them on the check with the repo's settings and fix what they report. Turn a lint rule off only for the one line that can't follow it, and put the reason next to it. Then run the tests once more.
