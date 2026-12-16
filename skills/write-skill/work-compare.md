# Compare the kept rows

Every row of `{sources}/sentences.json` has its ruling in `{sources}/rulings.json`. Each was ruled on its own. Find the kept rows, `teach` and `check`, that say the same thing or can't both be followed, wherever they stand: most such pairs are in different files, and share few words.

When some rulings have a `line` or a `rule`, an earlier run compared those rows with each other. Look only for pairs with a row that has neither. A kept row whose ruling still has a `reason` was put back by the owner: keep it as it is, and drop what contradicts it.

1. Read every kept row, whole: print its id, its source and all of its text, about 150 rows at a time, so nothing is cut short.
2. List the subjects the rows are about: each thing, measure, time and place the work deals with. Put every row's id under each of its subjects, so rows from different files come together.
3. Go through the subjects one by one. Read the rows under each again, and for any two ask:
   - Are they one rule in two wordings, though one gives a detail of it that the other leaves out? Then they say the same thing. One that asks for another thing too, or holds only in some case, is a rule of its own. Leave the pair out when only one has `reads`: a script's rule and the sentence it enforces belong together.
   - Could someone follow both, in the same case? If not, they contradict each other, a script's rule too. A general rule and its exception don't; nor do rules for different cases.
4. Write what you find in `{sources}/rulings.json`, and change nothing else there:
   - Rows that say the same thing: keep the ruling of the one that says it best. Give each other one `"same_as": "<that row's id>"`. The new skill then says it in one place, with every detail any of them gives. Give them all one `file` when every one has that same `file`; else take `file` out of all, so SKILL.md says it.
   - Rows that contradict each other: keep the owner's, whose `source` doesn't start `old:`; else the rule of a script the new skill keeps; else the one that fits the rest of the skill. Unless the owner's words settle it against an old row, give the kept one's ruling a `question`: what the two say, then ` Pick: <the one kept>`. The other goes to `drop`, with a `question` on one line, what was dropped and why, then ` Pick: <what you would do>`, and a `reason`: `the owner's words say otherwise` or `another old rule says otherwise`.
5. Reply with a line for each pair: the two ids, `same` or `contradict`, and why in a few words.
