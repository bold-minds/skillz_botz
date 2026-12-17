# Changelog

## 2.0.1 - 2026-12-17

- `/review-page` updates a changed screen where it is on the whiteboard, instead of only adding new elements beside the old.
- Its check also holds that `Kept:` names each entry kept this time, and no approval.

## 2.0.0 - 2026-12-16

skillz is written anew. A skill is written from the owner's words, checks its own work, and keeps what the owner says about it.

- `/write-skill out=<folder> [sources=<folder>]` writes a skill from the owner's words, or rewrites an old one from itself, with or without words to change it. The words go in any `.md` or `.txt` file of the working folder, `<plugin>/.sources/<name>` unless `sources` names another.
- Every sentence, and every rule an old script enforces, is ruled teach, check or drop. A dropped one is listed in `dropped.md` with its reason and a pick, and an old rule about the steps Claude took is always dropped.
- What several rows say is said once in the new skill. Two old rules that contradict each other are asked about, and the owner's words win over both.
- The working folder keeps the old skill as it was, each row and its ruling, so a later run changes only what new or changed words ask for. A sentence taken out of the words is taken out of the skill.
- An old script or other file that the new skill still uses stays as it was. Every `tests/` folder of the old skill is left out, and the files in it counted.
- `/settle-question` tries to settle a question from the owner's words, the work, other files and the installed tools, and hands back an answer, a default, or one pick for the owner. A written skill runs it on each question it would ask.
- A written skill that other skills run in the middle of their work runs apart, with no hook; its last step runs its check.
- A written skill makes one thing. An action that can't be undone is left to the workflow that calls the skill, with a question.
- A written `SKILL.md` has a title, then In, Out, Think when there is something to ask, and Act. The rules of one area of the work go in `references/<area>.md`, read only when the work needs them.
- A written skill replies with its output, `Missing:` lines or questions with picks, and verifies itself: a `Stop` hook runs its check and sends a broken reply back once. The check runs a linter where one decides a rule, and runs on the library `skill_check`, at a pinned version. Its unit tests are cases in `tests/check_<output>.json`, at least one for every rule, with no code beside them.
- A check that fails goes back to Claude until two rounds in a row bring the number of broken rules to no new low, so a long skill comes through whole. The run ends with what is left to ask.
- `tools/call_skill.py` runs any skill's steps from its `skill.json`, where an input may have a `default`.
- `make-page` turns a skill's JSON and its small template into one page the owner reads and comments on, every page in one look. `make-page questions.html` makes the page of questions, where the owner agrees or disagrees with each pick, adds notes, and it saves by itself.
- `words` keeps what the owner says in their exact words, in `words.json`: `add` keeps it, and `notes` gives one step's comments and answers. `approve` keeps an approval of files and folders as they were shown, and `approved` says whether it still stands, was taken back, or names what changed since.
- `/review-page` shows the owner what a skill made, and keeps what they decide in their exact words: their comments on a whiteboard, their answers on a form of questions, and what they say in the session about any other page, where a change is talked through with everything else it touches.
- `/sort-words` sorts everything the owner said into what they want now, what they ruled out and what they replaced, in `wants.json`, so later steps build only from what stands. Run again, it sorts only what is new, keeps all that stood before, and asks the owner when two things they said can't both stand.
