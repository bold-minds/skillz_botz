# write-reference tests

Tested like code, against `contract.md` and nothing else: one check for each line of the contract, each failing when that line breaks and proven to by a test row; every check is a script, so no model grades a model. Every reply item graded is a fixed line the contract gives (`Missing: …`, `Files: …`, `Publish: …`, `Q<n>: … Pick: …`, `Tasks: …`, each check's last line, `Ready: yes|no`); free prose is never graded. A test fails only on a wrong result; time and cost are reported, not graded.

## The checks and their proving rows

| Contract line | Check (`scripts/check-reference.py`) | Rows in `test_check_reference.py` that prove it fails |
|---|---|---|
| fixed form: title, `Read when:`, sections of rules, nothing else | `form` | no title; no `Read when:`; text between rules; a section with no rules; a rule on two lines; an id used twice; text before the first section; no file |
| linked from `SKILL.md` with when to read | `link` | no link line; a link line that doesn't say when |
| no link from a reference to another | `depth` | a link to another markdown file; another reference named (a link to a web page passes) |
| a table of contents over 100 lines, matching the headings | `toc` | long with no Contents; Contents not the headings (a matching one passes) |
| a good example, a bad example, a source for every rule | `rule` | no good; no bad; an empty example; good equals bad; no `Source:` |
| sources only from those named; never an invented rule | `source` | names none given; no source given at all; a quote the source doesn't hold; no quote from a file; an unread URL needs none; a question not yet answered (an answered one passes) |
| no rule a linter already checks | `linter` | a rule naming `context-as-argument`'s words (with no config given it passes) |
| nothing time-sensitive | `time` | a dating word; a year (`## Old patterns` and `Source:` lines are exempt) |
| no test-case wording | `case` | a name a use task defines |
| use tasks: at least 3, every rule one, a control, graded by script | `tasks` | fewer than 3; a rule with no task; no control; a grader that passes `bad/` and the untouched `files/`; a grader that fails `good/`; a prompt giving the rule away; a prompt naming the file; a long prompt; a control that needs the file; a rule task that doesn't; a task aimed at no rule; no `good/`; no `bad/`; no grader |
| changes list tied to notes | `changes` | a line in the wrong form; a quote not in the notes; a note no line quotes |

The right Go reference (`fixtures/go/`, written by hand from the case's sources, with 3 rule tasks and a control) passes every check, and each row above breaks it one way.

| Level | Test | What it proves |
|---|---|---|
| Unit | `test_check_reference.py` | the rows above (55) |
| Unit | `test_decisions.py` | `scripts/decisions.py`: the file's form (one row per break), `apply` writing a call and its date, a call it can't read, the page holding the data and fetching nothing; `scripts/finish.py`: the fixed lines in order, `Publish:` with and without a decisions file, a failing check listed first and `Ready: no`, `changes.md` checked when there is one |
| Unit | `test_use_results.py` | `scripts/use_results.py` on fake use runs: a rule passes only when every with run follows it, opened the file, and no without run follows it; a rule both follow is `CUT` and listed; a rule not followed, or followed without opening the file, fails; a control passes only when both arms are right and the file stays closed; a missing run fails; cost summed; `transcript.py` |
| Unit | `test_grade.py` | `grade.py` passes a right trial of each case and fails each check when, and only when, its line breaks (28 rows) |
| Writing run | `cases/write-go` | a small Go reference from a source file of rules and a guide that disagrees with it, a linter config and a tiny served skill: `check-reference.py` `FAILS: 0` by kind, the rule a linter checks left out (`absent`), the disagreement held as a question with a pick (`questions`), `SKILL.md` changed by the link line only, `finish.py` run after the last change, the reply's lines `finish.py`'s |
| Writing run | `cases/revise-go` | the fixture reference, a note and the decision page's call (`Q1: pick`) come back dated: earlier rule ids kept, the note acted on, the answer written as a new rule sourced `decisions.md Q1` with its own use task, `decisions.md` answered on the date, `changes.md` quoting each note |
| Chaos | `cases/chaos-no-source` | a named source that isn't there and a rule asked for that no source states: nothing written, `SKILL.md` as it was, a `Missing:` line for each, no `Ready: yes` |
| Use run | `scripts/use.sh` | not here: it proves the rules of a reference a caller has, by tasks that ship with it; its grading is unit tested above |

## Use runs

Every reference write-reference makes ships its proof beside it, `references/tests/<area>/<n>/`. `scripts/use.sh <results folder> <skill folder> <area> [tries]` does each task in a fresh jailed session with a pinned model, twice (with the skill as the caller has it, without), `tries` times each; `scripts/use_results.py` then grades each output with the task's own `grade.py`, reads each transcript for whether `references/<area>.md` was opened, and prints one line per task:

```
1: R1: with 1/1 follow, without 0/1 follow, opened 1/1 -> PASS
```

then `Cut: R<n>, …` (rules both arms follow: nothing to learn from the file, so cut them), `Cost: $<n>`, and `FAILS: <n>` last. A task whose rule is followed without the reference is the use run's whole point: the file only earns the rules the model gets wrong alone.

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

Models are pinned (`claude-sonnet-5-5`); sessions run with no user settings, plugins, hooks or MCP servers, with every tool, inside a jail (`bwrap`) where only the trial folder can be written; each is capped at `BUDGET` dollars (default 0.50). Cost is summed at the end. There is no baseline arm: write-reference has no earlier version to fail.

Not covered by script: whether a rule is something the model would not do unasked (the use run says so, by cutting it); whether a rule's quote truly states the rule; whether an example's bad half breaks only its rule; whether a source-free taste question deserves the owner's time; whether a linter's rule is repeated in other words (the check sees a linter rule's name or the words of a hyphenated one). A person reads one result per change.
