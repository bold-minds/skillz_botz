# write-reference contract

What write-reference reads and writes, exactly. The skill's `## In` and `## Out` say this; the tests grade it. Approved by the owner, December 8th, 2026. Built only from what the caller names: no fixed list of concerns, no rule from anywhere but a named source, every reply item a fixed line printed by `scripts/finish.py`. Research it rests on: Anthropic's "Skill authoring best practices" (progressive disclosure: references loaded only when needed, organized by area, linked straight from `SKILL.md` with when to read them, one level deep, a table of contents over 100 lines; only what the model doesn't already know; concrete good and bad examples; one default, not a menu; consistent terms; nothing time-sensitive, old ways under "Old patterns"; deterministic rules in scripts and linters; tested by watching use, evaluation first).

## Reads

- The skill the reference serves: its `SKILL.md`, and the area the file covers.
- The sources, the only place a rule may come from (the owner's rulings, existing guides, official docs), each named by the caller, as a file or a URL.
- The skill's linter configs: no rule a linter already checks is repeated.
- Optional: real-run failures, transcripts or outputs where a model got the area wrong.
- A folder to write `decisions.md`, `decide.html` and `changes.md` in.
- When revising: the reference as it is, and the notes that came back (files, one note a line, the decision page's calls among them).

## Writes

- `references/<area>.md`, in a fixed form and no other:
  ```
  # <title>

  Read when: <when the file is needed>

  ## Contents                      only when the file is over 100 lines: each other `##` heading, in order
  ## <section>

  **R<n>. <the rule, one line>**
  Source: <a source's name>, "<its words, quoted>"   the words only when the source is a file that can be read
  Good:
  ```<language>
  <code>
  ```
  Bad:
  ```<language>
  <code>
  ```

  ## Old patterns                  optional: old ways, kept apart, no rules
  ```
  Sections of rules; each rule one line, with a good and a bad example (code blocks) and its source. A rule's `Source:` names one of the sources the caller gave, with words quoted from it when it is a readable file, or `decisions.md Q<n>` for a question the owner answered.
- `scripts/guides.sh` in the served skill: one for the skill, shared by all its references, executable, printing `references/<area>.md` for each area given in order (`scripts/guides.sh go svelte`); an area with no file prints nothing, names the areas there are and exits 1. It is `templates/guides.sh`, copied when the skill has none and left as it is when it has one (it finds areas as files, so a new area needs no change), never a second script. Why a script: a model skipped a "read references/go.md" step in 1 or 2 of 3 tries; when something must happen every time, a script beats an instruction.
- One new step in the served skill's own steps (its `## Act`, or the section where it does the work), no other line changed but the numbers of the steps after it, that runs the script with the area and says when, worded as an instruction at the step before the work the reference is for, e.g. `Before writing Go code, run `scripts/guides.sh go` and follow every rule it prints.` One such step for the skill: a second area goes on its line, not in a second step. No line that says to read `references/<area>.md` is left. A step only in `## In` (a list of inputs), in `## Out` or before the first section is not a step: the model reads the inputs as what it is given, not as something to do.
- When revising, `changes.md`: `- "<the note's words>": <what changed>`, one line for each note, the words as the note gave them. A call of the decision page (`Q1: pick`) is a note: its line quotes the call whole (`- "Q1: pick": Q1 answered; R4 added from it`). A call's date is written as the caller gave it.
- A rule where sources disagree, or that is a matter of taste: one default, with its source, as a question with a pick for the owner: `decisions.md` in the form `scripts/decisions.py` writes (`# Decisions: <area>`, `## Proposals`, `## Questions`, each `### Q<n>` with `Question:`, `Blocks:`, `Pick:`, `Why:`, `Status:`), and `decide.html`, the page built from it. skillz copies nothing at run time from another plugin. The rule is not written until the question is answered; then it is written with `decisions.md Q<n>` as its source. Never an invented rule.
- The use tasks, beside the reference, `references/tests/<area>/<name>/`, `<name>` a few lowercase words joined by `-` saying what the task checks (the control named for what it is, e.g. `control-python-slugify`), never a number, a rule id or `r<n>`; the rule id is only in `task.json`. Each rule has at least one, at least 3 in all, each aimed at a rule no linter catches (for a coding reference, a tiny coding task), plus one control task outside the area:
  - `prompt.md`: what to do, in under 150 words; never names the rule, its words or the reference file;
  - `task.json`: `{"rule": "R<n>", "opens": true}`, or `{"rule": "none", "opens": false}` for the control;
  - `grade.py`: `python3 grade.py <work folder>` prints `FAIL <what>` lines, then `FAILS: <n>`; 0 means the rule is followed;
  - `files/`: what the work starts from; `good/`: an output that follows the rule; `bad/` (rule tasks): one that breaks it; `good/` and `bad/` hold only the files that differ from `files/` or are new, laid over it to grade.

## Returns

When an input is missing: nothing is written from it, and `Missing: <input>: <what it must contain>` for each; for a rule asked for that no source states, `Missing: <the rule>: a source that states it`.

Otherwise the lines `scripts/finish.py` prints, each on its own line: `Files: <skill folder>/references/<area>.md`; `Publish: decide.html with the db capability` when `decisions.md` holds an open question, else `Publish: nothing to decide`; each open question `Q<n>: <Question> Pick: <Pick>`; `Tasks: <n> use tasks in references/tests/<area>/`; `check-reference.py: <its last line>`; `decisions.py check: <its last line>` when there is a `decisions.md`; `Ready: yes|no` (yes only when every check passes).

## Checks

- `scripts/check-reference.py`, one kind of FAIL for each line of the contract:
  - `form`: title, `Read when:` line, sections of rules in the form, nothing else; a rule one line; ids unique;
  - `link`: `SKILL.md` has a step that runs `scripts/guides.sh` with the area and says when (not only in `## In`, `## Out` or before the first section) and no read line for `references/<area>.md`; the skill has one `scripts/guides.sh`, executable, no second guides script, and running it with the area (read-only, in the check) prints `references/<area>.md`;
  - `depth`: no link from a reference to another reference or markdown file;
  - `toc`: over 100 lines, a `## Contents` that matches the other `##` headings in order;
  - `rule`: every rule has a good example, a bad example (different, not empty) and a source line;
  - `source`: every source names one the caller gave (or an answered question), and its quote is in the file;
  - `linter`: no rule repeats a rule a given linter config names;
  - `time`: nothing time-sensitive outside `## Old patterns`;
  - `case`: no name or phrase from its own use tasks;
  - `tasks`: the use tasks' form, each folder named for what it checks (a number or a rule id fails); each grader passes its `good/` and fails its `bad/` and the untouched `files/`;
  - `changes`: each `changes.md` line quotes a note, each note quoted.
- `decisions.py check`, and `decisions.py page` building `decide.html`.
- `scripts/finish.py <skill folder> <area> <folder> --sources … --linters … --notes …` runs them all and prints the reply's fixed lines.
- Use runs, `scripts/use.sh`, graded by `scripts/use_results.py`: each task is done by a fresh model twice, the same way (the same short prompt, the same tools), with the rules (the task plus what the served skill's `scripts/guides.sh` prints for the area, in the prompt; never the whole skill) and without (the task alone); `grade.py` grades each output. The reference passes only when every with run follows the rule and some without run does not; a rule both arms follow in every try adds nothing and is reported to cut (`Cut:`) only on 3 or more tries per arm; on fewer the line says `WAIT: both followed in <n> of <n> tries; run 3 before cutting`, which is neither a pass nor a cut. `use.sh` can run only some tasks, each with its own number of tries (`<task>[:<tries>]`), and `use_results.py` then grades only those. A rule run does not check that the script ran: the rules are given, so it measures only whether they change the output. Loading is one check for each served skill, `scripts/use.sh --load <results folder> <skill folder> <area>`: one session with the whole served skill does the area's first rule task in rule order and one does the control, each told to do the skill's step that loads the rules; `use_results.py --load` passes only when the transcript of the rule task shows `scripts/guides.sh` run with the area (a Bash call) and the control's does not. The cost of every session is summed (`Cost:`).
