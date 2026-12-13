# Sort the rules

Rule every row of `{sources}/rulings.json`: where its rule goes in the skill at `{out}`.

1. Read `{sources}/job.md`, then every row of `{sources}/rulings.json`. When `{out}` already holds a skill, read its files too, its scripts included.
2. For each row with an empty `goes_to`, set it to one of:
   - `teach`: it says how to do the work: a method, a judgment, an order of steps, a format to follow, an example.
   - `check`: a script could tell, from what the skill writes read beside its inputs, whether it holds. A rule that also teaches goes here: the check is what holds it every time.
   - `drop`: it isn't a rule (a date, a story, a heading), it repeats another row, or it asks for proof of how the work was done rather than of what was made.
3. Write `why` in a few words. A drop that isn't a rule starts `not a rule:`; a drop that repeats a row you teach or check starts `repeats R<n>:`, naming that row.
4. For any other drop of a row whose source is in the sources folder, the owner's words, write `question`: `<the question, naming what would be dropped and why> Pick: <the answer you'd take>`. A rule of theirs you drop because it asks for proof of how the work was done takes a question too.
5. Rule the meaning, not the sentence: a sentence holding two rules goes where the stricter one goes, and `why` names the other.
6. Add a row for each rule the job needs that no row holds, and for each rule an old check script enforces that no row holds: `id` `A<n>`, `source` `job` or the script's path starting `old:`, `text` the rule in one line, then rule it.
7. Keep each row's `id`, `source` and `text` as they are, and leave `file` and `line` empty: the next step fills them.
8. Run `{skill}/scripts/check_sort.py sort {sources} {out}` and fix every FAIL until `FAILS: 0`.
