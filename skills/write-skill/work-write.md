# Write the skill

Write the skill in `{out}` from the rulings in `{sources}/rulings.json`; `{sources}/sentences.json` has the text of each row. Where a row from the old skill and the owner's words disagree, write what the owner's words say. Leave out any action that a row's `question` says was dropped. A row whose ruling has `same_as` is said in the same place as the row it points to, in one line that includes every detail either of them gives. A kept row that cites the owner, with a date, a source or a quote, is written as the rule it states: leave out the date, the source and the quote, and keep everything the rule asks for.

When no ruling has a `line` or a `rule`, nothing has been written yet, so write every file from scratch, from the rulings. Whatever is in `{out}` at that point is the old skill or a new one left half done; never edit it into the new one.

When some rulings have one, `{out}` already says what those rulings say. Leave that as it is, and write only what has changed:

- A `teach` or `check` ruling without a `line` or `rule` is new. Write its row in place of whatever it replaces. If the skill already says it, just record where, as step 8 explains.
- A `drop` ruling with a `line` or a `rule` was kept before, so take that line or rule out of the skill. If a kept row's ruling gives the same line or rule, rewrite it from the kept rows alone. Leave the dropped row's ruling as it is.

1. Run `cat {skill}/references/skill.md` and follow every rule it prints in everything you write. Its section on how every sentence reads covers all of it: SKILL.md, each reference, the wording and fix of each rule in rules.json, page text, the check's docstrings, comments and printed messages, and test case names. Follow the owner's own words on how text reads as well, wherever a `teach` row gives them.
2. Unless the skill only starts a workflow, write `{out}/rules.json` and `{out}/scripts/check_<output>.py`, named for what the skill makes and different from the name of any old file it keeps:
   - `rules.json` gives each rule an id, its wording and its fix, the way `{skill}/rules.json` does. Write a rule for each `check` row, for each check in an old `rules.json` whose row is `check`, and for the part of a `teach` row that a script can decide, plus one rule that the reply is the output in the form `## Out` gives. A skill that writes files gets two more rules: every file the reply names exists and can be read, and `open-<output>.json` contains exactly the reply's questions, in its own format, and doesn't exist when there are none.
   - The script contains only what its own rules decide. The library it runs on, `skill_check`, reads the rules, the inputs, the reply and the hook, and does the printing; its source is `{skill}/../../skill_check/src/skill_check/check.py`. The script looks like this, with any other packages it needs, made executable with `chmod +x`, and with the copyright line the repo's other scripts have, if they have one:

     ```python
     #!/usr/bin/env -S uv run --script
     # /// script
     # requires-python = "==3.14.*"
     # dependencies = ["<skill_check, as {skill}/library.json gives it>"]
     # ///
     """Check <what the skill makes> against what the skill's `## Out` says."""

     import sys

     import skill_check


     def broken(output: list[str], asks: list[str], inputs: dict[str, str]) -> list[tuple[str, object]]:
         """Find each rule the reply breaks, with the rule's id and where it breaks."""


     if __name__ == "__main__":
         sys.exit(skill_check.main(__file__, broken))
     ```

   - In `broken`, `asks` contains the reply's `Missing: <input>: <what>` and `Q<n>: <question> Pick: <pick>` lines, and `output` contains its other lines, including any question without a pick. `output` leaves out blank lines, trailing spaces and `Took: <what>. Why: <why>` lines. When `output` is empty and `asks` isn't, the skill stopped to ask, so only a rule about what it asks can break. Skip a rule that needs an input when `inputs` doesn't include it, as happens in the hook. A file that is missing or can't be read counts as a broken rule, never an exception.
   - A skill that writes JSON gets `{out}/<output>.schema.json`, and `broken` validates the file against it with `jsonschema`, so the script's own code only decides what a schema can't.
   - Where a linter for the output already decides a rule, the script runs that linter and captures its output, and a separate rule says the linter is installed, with a fix that says what to install. Write your own code only for what no linter decides.
3. Write each `{out}/references/<area>.md` that a `teach` ruling gives as its `file`. Write it from those rows and the `check` rows of the same area, and include only what they say: a title, then `Read when: <when the work needs it>`, then the rules. Give a rule an example only when its rows include one. Keep the file self-contained: link only to things other than markdown files, and leave pointing to references to SKILL.md.
4. Write `{out}/SKILL.md`. It says every `teach` row that has no `file`, and beyond those rows it contains only what `references/skill.md` and this step ask for:
   - The frontmatter, with `model` and `effort` as `settings` in `{sources}/rulings.json` gives them, then a title, then `## In`, `## Out`, `## Think` if there is something to ask, and `## Act`, in that order, with no other section.
   - `## Out` states, once, everything `rules.json` requires of the output, so the output comes out right the first time. A rule for one area goes in that area's reference instead, if it has one. How to do the work stays in `## Act`.
   - Say each thing once: no step repeats `## Out`, and no `## Think` question repeats a step or an `## Out` line.
   - In `## Act`, for each reference, a step placed before the work it is for, saying when that work needs it: run `cat ${CLAUDE_SKILL_DIR}/references/<area>.md` and follow every rule it prints.
   - In `## Act`, when there is a check, this last step, word for word except for the names: "Write your reply to a new file made with `mktemp`. Run `${CLAUDE_SKILL_DIR}/scripts/check_<output>.py <the file> <input>=<value> ...` directly, never through `python`, because its first line starts it. Quote each value so the shell passes it exactly as written, including any apostrophes, backticks and `$`. Fix whatever it prints until it prints `FAILS: 0`. Then reply with exactly what the file contains, with no code fence around it and nothing else."
5. If the repo that contains `{out}` has a linter or a formatter for scripts, run them on the new check with the repo's settings and fix what they print. Split up any function that does too much. Turn off a lint rule only for the one line that can't follow it, with the reason next to it.
6. If you wrote every file from scratch, delete every other file in `{out}`, including hidden files and the old scripts, graders and test cases; `{sources}/old` keeps a copy of all of them. A file whose row, `The file <path>`, is `teach` stays where it is, unchanged, and a script's own unit test stays with it. Copy back from `{sources}/old` anything that is missing.
7. Review what you wrote in this run before you record it. Read each sentence out loud, in SKILL.md, each reference, the wording and fix of each rule in rules.json, any page text, and the check's docstrings, comments and printed messages. Rewrite every sentence that fails the read-aloud test or shows a habit from the table in `references/skill.md`, or that goes against the owner's words on how text reads. Never change what a sentence means, or anything that section says to keep exactly as it is.
8. In `{sources}/rulings.json`, give each `teach` ruling its `line`: the line that says the row, copied exactly as written from the ruling's `file`, or from SKILL.md if it has none. When the row takes several lines, use the first. For a kept file, or a rule of a kept script, use the line that has the skill use it. Give each `check` ruling its `rule`: the id of the rule in `rules.json` that enforces the row. For the row of an old `rules.json`, use the first rule that carries over one of its checks, never a rule about the file itself. A ruling with `same_as` gets the `file`, `line` or `rule` of the row it points to when both have the same `goes_to`; other rows may share a line or a rule too. Change nothing else in the file.
9. If this run revised a skill, either an old one or one an earlier run wrote, write `{sources}/changes.md`, so the owner sees what each of their notes did. It starts with `# Changes`, followed by one line for each row of the owner's words that changed the skill in this run: `- "<the row's text>": <what changed>`. Replace the file on every run that revises the skill.
