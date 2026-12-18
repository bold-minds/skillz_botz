# Compare the kept rows

Every row of `{sources}/sentences.json` now has a ruling in `{sources}/rulings.json`, and each one was ruled on its own. Find the kept rows, the `teach` and `check` ones, that say the same thing or can't both be followed, wherever they are. Most such pairs are in different files and share few words.

When some rulings have a `line` or a `rule`, an earlier run already compared those rows with each other, so only look for pairs that include a row with neither. A kept row whose ruling still has a `reason` was put back by the owner. Keep it as it is, and drop whatever contradicts it.

1. Read every kept row in full. Print its id, its source and all of its text, about 150 rows at a time, so nothing gets cut off.
2. List the subjects the rows are about: every thing, measure, time and place the work deals with. Put each row's id under every subject it touches, so rows from different files end up side by side.
3. Go through the subjects one at a time. Read the rows under each subject again, and ask these questions about every two of them:
   - Are they one rule worded two ways, even if one includes a detail the other leaves out? Then they say the same thing. A row that also asks for something else, or only applies in some cases, is a separate rule. Skip the pair when only one of them has `reads`, because a script's rule and the sentence it enforces belong together.
   - Could someone follow both in the same case? If not, they contradict each other, and that includes a script's rule. A general rule and its exception don't contradict each other, and neither do rules for different cases.
4. Write what you find into `{sources}/rulings.json`, and change nothing else in it:
   - For rows that say the same thing, keep the ruling of the one that says it best, and give each of the others `"same_as": "<that row's id>"`. The new skill then says it once, with every detail any of them gives. If they all have the same `file`, they keep it; otherwise take `file` out of all of them, so SKILL.md says it.
   - For rows that contradict each other, keep the owner's row, the one whose `source` doesn't start with `old:`. Otherwise keep the rule of a script the new skill keeps, and failing that, the row that fits the rest of the skill. Unless the owner's words settle it against an old row, give the kept row's ruling a `question` that says what the two rows say, followed by ` Pick: <the one kept>`. The other row goes to `drop`, with a one-line `question` that says what was dropped and why, followed by ` Pick: <what you would do>`, and a `reason` of either `the owner's words say otherwise` or `another old rule says otherwise`.
5. Reply with one line per pair: the two ids, `same` or `contradict`, and a few words on why.
