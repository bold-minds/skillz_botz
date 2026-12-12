---
name: write-reference
description: Write or revise one reference file for a skill, the rules of one area (a language, a tool, a kind of output) taken only from the sources the caller names, each rule with a good and a bad example and its source, loaded by the skill it serves running its scripts/guides.sh for the area, plus tiny tasks that prove each rule is worth keeping. Use whenever a skill gains, changes or drops a reference file, or a rule set a skill leans on is written down.
---

# Write reference

## In
- The skill the reference serves: its folder, holding `SKILL.md`.
- The area the file covers: a short lowercase name; the file is `references/<area>.md`.
- The sources: each a file or a URL, named by the caller (the owner's rulings, existing guides, official docs). The only place a rule may come from.
- The skill's linter configs, as files, when it has any.
- Optional: real-run failures, transcripts or outputs where a model got the area wrong.
- A folder to write `decisions.md`, `decide.html` and `changes.md` in.
- When revising: the reference as it is, and the notes that came back, as files, one note a line. The decision page's calls (`Q<n>: <pick>`) are notes too: each call is a line in a notes file, a date comes with them, and every notes file goes to `--notes`.

## Out
- `<skill folder>/references/<area>.md`, in this form:

  ~~~
  # <title>

  Read when: <when the file is needed>

  ## Contents                      only when over 100 lines: each other `##` heading, in order
  ## <section>

  **R<n>. <the rule, one line>**
  Source: <a source's name>, "<its words, quoted>"
  Good:
  ```<language>
  <code>
  ```
  Bad:
  ```<language>
  <code>
  ```

  ## Old patterns                  optional: old ways, kept apart, no rules
  ~~~
- `<skill folder>/scripts/guides.sh`: one for the skill, shared by all its references, executable; `scripts/guides.sh go svelte` prints `references/go.md` then `references/svelte.md`. `templates/guides.sh` is it: copy it when the skill has none, leave an existing one as it is (it finds each area as a file in `references/`, so a new area needs no change to it), never write a second script.
- One step in the `## Act` of `<skill folder>/SKILL.md` (or the section where it does the work) that runs the script for the area, with when, worded as an instruction at the step before the work the reference is for, such as `Before writing Go code, run `scripts/guides.sh go` and follow every rule it prints.` One such step for the whole skill: a later area goes on that step's line (`Before the work, run `scripts/guides.sh <areas the task touches>` and follow every rule it prints. Areas: go (Go code), svelte (components).`). Never a line that says to read `references/<area>.md`: a model skips a read line, and runs a script. Never only in `## In`, a list of inputs.
- `<skill folder>/references/tests/<area>/<name>/`, the use tasks. `<name>` is a few lowercase words joined by `-` saying what the task checks (`wrapped-error-names-function`; the control named for what it is, `control-python-slugify`), never a number, a rule id or `r<n>`: the rule id goes only in `task.json`. Each holds `prompt.md`, `task.json` (`{"rule": "R<n>", "opens": true}`, or `{"rule": "none", "opens": false}` for the control), `grade.py`, `files/`, `good/` and `bad/`. `files/` is what the work starts from; `good/` (follows the rule) and `bad/` (breaks it) hold only the files that differ from `files/` or are new, laid over it to grade. `python3 grade.py <work folder>` prints `FAIL <what>` lines, then `FAILS: <n>`; `0` means the rule is followed.
- `<folder>/decisions.md` and `<folder>/decide.html`, built by `scripts/decisions.py`: one `### Q<n>` for each rule where sources disagree or the sources leave a matter of taste, with one default as its `Pick:` and the source it comes from in `Why:`. The rule itself is not written until the question is answered.
- When revising, `<folder>/changes.md`: `- "<the note's words>": <what changed>`, one line for each note.
- Returned: the lines `scripts/finish.py` prints. When an input is missing, nothing for it is written and the reply holds `Missing: <input>: <what it must contain>`; for a rule asked for that no source states, `Missing: <the rule>: a source that states it`.

## Think
- Would the model do this unasked? A rule it already follows adds nothing; the use run will say so.
- Does a source state the rule, in words I can quote? If not, it is not a rule.
- Does another source say otherwise, or is the choice only taste? Then it is a question, not a rule.
- Does a linter config already check it?
- Is each thing called the same word everywhere in the file?
- Is the file needed on every use of the skill, or only for one kind of work? The script step says which.
- Does a real-run failure show a rule missing, or one that is unclear?

## Act
1. Check each input against `## In`. A source that can't be read, or none given, writes nothing from it: return its `Missing:` line. Stop when nothing is left to write from.
2. Read the skill's `SKILL.md`, the linter configs, then every source in full.
3. List each rule a source states, with the source and a quote from it. Leave out what a linter config checks and what the model follows unasked. Where sources disagree, or a rule is only taste, add a question to `decisions.md` with one default and its source; with `scripts/decisions.py page`, build `decide.html`. Use a source only for what it says: never write a rule none states.
4. Write `references/<area>.md` in the form above. One line a rule, imperative, one term for one thing. Group rules in sections by the work they apply to. Examples are small and real; the bad one breaks only that rule. Say what holds, never when it started or will change; an old way goes under `## Old patterns`.
5. Make the reference load by script. When the skill has no `scripts/guides.sh`, copy `templates/guides.sh` there (`cp`, keeping it executable); when it has one, change nothing in it. Add the step to `SKILL.md` as one new step in `## Act`, placed just before the step that does the work the reference is for, worded as an instruction that says when to run the script (`Before writing <area> code, run `scripts/guides.sh <area>` and follow every rule it prints.`); when the skill already has that step, add the area to its line instead, and add no second step. Number the steps after a new one again, and replace a read line or a link line for `references/<area>.md` (also one only in `## In`) with this step. Leave every other line of `SKILL.md` as it is: do not rewrite a step to hold it.
6. For each rule write at least one use task, three in all, each aimed at a rule no linter catches; and one control task outside the area. Name each task's folder for what it checks, as `## Out` says. A task is tiny, its prompt never names the rule or the file, and its `grade.py` checks the produced output on the rule alone. `good/` is an output that follows the rule, `bad/` one that breaks it, each only the files that differ from `files/`, what the work starts from.
7. Revising: keep each rule's id and change only what a note asks, taking a new rule's number from the highest; take an answered question's answer as the rule, its source `decisions.md Q<n>`; write `changes.md`: one line for each note, the words of the note quoted as it came, each call too (`- "Q1: pick": Q1 answered; R4 added from it`). Write a call's date as the caller gave it (`decisions.py apply`'s last argument), never reformatted.
8. Run `python3 <this SKILL.md's folder>/scripts/finish.py <skill folder> <area> <folder> --sources <the sources> --linters <the configs> --notes <every notes file, the calls' file too>` until it prints `Ready: yes`; fix each FAIL it lists.
9. Return the lines it prints. Proving the rules needs model runs that cost money, so leave them to the caller: `scripts/use.sh` (it gives the with arm the task and the rules `scripts/guides.sh` prints, the without arm the task alone, and measures whether the rules change the output), which cuts a rule only when both arms follow it in every one of 3 or more tries (fewer tries print `both followed in <n> of <n> tries; run 3 before cutting`), and can run only some tasks; and `scripts/use.sh --load` (once for the served skill: that its guides step runs `scripts/guides.sh` with the area for a task in the area, and not for the control).
