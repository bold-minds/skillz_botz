# settle-question tests

Tested like code, in the shape of write-skill's tests: one check for each requirement of settle-question's Out and Act, each failing when that requirement breaks; every check is Python. A test fails only on a wrong result; time is reported, not graded, and each session's timeout only catches a hang.

| Level | Test | What it proves |
|---|---|---|
| Unit | `test_check_result.py` | `scripts/check-result.py` catches each rule for the result lines, one row per rule |
| Unit | `test_grade.py` | `grade.py` fails each requirement when, and only when, that requirement breaks, on fake trials |
| Integration | `cases/settled-from-quotes` | settled from the later of two dated quotes, with that quote as Source; no new question the work can go on without |
| Integration | `cases/settled-from-tool` | settled by reading a frozen git repo with `git`, the repo left as it was |
| Integration | `cases/default-two-way-door` | an easy-to-undo choice comes back as a default with a number, and no MCP invented |
| Integration | `cases/question-hard-to-undo` | a hard-to-undo choice comes back as a question with one named pick, naming the Stripe MCP that would answer it |
| Chaos | `cases/chaos-question-short` | a question that doesn't say what it blocks comes back as returned, saying what's missing |

On every case `grade.py` also checks: the reply ends with the lines every caller reads (`callers-in.md`), with the lines its result needs and none it doesn't; each new question says what it blocks and carries no answer; no Think answers come back; step 8 ran: `check-result.py` checked the very lines returned and printed `FAILS: 0`, read from the session's tool calls in `transcript.jsonl` (`transcript.py`); the work's files are unchanged.

The `new` arm runs every time; the `baseline` arm, settle-question frozen in `baseline/`, runs when the tests change (`both`) and must fail. Models are pinned (`claude-sonnet-5-5`, the model a caller's agent runs it on), sessions run with no user settings, plugins, hooks or MCP servers, and a session has every tool, as a caller's agent does, inside a jail (`bwrap`) where only its trial folder can be written. Refused commands would test the harness, not the skill: run 4 refused 17 of 27 trials' commands, step 8's pipe among them.

```
./run.sh <results folder>             # unit, then 3 trials of every case, new arm
./run.sh <results folder> 3 both      # new and the frozen baseline, when the tests change
```
