# Sort the rules

`{sources}/sentences.json` lists the owner's words and the old skill, a row each: a sentence, a heading, a code block or a table line as written, a rule of an old script, or any other old file by its name. `{sources}/rulings.json` holds each row's ruling under its id; leave its `skill` as it is. Rule every row that has none. A ruling already there stands, unless a new row replaces what it ruled: then change it, and leave its `line`, `file` or `rule` there, which say what to take out of the skill.

1. Read the owner's words, every `.md` and `.txt` file in `{sources}` but `dropped.md`, and the `.md` files of the old skill, in `{sources}/old`, when there is one. A row whose `source` starts `old:` is the old skill's; one with `reads` is a rule of its script.
2. Rule each row:
   - `teach`: it says what the skill does, when it is used, or how to do the work: a method, a judgment call, which tool to use, an example; or what it takes as input, or the model or effort it runs on, which its frontmatter says. The new skill will say it.
   - `check`: a script can decide it from the skill's output alone. The new check script will enforce it, and the new skill's `## Out` will say it. An old script's rule that is kept goes here, but to `teach` when its `reads` is `inputs`, or when the new skill keeps the script, as step 6 says.
   - `drop`: the new skill leaves it out, for one of these reasons:
     - `the owner's words say otherwise`: they replace the whole row.
     - `another old rule says otherwise`: step 4.
     - `about the steps Claude took`: what was run, read or confirmed on the way, a fixed reply line, or an order of steps; every row whose `reads` is `steps`.
     - `an action that can't be undone`: the row only has the skill take one, such as a push, a post or a merge. The workflow that calls the skill takes it.
     - `the model does it unasked`.
     - `the new skill doesn't use it`: an old file, as step 6 says.
     - `not about the work`.
3. A row that holds several rules still gets one ruling, by the parts the new skill keeps: `teach` when one of them needs teaching, else `check`. When the part left out is an action that can't be undone, the ruling gets a `question` too, as step 8 says. Rows that say the same thing are each ruled, and all kept: the new skill says it once.
4. When two rows of the old skill contradict each other and the owner's words don't settle it, keep the one that fits the rest of the skill, drop the other, and give the kept one's ruling a `question`: what the two say, then ` Pick: <the one kept>`.
5. Give a `teach` ruling a `file`, `references/<area>.md`, when its row is a rule of one area of the work, such as a language, a tool or a kind of output, that only some of the skill's tasks touch. Without `file`, SKILL.md says the row.
6. Rule an old file's row, `The file <path>`, by what the new skill does with it. `teach`: it still runs or reads the file, such as a script that renders the output or a template, or a kept script loads or runs it, even when it is a check script; each rule of a script that is kept is `teach` too, unless its `reads` is `steps`. `check`: a `rules.json` whose checks carry over. `drop`: nothing the new skill keeps uses the file, such as a check script that the new check replaces.
7. Write each ruling in `{sources}/rulings.json` under its row's id: `{"R1": {"goes_to": "teach"}, "R2": {"goes_to": "drop", "reason": "<reason>", "question": "<question>"}}`. With many rows, rule and write about a hundred at a time.
8. Give each dropped row's ruling its `reason`, worded as in step 2, and a `question` on one line: what was dropped and why, then ` Pick: <what you would do>`. A dropped heading needs neither. Take out a kept row's `question` once the owner's words answer it.
9. Beside the rulings, write the model and effort the skill runs on: `"settings": {"model": "<model>", "effort": "<effort>"}`. Take each from the row that says it, the owner's words first. When no row says one, pick the smallest that will do the job well, and add a `question`: `No words give the <model, effort, or both>. Pick: <pick>`. Settings already there stand until a row of the owner's words says otherwise; then take them from that row and take the question out. A skill that only starts a workflow runs on the caller's session: both are `none`, with no question.
