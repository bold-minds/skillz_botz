# Changelog

## Unreleased

- `write-skill` writes or revises a skill from the owner's words. `tools/list_rules.py` lists each sentence, code block and table line, and each other file of the old skill, as a row; Claude rules each row teach, check or drop; `scripts/check_sort.py` fails a row with no ruling, a drop with no question, and a teach row whose noted line the new `SKILL.md` doesn't hold. `tools/call_skill.py` runs the steps from `skill.json`.
- A written skill follows `references/skill.md`, what makes a good skill, which Claude reads before writing one. Its `SKILL.md` has a title and its sections: In, Out, Think when there is something to ask, and Act. Out states once what the check holds the output to, and no step repeats it. Its check script runs a linter where one already decides a rule.
- The listing stops when the skill's folder isn't named `action-object`. The check fails a name that isn't the folder's, a missing description, headings that aren't a title then those sections, a Think section that holds no question or a line that isn't one, and a first step that doesn't check the inputs.
- `write-skill` writes reference files: a taught row that is a rule of one area of the work names `references/<area>.md`, the skill's `SKILL.md` prints the file before that work, and the check holds the row's line to the file and the file's name to `SKILL.md`.
- `task validate` runs ruff with every rule on (preview included, off only where two rules clash, unittest is the framework, or a rule costs more than it gives), each skill's unit tests (a skill with a check script and no tests fails), then coverage of the scripts at 80% or more. Python and ruff are pinned and fetched by uv. CI runs it on every pull request and every push to `main` and `rebuild`, beside `claude plugin validate --strict .`.
- `task e2e` runs `write-skill` with the real `claude` on three made-up cases.
