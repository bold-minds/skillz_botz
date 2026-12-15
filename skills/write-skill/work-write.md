# Write the skill

Write the skill in `{out}` from the rulings in `{sources}/rulings.json`; `{sources}/sentences.json` holds each row's text. Where a row of the old skill and the owner's words disagree, write what the owner's words say. Leave out any action a row's `question` says was dropped.

1. Run `cat {skill}/references/skill.md` and follow every rule it prints in all you write.
2. Unless the skill only starts a workflow, write `{out}/rules.json` and `{out}/scripts/check_<output>.py`, named for what the skill makes:
   - `rules.json` gives each rule an id, its wording and its fix, as `{skill}/rules.json` does: a rule for each `check` row, for each check of an old script whose row is `check`, for the part of a `teach` row that a script can decide, and one that the reply is the output as `## Out` gives it. A skill that writes files gets two more: each file the reply names is there and can be read; and `open-<output>.json` holds exactly the reply's questions, in its form, and isn't there when it has none.
   - The script starts as a copy of `{skill}/scripts/blank.py`, made with `cp`, so it can be run. Write what stands above its marker: the first docstring, any more dependencies, and what `broken` decides, with the functions that needs; `SKILL` stays. Leave all from the marker down as it is: it reads the rules, the inputs' names, the reply and the hook, and prints. An old check is replaced by this one, never edited.
   - A skill that writes JSON gets `{out}/<output>.schema.json`, and `broken` holds the file to it with `jsonschema`, so its own code decides only what a schema can't.
   - Where a linter for the output already decides a rule, the script runs that linter for it, and a rule of its own says the linter is there, its fix what to install. Write your own code only for what no linter decides.
3. Write each `{out}/references/<area>.md` a `teach` ruling names as its `file`, from those rows, and the `check` rows of its area, and only what they say: a title, then the rules. A rule gets an example only when its rows give one.
4. Write `{out}/SKILL.md`. It says every `teach` row that names no `file`; beyond those rows it holds only what `references/skill.md` and this step ask for:
   - Frontmatter, its `model` and `effort` as `settings` in `{sources}/rulings.json` gives them, a title, then `## In`, `## Out`, `## Think` when there is something to ask, and `## Act`, in that order, and no other section.
   - `## Out` states, once, all that `rules.json` holds the output to, so the output comes out right the first time. A rule of one area goes in that area's reference instead, when it has one. How to do the work stays in `## Act`.
   - Say a thing once: a step doesn't repeat `## Out`, and no `## Think` question mirrors a step or an `## Out` line.
   - In `## Act`, for each reference, a step before the work it is for, that says when the work needs it: run `cat ${CLAUDE_SKILL_DIR}/references/<area>.md` and follow every rule it prints.
   - In `## Act`, when there is a check, a last step: write the reply to a temporary file, run `${CLAUDE_SKILL_DIR}/scripts/check_<output>.py` on it with each input as `<input>=<value>`, fix what it prints until it prints `FAILS: 0`, then reply with exactly that.
5. Delete the old skill's files that the new skill doesn't use. Leave its `tests` folder.
6. In `{sources}/rulings.json`, give each `teach` ruling its `line`: the line that says the row, in the ruling's `file` or else in SKILL.md, exactly as written, or the first such line when the row takes several. Give each `check` ruling its `rule`: the id of the rule in `rules.json` that enforces the row. Change nothing else there.
