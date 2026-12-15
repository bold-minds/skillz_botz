# Write the skill

Write the skill in `{out}` from the rulings in `{sources}/rulings.json`; `{sources}/sentences.json` holds each row's text. Where a row of the old skill and the owner's words disagree, write what the owner's words say. Leave out any action a row's `question` says was dropped.

1. Run `cat {skill}/references/skill.md` and follow every rule it prints in all you write.
2. When a script has anything to decide, write `{out}/rules.json` and `{out}/scripts/check_<output>.py`, named for what the skill makes. They pair up as `{skill}/rules.json` and `{skill}/scripts/check_sort.py` do:
   - `rules.json` gives each rule an id, its wording and its fix: a rule for each `check` row, for each check of an old script whose row is `check`, and for the part of a `teach` row that a script can decide.
   - The script takes the path of a file holding the output, prints a line for each rule the output breaks, then `FAILS: <n>`, and exits 0 only at `FAILS: 0`. Make it executable.
   - Where a linter for the output already decides a rule, the script runs that linter for it, and says what to install when the linter isn't there. Write your own code only for what no linter decides.
3. Write each `{out}/references/<area>.md` a `teach` ruling names as its `file`, from those rows, and the `check` rows of its area, and only what they say: a title, then the rules. A rule gets an example only when its rows give one.
4. Write `{out}/SKILL.md`. It says every `teach` row that names no `file`; beyond those rows it holds only what `references/skill.md` and this step ask for:
   - Frontmatter, a title, then `## In`, `## Out`, `## Think` when there is something to ask, and `## Act`, in that order, and no other section.
   - `## Out` states, once, all that `rules.json` holds the output to, so the output comes out right the first time. A rule of one area goes in that area's reference instead, when it has one. How to do the work stays in `## Act`.
   - Say a thing once: a step doesn't repeat `## Out`, and no `## Think` question mirrors a step or an `## Out` line.
   - In `## Act`, for each reference, a step before the work it is for, that says when the work needs it: run `cat ${CLAUDE_SKILL_DIR}/references/<area>.md` and follow every rule it prints.
   - In `## Act`, when there is a check script, a last step: run `${CLAUDE_SKILL_DIR}/scripts/check_<output>.py` on the output and fix what it prints, until it prints `FAILS: 0`.
5. Delete the old skill's files that the new skill doesn't use. Leave its `tests` folder.
6. In `{sources}/rulings.json`, give each `teach` ruling its `line`: the line that says the row, in the ruling's `file` or else in SKILL.md, exactly as written, or the first such line when the row takes several. Give each `check` ruling its `rule`: the id of the rule in `rules.json` that enforces the row. Change nothing else there.
