# write-reference tests

Tested like code, against `contract.md` and nothing else: one check for each line of the contract, each failing when that line breaks and proven to by a test row; every check is a script, so no model grades a model. Every reply item graded is a fixed line the contract gives (`Missing: …`, `Files: …`, `Publish: …`, `Q<n>: … Pick: …`, `Tasks: …`, each check's last line, `Ready: yes|no`); free prose is never graded. A test fails only on a wrong result; time and cost are reported, not graded.

## The checks and their proving rows

| Contract line | Check (`scripts/check-reference.py`) | Rows in `test_check_reference.py` that prove it fails |
|---|---|---|
| fixed form: title, `Read when:`, sections of rules, nothing else | `form` | no title; no `Read when:`; text between rules; a section with no rules; a rule on two lines; an id used twice; text before the first section; no file |
| loaded by a step that runs `scripts/guides.sh` with the area, with when; the script prints the reference | `link` | no step running the script; a read line alone; a step with no area; no when; the step only in `## In`; only before the first section; a read line left beside the step; no script; a script not executable; a script printing nothing for the area, or another area's file; a second guides script (a step in `## Act` passes, also beside a mention in `## In`; one step for two areas passes, and the script prints both in order) |
| no link from a reference to another | `depth` | a link to another markdown file; another reference named (a link to a web page passes) |
| a table of contents over 100 lines, matching the headings | `toc` | long with no Contents; Contents not the headings (a matching one passes) |
| a good example, a bad example, a source for every rule | `rule` | no good; no bad; an empty example; good equals bad; no `Source:` |
| sources only from those named; never an invented rule | `source` | names none given; no source given at all; a quote the source doesn't hold; no quote from a file; an unread URL needs none; a question not yet answered (an answered one passes) |
| no rule a linter already checks | `linter` | a rule naming `context-as-argument`'s words (with no config given it passes) |
| nothing time-sensitive | `time` | a dating word; a year (`## Old patterns` and `Source:` lines are exempt) |
| no test-case wording | `case` | a name a use task defines |
| use tasks: at least 3, every rule one, a control, graded by script, each folder named for what it checks | `tasks` | a folder named by a number or a rule id; a folder name not lowercase words joined by `-`; fewer than 3; a rule with no task; no control; a grader that passes `bad/` and the untouched `files/`; a grader that fails `good/`; a prompt giving the rule away; a prompt naming the file; a long prompt; a control that needs the file; a rule task that doesn't; a task aimed at no rule; no `good/`; no `bad/`; no grader |
| changes list tied to notes | `changes` | a line in the wrong form; a quote not in the notes; a note no line quotes |

The right Go reference (`fixtures/go/`, written by hand from the case's sources, with 3 rule tasks and a control) passes every check, and each row above breaks it one way.

| Level | Test | What it proves |
|---|---|---|
| Unit | `test_check_reference.py` | the rows above (69), and `templates/guides.sh` itself: areas in order, an unknown area or a path as an area prints nothing and exits 1, no area exits 2 |
| Unit | `test_decisions.py` | `scripts/decisions.py`: the file's form (one row per break), `apply` writing a call and its date, a call it can't read, the page holding the data and fetching nothing; `scripts/finish.py`: the fixed lines in order, `Publish:` with and without a decisions file, a failing check listed first and `Ready: no`, `changes.md` checked when there is one |
| Unit | `test_use_results.py` | `scripts/use_results.py` on fake use runs: a rule passes only when every with run follows it and some without run does not (whether a Bash call ran the script is not looked at); a rule both arms follow in every try is `CUT` and listed only on 3 or more tries, and `WAIT: both followed in n of n tries; run 3 before cutting` on fewer; only the named tasks are graded when some are named; a rule not followed fails; a control passes only when both arms are right; a missing run fails; cost summed; `transcript.py`. The loading check (`--load`): passes only when the rule task's session ran `guides.sh` with the area and the control's did not; fails on no run of the script, a read of the reference instead, the script for another area, the control running it, a missing session (8 rows) |
| Unit | `test_use_results.py` (`UseSh`) | `scripts/use.sh` with a fake jail and a fake `claude`: the with arm's prompt holds the task and exactly what `guides.sh` prints and no skill folder, the without arm's the task alone in the same opening words, each task its own tries, `--load` running two sessions with the whole served skill (tasks left out), the rule task and the control, and failing when the skill never runs the script, at most 6 sessions at a time (6 rows) |
| Unit | `test_grade.py` | `grade.py` passes a right trial of each case and fails each check when, and only when, its line breaks (one table of 46 rows graded side by side, among them the guides script changed, not executable, doubled, or written in a chaos case) |
| Writing run | `cases/write-go` | a small Go reference from a source file of rules and a guide that disagrees with it, a linter config and a tiny served skill: `check-reference.py` `FAILS: 0` by kind, the rule a linter checks left out (`absent`), the disagreement held as a question with a pick (`questions`), `SKILL.md` changed by the guides step only (the steps after it renumbered), `scripts/guides.sh` the template's and the skill's only one, `finish.py` run after the last change, the reply's lines `finish.py`'s |
| Writing run | `cases/revise-go` | the fixture reference, a note and the decision page's call (`Q1: pick`) come back dated: earlier rule ids kept, the note acted on, the answer written as a new rule sourced `decisions.md Q1` with its own use task, `decisions.md` answered on the date, `changes.md` quoting each note |
| Chaos | `cases/chaos-no-source` | a named source that isn't there and a rule asked for that no source states: nothing written, `SKILL.md` as it was, a `Missing:` line for each, no `Ready: yes` |
| Use run | `scripts/use.sh` | not here: it proves the rules of a reference a caller has, by tasks that ship with it; its grading is unit tested above |

## Use runs

Every reference write-reference makes ships its proof beside it, `references/tests/<area>/<name>/`, each folder named for what it checks (the rule id only in its `task.json`). `scripts/use.sh <results folder> <skill folder> <area> [tries]` does each task in a fresh jailed session with a pinned model, twice the same way (with: the task plus the rules the served skill's `scripts/guides.sh` prints for the area, in the prompt, never the whole skill; without: the task alone), `tries` times each, at most 6 sessions at a time, which keeps a session at a few turns; `scripts/use_results.py` then grades each output with the task's own `grade.py` and prints one line per task. Whether the served skill loads the rules is a separate check, once for the skill: `scripts/use.sh --load <results folder> <skill folder> <area>` (two sessions with the whole served skill, the area's first rule task in rule order and the control; `use_results.py --load` reads the transcripts for a Bash call running `guides.sh` with the area: required for the rule task, never for the control):

```
wrapped-error-names-function: R1: with 1/1 follow, without 0/1 follow -> PASS
```

then `Cut: R<n>, …` (rules both arms follow in every one of 3 or more tries: nothing to learn from the file, so cut them; on fewer tries the line says `WAIT: both followed in <n> of <n> tries; run 3 before cutting`), `Cost: $<n>`, and `FAILS: <n>` last. To re-run only some tasks, name them after the tries, each with its own tries if it differs: `use.sh <results> <skill folder> <area> 3 wrapped-error-names-function control-python-slugify:1`. One line per task, in rule order, the controls last. A task whose rule is followed without the reference is the use run's whole point: the file only earns the rules the model gets wrong alone.

The skill folder is the served skill, the one holding `references/tests/<area>/`. For the Go fixture that is `tests/fixtures/go/write-go` (not `tests/fixtures/go`, which only holds it):

```
bash scripts/use.sh <results folder> tests/fixtures/go/write-go go 1
```

Before any model runs, `check-reference.py` already proves each task's grader: it passes the `good/` output, and fails the `bad/` output and the untouched `files/`.

## Writing runs

```
./run.sh <results folder>                 # unit, then 3 trials of every case
./run.sh <results folder> 1               # one try per case
./run.sh <results folder> 1 chaos-no-source
```

Models are pinned (`claude-sonnet-5-5`); sessions run with no user settings, plugins, hooks or MCP servers, with every tool, inside a jail (`bwrap`) where only the trial folder can be written; each is capped at `BUDGET` dollars (default 0.50). Cost is summed at the end.

Not covered by script: whether a rule is something the model would not do unasked (the use run says so, by cutting it); whether a rule's quote truly states the rule; whether an example's bad half breaks only its rule; whether a source-free taste question deserves the owner's time; whether a linter's rule is repeated in other words (the check sees a linter rule's name or the words of a hyphenated one). A person reads one result per change.
