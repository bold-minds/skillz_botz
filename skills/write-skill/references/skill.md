# A good skill

- One job that makes one thing, small enough to come out right in one go, in as few words as it needs. Keep only what the model wouldn't do unasked; move a fixed format into a script.
- Split off a part that stands alone, needs another model or fresh context, can run alongside, serves another skill, or needs a check or an approval between.
- An action that can't be undone, such as a push, a post or a merge, is a step of the workflow that calls the skill, after the skill's check passes; never a step of the skill.
- Write for every case the skill will meet: no person, project or date; no name, phrase or example taken from a real case or a test case; and no fixed list of things the output must always hold. What the output holds comes from the caller's inputs.
- Frontmatter: `name` as `[action]-[object]`, the folder's name; a `description` of what it does and when to use it. Then a `# ` title, the name in words.
- Write it as a function. Whoever runs it is "the caller".
- `## In`: each input and what it must contain, not where it comes from. For another skill's output, name that skill and output. Name only skills it uses, never a caller.
- `## Out`: what it returns, where, and its exact headings and line forms.
- In a workflow, `## In` takes the step before's `## Out` as written.
- `## Think`: a list of questions that help the model evaluate the work being done, none mirroring a step. Their answers aren't returned. Leave the section out when there is nothing to ask.
- `## Act`: short imperative steps, a why only where one would be misread.
- The first Act step checks each input against `## In`. It hands a missing one to the skill that makes it, or writes nothing and returns which is missing or short and what it must contain.
- Questions go back to the caller with a pick, and so does anything needing approval.
- Name each subagent's smallest good model, effort and inputs. Start independent steps together.
- No AI judges or graded test cases; workflows are proven end to end by script.
- A reference file: one line a rule, imperative, one term for one thing. Group rules in sections by the work they apply to. Say what holds, never when it started or will change. Over 100 lines, it starts with `## Contents`: each other `##` heading, in order.
