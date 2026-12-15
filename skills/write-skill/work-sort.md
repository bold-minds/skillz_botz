# Sort the rules

`{sources}/sentences.json` lists the job, the owner's words and the old skill, a row each: a sentence, a heading, a code block or a table line as written, or an old file by its name. `{sources}/rulings.json` holds each row's ruling under its id. Rule every row that has none. A ruling already there stands, unless a new row replaces what it ruled.

1. Read every `.md` file in `{sources}`, and the skill in `{out}` when there is one. A row whose `source` starts `old:` is the old skill's.
2. Rule each row:
   - `teach`: it says what the skill does, when it is used, or how to do the work: a method, a judgment call, which tool to use, an example; or what it takes as input, or the model or effort it runs on, which its frontmatter says. The new skill will say it.
   - `check`: a script can decide it from the skill's output alone. The new check script will enforce it.
   - `drop`: the new skill leaves it out. A row of the old skill that the owner's words replace whole drops, and so does a row that says only what the model would do unasked. A row that only has the skill take an action that can't be undone, such as a push, a post or a merge, drops too: the workflow that calls the skill takes it.
3. A row that holds several rules still gets one ruling, by the parts the new skill keeps: `teach` when one of them needs teaching, else `check`. When the part left out is an action that can't be undone, the ruling gets a `question` too, as step 7 says.
4. Give a `teach` ruling a `file`, `references/<area>.md`, when its row is a rule of one area of the work, such as a language, a tool or a kind of output, that only some of the skill's tasks touch. Without `file`, SKILL.md says the row.
5. Rule an old file's row by what the file holds: `check` for a check script or its `rules.json` when their checks carry over, `teach` for a file the new skill still uses.
6. Write each ruling in `{sources}/rulings.json` under its row's id: `{"R1": {"goes_to": "teach"}, "R2": {"goes_to": "drop", "question": "<question>"}}`.
7. Give each dropped row's ruling a `question` on one line: what was dropped and why, then ` Pick: <what you would do>`. A dropped heading needs none.
8. Beside the rulings, write the model and effort the skill runs on: `"settings": {"model": "<model>", "effort": "<effort>"}`. Take each from the row that says it, the owner's words first. When no row says one, pick the smallest that will do the job well, and add a `question`: `No words give the <model, effort, or both>. Pick: <pick>`. Settings already there stand until a row of the owner's words says otherwise; then take them from that row and take the question out. A skill that only starts a workflow runs on the caller's session: both are `none`, with no question.
