# A good skill

- One job, small enough to come out right in one go.
- Split off a part that stands alone, needs another model or fresh context, can run alongside, serves another skill, or needs an approval between.
- As few words as it needs: keep only what the model wouldn't do unasked.
- Written for every case the skill will meet: no person, project or date, and no name, phrase or example taken from a real case or a test case.
- `name` is the folder's name: two words, `action-object`.
- Whoever runs the skill is "the caller". It names only skills it uses, never a caller.
- `## In`: each input and what it must contain, not where it comes from.
- `## Out`: what the skill returns, where, and its exact headings and line forms.
- `## Think`: questions the model asks itself while working. Their answers aren't returned.
- `## Act`: short "do this" steps in the order the work is done, with a why only where a step would be misread.
- The first Act step checks the inputs against `## In`. A missing one is handed back, saying what it must contain.
- Questions, and anything that needs approval, go back to the caller with a pick.
- Each subagent gets its smallest good model, its effort and its inputs. Independent steps start together.
