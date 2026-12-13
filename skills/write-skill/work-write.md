# Write the skill

Write the skill at `{out}` from `{sources}/rulings.json`: the teach rows become its work files, the check rows its check script and its tests.

1. Read `{sources}/job.md`, every row of `{sources}/rulings.json`, and `{skill}/../../tools/config/skill.schema.json`. When `{out}` already holds a skill, read it: it is rewritten in place.
2. Decide the skill's inputs: each thing its caller gives, named in lowercase, with what it must contain in one line.
3. Cut the work into steps. Each piece of judgment is a `claude` step with its own work file. After each Claude step whose output a check row covers, add a `script` step that runs the check on that output, with the status `{"type": "fail", "action": "claude", "cmd": "<that work file>", "retry": 2}`. Give each Claude step the smallest model that can do it.
4. Write the files in `{out}`:
   - `SKILL.md`: frontmatter `name`, the folder's name, and `description`, what the skill does, then `Use when ...`. The body is two steps: run `<this skill's folder>/../../tools/call_skill.py <this skill's folder>` with `<input>=<path>` for each input, saying what each must contain; then reply with the lines it prints, as printed.
   - `skill.json`: the inputs and steps, matching the schema. A script in the skill's folder is named `{{skill}}/scripts/<name>`, and an input in single braces: an input named `note` is `{{note}}`.
   - `work-<what>.md`, one per Claude step: a heading, one line saying what the step makes, then short numbered "do this" steps from the teach rows it needs: what to read, what to write, in what form. Name inputs in single braces, as in `skill.json`. Say what to do rather than what to avoid; give a why only where a step would be misread without it. Name no person, project or date. The last step runs the step's check, when it has one, and fixes every FAIL until `FAILS: 0`.
   - `rules.json`, when there are check rows: `[{"id": "C1", "rule": "<the rule, one line>", "fix": "<how to fix a break>"}]`, one entry per check row.
   - `scripts/check_<output>.py`, when there are check rows: first line `#!/usr/bin/env -S uv run --no-project --python 3.14 python`, executable. It reads its rules from `rules.json`, takes the paths it checks as arguments, prints `FAIL <id>: <what is wrong>. Fix: <fix>` for each break, then `FAILS: <n>`, and exits 1 when n > 0.
   - `tests/test_check_<output>.py` for each check script, with unittest: a good output that passes, and for each rule a broken output that fails with that rule's id only, every input built by the test code.
5. Delete any file in `{out}` the new skill doesn't use. Keep `tests/e2e/` as it is.
6. Fill each row's `file` and `line` in `{sources}/rulings.json`: a teach row's file is `SKILL.md` or a work file, and its line the whole line that carries its rule, copied as that file has it; a check row's `file` is `rules.json` and its `line` the rule's id. Leave drop rows as they are.
7. Run the tests, `uv run --no-project --python 3.14 python -m unittest discover -s {out}/tests`, then `{skill}/scripts/check_sort.py written {sources} {out}`, and fix every failure until both pass.
