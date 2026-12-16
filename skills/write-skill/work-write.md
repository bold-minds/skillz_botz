# Write the skill

Write the skill in `{out}` from the rulings in `{sources}/rulings.json`; `{sources}/sentences.json` holds each row's text. Where a row of the old skill and the owner's words disagree, write what the owner's words say. Leave out any action a row's `question` says was dropped. A row whose ruling has `same_as` is said where the row it names is, in one line that holds every detail either gives.

When no ruling has a `line` or a `rule`, nothing is written yet: write every file anew, from the rulings. What `{out}` holds then is the old skill, or a new one left half done; never edit it into the new one.

When some have one, `{out}` holds what they say. Leave that as it is, and write only what has changed:

- A `teach` or `check` ruling without its `line` or `rule` is new: write its row, in place of what it replaces. When the skill says it already, only note where, as step 7 says.
- A `drop` ruling with a `line` or a `rule` was kept before: take that line or rule out of the skill. When a kept row's ruling names the same one, write it again from the kept rows alone. Leave the dropped row's ruling as it is.

1. Run `cat {skill}/references/skill.md` and follow every rule it prints in all you write.
2. Unless the skill only starts a workflow, write `{out}/rules.json` and `{out}/scripts/check_<output>.py`, named for what the skill makes, and unlike any old file it keeps:
   - `rules.json` gives each rule an id, its wording and its fix, as `{skill}/rules.json` does: a rule for each `check` row, for each check of an old `rules.json` whose row is `check`, for the part of a `teach` row that a script can decide, and one that the reply is the output as `## Out` gives it. A skill that writes files gets two more: each file the reply names is there and can be read; and `open-<output>.json` holds exactly the reply's questions, in its form, and isn't there when it has none.
   - The script holds only what its own rules decide. The library it runs on, `skill_check`, reads the rules, the inputs, the reply and the hook, and prints; its source is `{skill}/../../skill_check/src/skill_check/check.py`. It has this form, with any more packages it needs, `chmod +x`, and the copyright line the repo's other scripts have, when they have one:

     ```python
     #!/usr/bin/env -S uv run --script
     # /// script
     # requires-python = "==3.14.*"
     # dependencies = ["<skill_check, as {skill}/library.json gives it>"]
     # ///
     """Check <what the skill makes>, as the skill's `## Out` says it."""

     import sys

     import skill_check


     def broken(output: list[str], asks: list[str], inputs: dict[str, str]) -> list[tuple[str, object]]:
         """Find each rule the reply breaks: its id, and where."""


     if __name__ == "__main__":
         sys.exit(skill_check.main(__file__, broken))
     ```

   - In `broken`, `asks` is the reply's `Missing: <input>: <what>` and `Q<n>: <question> Pick: <pick>` lines, and `output` its other lines, a question with no pick among them, without blank lines, the spaces that end a line, and `Took: <what>. Why: <why>` lines. With no output and something in `asks`, the skill stopped to ask, so only a rule about what it asks can break. A rule that needs an input is left out when `inputs` doesn't give it, as in the hook. A file that isn't there or can't be read is a broken rule, never an exception.
   - A skill that writes JSON gets `{out}/<output>.schema.json`, and `broken` holds the file to it with `jsonschema`, so its own code decides only what a schema can't.
   - Where a linter for the output already decides a rule, the script runs that linter for it, its output captured, and a rule of its own says the linter is there, its fix what to install. Write your own code only for what no linter decides.
3. Write each `{out}/references/<area>.md` a `teach` ruling names as its `file`, from those rows, and the `check` rows of its area, and only what they say: a title, then the rules. A rule gets an example only when its rows give one.
4. Write `{out}/SKILL.md`. It says every `teach` row that names no `file`; beyond those rows it holds only what `references/skill.md` and this step ask for:
   - Frontmatter, its `model` and `effort` as `settings` in `{sources}/rulings.json` gives them, a title, then `## In`, `## Out`, `## Think` when there is something to ask, and `## Act`, in that order, and no other section.
   - `## Out` states, once, all that `rules.json` holds the output to, so the output comes out right the first time. A rule of one area goes in that area's reference instead, when it has one. How to do the work stays in `## Act`.
   - Say a thing once: a step doesn't repeat `## Out`, and no `## Think` question mirrors a step or an `## Out` line.
   - In `## Act`, for each reference, a step before the work it is for, that says when the work needs it: run `cat ${CLAUDE_SKILL_DIR}/references/<area>.md` and follow every rule it prints.
   - In `## Act`, when there is a check, this last step, word for word but for the names: "Write the reply to a new file from `mktemp`. Run `${CLAUDE_SKILL_DIR}/scripts/check_<output>.py <the file> <input>=<value> ...` as it stands, never through `python`: its first line starts it. Quote each value so the shell takes it as written, with its apostrophes, backticks and `$`. Fix what it prints until it prints `FAILS: 0`. Then reply with what the file holds, word for word, with no code fence around it and nothing else."
5. When the repo that holds `{out}` has a linter or a formatter for scripts, run them on the new check with the repo's settings, and fix what they print. Split a function that does too much. Turn a rule off only for the one line that can't follow it, with the reason beside it.
6. When you wrote every file anew, delete every other file in `{out}`, hidden ones and the old scripts, graders and test cases too. `{sources}/old` keeps them all. A file whose row, `The file <path>`, is `teach` stays where it is and as it is, and a script's own unit test stays with it; copy back from `{sources}/old` what is missing.
7. In `{sources}/rulings.json`, give each `teach` ruling its `line`: the line that says the row, in the ruling's `file` or else in SKILL.md, exactly as written, or the first such line when the row takes several; for a kept file, or a rule of a kept script, the line that has the skill use it. Give each `check` ruling its `rule`: the id of the rule in `rules.json` that enforces the row; for the row of an old `rules.json`, the first rule that carries one of its checks, never a rule about the file. A ruling with `same_as` gets the `file`, `line` or `rule` of the row it names when both go to the same; other rows may share a line or a rule too. Change nothing else there.
