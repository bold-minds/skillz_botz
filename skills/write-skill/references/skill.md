# A good skill

- One job that makes one thing, small enough to come out right in one go, in as few words as it needs. Keep only what the model wouldn't do unasked; move a fixed format into a script.
- Split off a part that stands alone, needs another model or fresh context, can run alongside, serves another skill, or needs a check or an approval between.
- An action that can't be undone, such as a push, a post or a merge, is a step of the workflow that calls the skill, after the skill's check passes; never a step of the skill.
- Write for every case the skill will meet: no person, project or date; no name, phrase or example taken from a real case or a test case; and no fixed list of things the output must always hold. What the output holds comes from the caller's inputs.
- Write it as a function. Whoever runs it is "the caller", a person or another skill. The person all the work is for is "the owner": their words, likes and approvals are never "the caller's".
- The frontmatter is this, in this order, then a `# ` title, the name in words:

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

- `arguments` names the inputs, each a path or a short value, in order; `[]` when it takes none. `out` is the folder the skill writes in, and it writes nowhere else unless `## In` names the place, but for the temporary file its check reads; no other input is that folder. A skill that only replies has no `out`.
- The caller gives inputs as `<input>=<value>`, on one line when no value holds a space, else a line each; `<input>=` is none. Never write `$` before an input's name, a number or `ARGUMENTS`: Claude Code fills those in, and what the caller gave no longer arrives whole.
- `## In`: a table, `Input` and `What it must hold`, one row an input, its name in backticks: what it must contain, not where it comes from. For another skill's output, name that skill and output. Name only skills it uses, never a caller.
- `## Out`: the skill replies in one of three ways, and with nothing else:
  - The output, in its exact form. Where it writes files, a line for each, `Wrote: <path>`, or `Page: <path>` for a page to look at. With it, a line for each choice it made that nobody gave: `Took: <what it chose>. Why: <why>`. When there is rightly nothing to do, one fixed line that says so.
  - `Missing: <input>: <what it must hold>`, a line for each input that is missing or short, and nothing written.
  - `Q<n>: <question> Pick: <pick>`, a line for each thing it can't settle or that needs approval, alone or under the output. The caller answers as `Q<n>: <answer>`, and the skill goes on and replies again. Where it writes files, the questions are also in `open-<output>.json` beside them until all are answered: `{"title": "<the work>: <the output>", "questions": [{"id": "Q1", "question": "<question>", "pick": "<pick>", "why": "<why>"}]}`.
- A skill that may reply with questions has an Act step for them, before it replies: run `/skillz:settle-question` on each, with a line each for `question=`, what must be chosen and what the work can't do until it is, `work=` and `words=`. `settled`: use the answer. `default`: use it, and reply `Took: <the answer>. Why: <the why>`. `question`: ask it, with the pick given. `returned`: add what its `Lacks:` line names, and run it once more. Run a `New question:` it gives once too, when the output depends on it, and none that those give. When it can't run, or returns a question twice, ask the question with a pick of your own. What only the owner can say goes straight to them: what they meant, what to drop, what they like, an approval. The settle-question skill itself has no such step.
- A skill whose output the owner reviews ships a `page.html`, has an Act step that runs `make-page` on what it wrote, and names the result `Page: <path>`.
- In a workflow, `## In` takes the step before's `## Out` as written.
- `## Think`: a list of questions that help the model evaluate the work being done, none mirroring a step. Their answers aren't returned. Leave the section out when there is nothing to ask.
- `## Act`: short imperative steps, a why only where one would be misread.
- The first Act step checks each input against `## In`. When one is missing or short it writes nothing and replies `Missing:`.
- Name each subagent's smallest good model, effort and inputs. Start independent steps together.
- No AI judges or graded test cases; workflows are proven end to end by script.
- A skill that other skills run in the middle of their work, and wait for, runs apart: it has `context: fork` and `background: false` in place of `hooks`. Claude Code runs no hook for it, so its last Act step is all that runs its check.
- A skill that only starts a workflow in the caller's own session has `metadata: {starts: <the workflow's file, from the plugin's root>}` in place of `model`, `effort` and `hooks`, and no check.
- A reference file: one line a rule, imperative, one term for one thing. Group rules in sections by the work they apply to. Say what holds, never when it started or will change. Over 100 lines, it starts with `## Contents`: each other `##` heading, in order.
