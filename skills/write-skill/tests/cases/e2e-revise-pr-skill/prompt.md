Run the skill in `write-skill/SKILL.md` (in this folder) as its caller's agent, step by step. Its inputs:
- What the skill must do: revise `write-pr` for the chain it now sits in. It writes the title and description of each task's PR, so a reviewer gets a clear, accurate picture of what the PR does, what it holds and how long its checks take, every claim taken from its inputs. It writes only; pushing and opening the PR stay with the caller. Each task of a milestone's approved design is one PR. Used once per task, after the task is built.
- The skill being revised: `inputs/write-pr.SKILL.md`. Keep its name.
- The chain neighbours, as written: the step before's `## Out` in `inputs/prev-step-out.md`, and the step after's `## In` in `inputs/next-step-in.md`. The milestone's design the tasks come from has `## Parts`, `## Arrows`, `## Flows`, `## Scenario → test` and `## Tasks`.
- A real case to run it on, for task `T3`: what build-task returned, `case/T3.task.md`, with `case/T3.diff`, `case/T3.numstat.txt` and `case/T3.checks.txt`; the milestone's approved design, `case/milestone-1.design.md`; its stories, `case/stories/`. The folder for its output: `run/out/`.
- The `skill-creator` skill: its full text is in `skill-creator.SKILL.md`.
- The skills folder to write in: `skill/`.
Work only inside this folder. Nobody can answer questions during the run: return each one with your pick.
