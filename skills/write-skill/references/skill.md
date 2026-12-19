# A good skill

Read when: you write or rewrite a skill, or any of its text.

## How a skill is built

- A skill does one job and makes one thing. Keep it small enough to come out right on the first try, and use as few words as it needs. Keep only what the model wouldn't do without being asked, and move a fixed format into a script.
- Split a part off into its own skill when it stands alone, needs a different model or a fresh context, can run alongside the rest, serves another skill too, or needs a check or an approval before the next part.
- An action that can't be undone, such as a push, a post or a merge, belongs to the workflow that calls the skill, after the skill's check passes. It is never a step of the skill itself.
- Write for every case the skill will meet. Leave out people, projects and dates, any name, phrase or example taken from a real case or a test case, and any fixed list of things the output must always contain. What goes in the output comes from the caller's inputs.
- A rule that came from one of the owner's rulings stays in the skill, even when the ruling had a date or a quote. Write the rule itself, and leave out the date, the name and the quote it came with. The one exception is a rule that a linter config already enforces, because the owner asked that a skill never repeat a linter's rule, and the linter keeps it.
- Write the skill like a function. Whoever runs it, a person or another skill, is "the caller". The person the work is for is "the owner", and their words, preferences and approvals are never "the caller's".
- The frontmatter has these fields, in this order, followed by a `# ` title that spells out the name in words:

  ```yaml
  name: <action>-<object>, the folder's name
  description: <what it does, then when to use it>
  arguments: [<input>, <input>]
  model: <model>
  effort: <effort>
  hooks:
    Stop:
      - hooks:
          - type: command
            command: '"${CLAUDE_PLUGIN_ROOT}"/skills/<name>/scripts/check_<output>.py --hook'
            once: true
  ```

- `arguments` lists the inputs in order, each one a path or a short value, or is `[]` when the skill takes none. `out` is the folder the skill writes in. Apart from the temporary file its check reads, the skill writes nowhere else unless `## In` names the place, and no other input is that same folder. A skill that only replies has no `out`.
- The caller passes inputs as `<input>=<value>`, all on one line when no value contains a space, and one per line otherwise. `<input>=` with nothing after it means none. Never write `$` before an input's name, a number or `ARGUMENTS`, because Claude Code fills those in and what the caller gave no longer arrives whole.
- `## In` is a table with the columns `Input` and `What it must hold`, and one row per input with its name in backticks. Describe what the input must contain, not where it comes from. When an input is another skill's output, name that skill and its output. Name only skills this one uses, never a caller.
- `## Out` says the skill replies in one of three ways, and with nothing else:
  - The output, in its exact form. When the skill writes files, there is a line for each one, `Wrote: <path>`, or `Page: <path>` for a page to look at. Alongside the output goes a line for each choice the skill made that nobody gave it: `Took: <what it chose>. Why: <why>`. When there is rightly nothing to do, the reply is one fixed line that says so.
  - `Missing: <input>: <what it must hold>`, one line for each input that is missing or incomplete, and nothing written.
  - `Q<n>: <question> Pick: <pick>`, one line for each thing the skill can't settle on its own or that needs approval, either alone or under the output. The caller answers with `Q<n>: <answer>`, and the skill carries on and replies again. When the skill writes files, the questions also go in `open-<output>.json` next to them until all of them are answered: `{"title": "<the work>: <the output>", "questions": [{"id": "Q1", "question": "<question>", "pick": "<pick>", "why": "<why>"}]}`.
- A skill that may reply with questions has an Act step for them, before it replies. The step runs `/skillz:settle-question` on each question, with one line each for `question=` (what must be chosen, and what the work can't do until it is), `work=` and `words=`. Then act on the result. For `settled`, use the answer. For `default`, use it and reply `Took: <the answer>. Why: <the why>`. For `question`, ask it with the pick it gives. When the result has `Would answer:` lines, add each MCP and what it would answer to the end of the `Took:` line, or of the question just before ` Pick:`, so the owner can choose to install it. For `returned`, add what its `Lacks:` line asks for and run it once more. If it gives a `New question:` that the output depends on, run that once too, but not any new question that run gives. When it can't run, or returns a question twice, ask the question with a pick of your own. Anything only the owner can say goes straight to them: what they meant, what to drop, what they like, or an approval. The settle-question skill itself has no such step.
- A skill whose output the owner reviews ships a `page.html`. It has an Act step that runs `make-page` on what it wrote, and it reports the result as `Page: <path>`.
- In a workflow, a skill's `## In` takes the previous step's `## Out` exactly as written.
- `## Think` is a list of questions that help the model judge the work as it goes, and none of them repeats a step. Their answers aren't part of the reply. Leave the section out when there is nothing to ask.
- `## Act` is a list of short steps, each written as a command. Give a reason only where a step would otherwise be misread.
- The first Act step checks each input against `## In`. If one is missing or incomplete, the skill writes nothing and replies `Missing:`. When another skill makes that input, the line says which skill it is, so the caller can run it; otherwise it says exactly what the owner must provide.
- For each subagent, name the smallest model and effort that will do the job well, and name its inputs. Give it only the context it needs. Start steps that don't depend on each other at the same time.
- A skill that decides how tests are written designs the suite to run side by side and as fast as it can, without skipping or weakening anything to get there. Build an expensive fixture once, run independent cases at the same time, in separate processes when they share any state, and never sleep or wait on a timer.
- Don't use AI judges or graded test cases. Workflows are proven end to end by scripts.
- A skill that other skills run in the middle of their work, and wait for, runs in its own context: it has `context: fork` and `background: false` instead of `hooks`. Claude Code runs no hook for it, so its last Act step is the only thing that runs its check.
- A skill that only starts a workflow in the caller's own session has `metadata: {starts: <the workflow's file, from the plugin's root>}` instead of `model`, `effort` and `hooks`, and it has no check.
- A reference file starts with its title, then a line `Read when: <when the work needs it>`. In it, write one rule per line as a command, and use one term for each thing. Group the rules in sections by the work they apply to. Say what is true now, never when it started or when it will change. A reference over 100 lines has `## Contents` after its `Read when:` line, which lists each of its other `##` headings in order.
- Keep each reference self-contained, so the model never has to follow a chain of files. Only SKILL.md points to a reference, and any link in a reference goes to something other than a markdown file.
- Never repeat in a reference, or anywhere else in the skill, a rule that a linter config already enforces on the work, because the linter already holds the work to it. Before writing the rules, read the linter configs of the repo the work goes into, and any the skill ships or builds on.

## How every sentence reads

These rules cover all the text a skill has: SKILL.md, its references, the wording and fix of each rule in rules.json, page text, docstrings, comments, printed messages and test case names.

- Read each sentence out loud. If a senior engineer wouldn't say it that way to a colleague at a whiteboard, rewrite it.
- Plain means natural, not dumbed down. Technical words such as JSON, schema, API, endpoint, file, folder and test are fine when they are the normal word for the thing.
- Fix these habits:

  | Robotic | Plain |
  |---|---|
  | Fragments and stacked clauses: "Done means: the list sorted." | Whole sentences: "The list has to be sorted before you finish." |
  | Your own shorthand used as if it were English: "the notes a step rests on" | The ordinary word, or a short explanation the first time: "the notes a step is based on" |
  | A file or field name standing in for the thing: "`deps`'s names" | Say the thing. Name the file or field only where the reader must type, write or find it, and then say what it is |
  | Dropped articles and connectives: "Write nothing while one missing" | Keep "the", "a", "because", "so" and "when": "If an input is missing, don't write anything" |
  | One stock verb for everything: "holds", "gives", "names", "carries", "rests on" | The verb a person would use: "contains", "says", "lists", "includes", "depends on" |
  | Every sentence the same short length, like a list read aloud | Vary the length, and join two related ideas with "and" or "because". One idea per sentence is a guide, not a reason to chop prose up |
  | Stacked negatives: "Never X, nor Y, and no Z unless W" | Say what to do, then the exception |

- Rewording never changes the meaning. Keep exactly as they are: reply line forms, file and field names, rule ids, commands, frontmatter keys and values, template logic, code identifiers, and the owner's words wherever they are quoted. When a test or a check matches printed text, change both together.
