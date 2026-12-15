# Compare the kept rows

Every row of `{sources}/sentences.json` has its ruling in `{sources}/rulings.json`. Each was ruled on its own. Find the kept rows, `teach` and `check`, that say the same thing or can't both be followed, wherever they stand: most such pairs are in different files, and share few words.

1. Read every kept row, whole: print its id, its source and all of its text, about 150 rows at a time, so nothing is cut short.
2. List the subjects the rows are about: each thing, measure, time and place the work deals with. Put every row's id under each of its subjects, so rows from different files come together.
3. Go through the subjects one by one. Read the rows under each again, and for any two ask:
   - Would someone who follows one do all that the other asks? Then they say the same thing. Leave the pair out when one has `reads`: a script's rule and the sentence it enforces belong together.
   - Could someone follow both, in the same case? If not, they contradict each other, a script's rule too. A general rule and its exception don't; nor do rules for different cases.
4. Write what you find in `{sources}/rulings.json`, and change nothing else there:
   - Rows that say the same thing: keep the ruling of the one that says it best as it is. Give each other one `"same_as": "<that row's id>"`, and its `file`, when it has one. The new skill then says it in one place, with whatever any of them adds. Rows that only touch the same subject are not the same.
   - Rows that contradict each other: keep the one that fits the rest of the skill, and give its ruling a `question`: what the two say, then ` Pick: <the one kept>`. The other goes to `drop`, with the `reason` `another old rule says otherwise` and a `question` on one line: what was dropped and why, then ` Pick: <what you would do>`.
   - A pair already marked stands.
5. Reply with a line for each pair: the two ids, `same` or `contradict`, and why in a few words.
