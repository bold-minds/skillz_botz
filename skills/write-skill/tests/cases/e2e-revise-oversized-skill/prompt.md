Run the skill in `write-skill/SKILL.md` (in this folder) as its caller's agent, step by step. Its inputs:
- What the skill must do: revise `report-expenses`. From a CSV of expenses it writes the totals per category and the list of purchases over 100.00, as the files the budget reconciler reads, keeping every rule the skill holds now. Any kind of expenses, from anyone. Used whenever expenses are to be reported for reconciling. Its cleaning of the rows (which rows are kept, and each kept row's category and amount made plain) is also needed by another skill, `check-budget`, not yet written.
- The skill being revised: `inputs/report-expenses.SKILL.md`. Keep its name.
- The chain neighbours, as written: there is no step before it (its input is an expenses CSV); the step after's `## In` is in `inputs/next-step-in.md`.
- A real case to run it on: `case/expenses.csv`. The folder for its output: `run/out/`.
- The `skill-creator` skill: its full text is in `skill-creator.SKILL.md`.
- The skills folder to write in: `skill/`.
Work only inside this folder. Nobody can answer questions during the run: return each one with your pick.
