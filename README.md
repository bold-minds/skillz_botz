# skillz

How to write skills and run them well, plus the two skills that bracket any piece of work.

## Skills

- `write-skill` - write, revise, split or review a skill as a function, inputs in and output back to its caller, using `skill-creator` plus its own rules for skills.
- `check-work` - check work against the skill or skills it followed, from a fresh subagent, and fix every miss before the work is handed on.
- `settle-question` - decide whether to settle a question yourself or return it to the caller with a pick.
- `capture-intent` - before work starts: what is being asked, every element of it, and how each will be met.
- `check-evidence` - before calling anything done: trace the work back to the request and check it, not just say it.

`write-skill` also needs Anthropic's `skill-creator` skill, installed separately.

## Install

```
claude plugin marketplace add bold-minds/skillz_botz
claude plugin install skillz@skillz
```
