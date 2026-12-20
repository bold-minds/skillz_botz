# Changelog

## Unreleased

- Every pull request starts from the same description: Why, the issue it closes, What and How to check.

## 2.0.1 - 2026-12-17

- `/review-page` now updates a changed screen in place on the whiteboard, instead of only adding new elements next to the old ones.
- Its check also makes sure that `Kept:` lists each entry saved this time, and no approval.

## 2.0.0 - 2026-12-16

skillz is rewritten from scratch. A skill is now written from the owner's words, checks its own work, and records what the owner says about it.

- `/write-skill out=<folder> [sources=<folder>]` writes a new skill from the owner's words, or rewrites an existing one from what it already says, with or without the owner's words on what to change. The words go in any `.md` or `.txt` file in the working folder, which is `<plugin>/.sources/<name>` unless `sources` gives another.
- Every sentence, and every rule an old script enforces, is ruled teach, check or drop. A dropped one is listed in `dropped.md` with its reason and a pick. An old rule about the steps Claude took is always dropped.
- When several rows say the same thing, the new skill says it once. When two old rules contradict each other, the owner is asked, and the owner's words win over both.
- The working folder keeps a copy of the old skill as it was, and each row with its ruling, so a later run changes only what new or changed words ask for. A sentence removed from the owner's words is removed from the skill.
- An old script or other file that the new skill still uses is kept unchanged. Every `tests/` folder of the old skill is left out, and the run counts the files in it.
- `/settle-question` tries to settle a question from the owner's words, the work, other files and the installed tools, and returns an answer, a default, or a question for the owner with one pick. A written skill runs it on every question it would ask.
- A written skill that other skills run in the middle of their work runs in a separate context, with no hook, so its last step runs its check.
- A written skill makes one thing. An action that can't be undone is left to the workflow that calls the skill, with a question.
- A written `SKILL.md` has a title, then the sections In, Out, Think (when there is something to ask), and Act. The rules for one area of the work go in `references/<area>.md`, which is read only when the work needs it.
- A written skill replies with its output, `Missing:` lines, or questions with picks, and it verifies its own work: a `Stop` hook runs its check and sends a broken reply back once. The check runs a linter wherever one can decide a rule, and is built on a pinned version of the `skill_check` library. Its unit tests are cases in `tests/check_<output>.json`, at least one for every rule, with no test code alongside them.
- When a check fails, its output goes back to Claude until two rounds in a row fail to bring the number of broken rules to a new low, so even a long skill gets fixed all the way through. The run ends with the questions that are still open.
- `tools/call_skill.py` runs any skill's steps from its `skill.json`, where an input may have a `default`.
- `make-page` turns a skill's JSON and its small template into a single page the owner reads and comments on, and every page has the same look. `make-page questions.html` makes the questions page, where the owner agrees or disagrees with each pick and adds notes, and everything saves automatically.
- `words` records what the owner says, in their exact words, in `words.json`. `add` saves an entry, and `notes` lists one step's comments and answers. `approve` saves an approval of files and folders as they were shown, and `approved` says whether the approval still stands, was taken back, or which files changed since.
- `/review-page` shows the owner what a skill made and records what they decide, in their exact words: their comments on a whiteboard, their answers on a questions form, and what they say in the session about any other page, where a change is discussed along with everything else it affects.
- `/sort-words` sorts everything the owner said into what they want now, what they ruled out and what they replaced, in `wants.json`, so later steps build only on what is still current. When run again, it sorts only what is new, keeps everything that was current before, and asks the owner when two things they said can't both stand.
