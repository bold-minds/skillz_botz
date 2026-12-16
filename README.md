# skillz

Skills for writing skills that check their own work, and the pieces any workflow of skills shares:

- `write-skill` writes a skill from the owner's words, or rewrites an old one from itself.
- `settle-question` settles a question before it reaches the owner, or hands it back with one pick.
- `review-page` shows the owner what a skill made, and keeps what they decide, in their exact words.
- `sort-words` sorts all the owner said into what stands now.
- `make-page` makes the page the owner reads, and the form where they answer questions.
- `words` keeps the owner's words and approvals, and knows whether an approval still stands.
- `skill_check` is the library every written skill's check runs on.

Each is used by hand, one at a time, as the sections below say.

## How a skill is built here

- A skill's `SKILL.md` teaches how to do the work: the method, the judgment calls, which tool to use, and examples.
- A rule that a script or linter can decide from the output is a check, and never a sentence in `SKILL.md`, except what the check holds the output to: `## Out` states it once, so the output comes out right the first time, and no step repeats it. Each check has a unit test, with a broken output for every rule that it must fail.
- A skill makes one thing. An action that can't be undone, such as a push, a post or a merge, is a step of the workflow that calls the skill, after the skill's check passes.
- A skill verifies itself. Its frontmatter names its inputs, model and effort, and a `Stop` hook runs its check when Claude says it is finished, so a check that was skipped still runs: a broken reply goes back to be fixed, once. A skill that other skills run in the middle of their work runs apart (`context: fork`); Claude Code runs no hook for it, so its last step is what runs its check. The skill is started by name, as `/<plugin>:<skill> <input>=<value> ...`.
- A skill replies in one of three ways: the output, `Missing:` lines for inputs it can't work without, or `Q<n>:` questions, each with a pick.

## write-skill

`/write-skill out=<folder> [sources=<folder>]` writes a skill from the owner's words, or rewrites an old one from itself, with or without words to change it. It needs [uv](https://docs.astral.sh/uv/), and takes two folders:

- `out`: the skill's folder in its plugin, `<plugin>/skills/<name>`, where its hook finds its check. To rewrite a skill, give the folder that holds it. The skill is rewritten in place, even when the run then fails, so keep it in git.
- `sources`: write-skill's working folder, outside the skill's. The owner's words go in it, in `.md` or `.txt` files of any name: for a new skill, what it does and when it is used; for an old one, what to change, when there is anything. Where they and the old skill disagree, they win. With no folder given it is `<plugin>/.sources/<name>`. Put `.sources/` in the plugin's own `.gitignore` before any words go in it, so they stay out of a public repo; the run adds a `.gitignore` there too, before it writes anything else.

Keep the working folder, one for each skill: it is what makes rulings stand on the next run, so a run stops when the folder is another skill's, or when a file in it can't be read. It holds the old skill as it was before the first run (`old/`), every row and its ruling (`sentences.json`, `rulings.json`), what the old scripts enforce (`old-units.json`, `old-rules.json`), and every dropped row with its pick, then each part of an old script that holds no rule, with why (`dropped.md`).

`tools/call_skill.py` runs the steps of `skills/write-skill/skill.json` in order, printing each line as it happens. Scripts decide what is done; Claude does only the five judgment steps. What a check prints goes back to Claude to fix, the first hundred lines at a time, until two rounds in a row bring the number of broken rules to no new low, so a long skill comes through whole. The steps, numbered as it prints them:

1. `scripts/list_rules.py` copies the old skill, and lists every sentence of the owner's words and the old skill as a row, and every other file of the old skill too. It leaves out Python's own files and every `tests/` folder, and says how many files that is. It also lists each part of the old skill's scripts: every function, and what is outside them.
2. `scripts/check_scripts.py` fails a part with no rule, and no reason for having none. Claude reads the scripts and writes each rule they enforce, and whether it is about the output, the inputs or the steps Claude took (`work-scripts.md`).
3. `scripts/list_rules.py` runs again, and gives each of those rules a row.
4. Claude rules each row with no ruling `teach`, `check` or `drop`, and an old rule about the steps Claude took is always dropped; the owner's words on them are kept (`work-sort.md`). A dropped row gets a reason, and a question with a pick. A kept row gets a question only when an action in it was left out. Claude also settles the skill's model and effort, and asks when no words give them.
5. `scripts/check_sort.py` fails a row with no ruling, a drop with no reason or question, a kept rule about the steps, or no model and effort. Claude fixes what it prints.
6. A fresh Claude compares the kept rows with each other (`work-compare.md`). Rows that say the same thing are to be said once, and `dropped.md` lists them, with the line or the check's rule that says them. Of two old rows that contradict each other one is kept, with a question; the owner's words always win over an old row, with none. A later run compares only what is new.
7. `scripts/check_sort.py` runs again, on what that changed.
8. Claude writes the skill by the rules in `references/skill.md`, what makes a good skill: `SKILL.md`, a reference file for each area of the work, and a check script with its `rules.json` (`work-write.md`). The script runs on the library `skill_check`, so Claude writes only what its rules decide. The first run writes every file anew; a later one changes only what new or changed rulings ask for.
9. `scripts/check_sort.py --written` holds the written skill to the rulings and to its shape: each kept row is in it, rows that say the same are said in one place, each old file it still uses is there as it was, each it doesn't is gone, and it no longer says what a dropped row's ruling names. `skills/write-skill/rules.json` lists every rule it fails, with its fix. Claude fixes what it prints.
10. Claude writes the check's unit tests (`work-tests.md`), a JSON file of cases that `skill_check` runs: replies that must pass and, for every rule, one reply for each way it can be broken. Where a test shows the check doesn't do what its rule says, Claude fixes the check.
11. `scripts/check_tests.py` runs those tests, and fails a check with no tests, or with tests that fail, as they do when a rule has no case. Claude fixes what it prints.
12. `scripts/check_sort.py --written` runs once more, since the check may have changed.

The run says how many rows were dropped and where they are listed, and ends with the other questions, then `call-skill: success` or the step it failed at.

To change the skill, change the owner's words and run again. A change made by hand in the skill is in no row, so no run lists it, and a later run may write over it. A sentence taken out of the owner's words is taken out of the skill too: its row stays, dropped, until the skill no longer says it. To overturn a ruling, say so in the owner's words, or change only its `goes_to` in `rulings.json`, and run again. Leave the rest of the ruling as it is: its `reason` is how a later run knows that the owner put the row back.

Each script's first lines say what it does and how to run it. The runner's settings are in `tools/config/`: its model, and the shape of a `skill.json`. write-skill's are in its `sort.json`: the old skill's files the listing skips, and the abbreviations that don't end a sentence. write-skill's own `SKILL.md` is one step that calls the runner.

## settle-question

`/settle-question question=<...> work=<files> words=<file>` tries to settle one question before it reaches the owner. It only reads: the owner's words first, then the work, other files and the installed tools. It replies in one of four ways:

- `settled`: the answer, and the line, file or tool it comes from.
- `default`: an answer to take, when nothing settles it and it is easy to undo.
- `question`: one pick for the owner, when nothing settles it and it spends money, would cost more than an hour to change later, or somebody outside would see it, and always for what only the owner can say.
- `returned`: what the question lacks.

Another choice it runs into comes back as a `New question:` line, never answered. The skills that write-skill writes run it on each question they would ask.

## make-page

`make-page <page.html> <data.json> <out.html> [<name>=<file> ...]` turns what a skill wrote into one page the owner reads and comments on. Every page has the same look, light and dark, on a phone and on a computer, and fetches nothing. Claude Code puts the command on the Bash tool's `PATH` while the plugin is enabled, so any skill can run it; it needs [uv](https://docs.astral.sh/uv/).

A skill brings only its template, in [Jinja2](https://jinja.palletsprojects.com/):

```html
{% extends "skillz.html" %}
{% from "parts.html" import card, facts %}
{% block title %}The plan for {{ name }}{% endblock %}
{% block body %}
{% for milestone in milestones %}
{% call card(milestone.title, milestone.id) %}{{ facts(milestone.facts) }}{% endcall %}
{% endfor %}
{% endblock %}
```

- The top-level keys of the data are the template's variables. `<name>=<file>` adds one more: the parsed JSON of a `.json` file, the text of any other. `<name>[]=<file>`, once for each file, adds them as one list.
- `tools/page/parts.html` says what each macro takes: `card`, `facts`, `table`, `steps`, `code`, `quote` and `drawing`, which colours the boxes of an SVG by group. All data is escaped; only `drawing` lets markup through, and it refuses an SVG that holds anything but shapes, text and arrows, a style of its own, an `on...` attribute or an outside link.
- It prints `Page: <out.html>`, or one line that says what is wrong and where.
- `<meta name="made-from">` holds the sha256 of the data and the added files: the same data gives the same stamp.

`make-page questions.html open-<output>.json <out.html>` makes the page of questions a skill asks: each with its pick to agree or disagree with, and notes either way. It all saves by itself, in the page's store (claude.ai's `db`) at `answers/<made-from>`, as `{"Q1": {"agree": true, "notes": ""}}`. With no store it stays in the browser, and the page says so.

## words

`words` keeps everything the owner says about a piece of work in one file, `words.json`, in their exact words, and knows whether what they approved is still what is there. Like `make-page`, any skill can run it, and it needs [uv](https://docs.astral.sh/uv/).

| Command | What it does |
|---|---|
| `words add <words.json> <entries.json>` | Keeps each entry of a list, `{"where": "chat", "step": "write-menu", "kind": "comment", "about": "Soup", "version": "", "words": "make it hot"}`, and prints its id. `kind` is `said`, `comment`, `answer`, or `withdrawal`, which takes the step's approval back. The same entry again is left alone; an answer changed and then changed back is kept again |
| `words version <words.json> <path>...` | Prints the version of those files and folders as they are now |
| `words approve <words.json> --step <step> --where <where> --words <file> --shown <version> <path>...` | Keeps an approval in the words the file holds, and prints `Approved: W4`. When the paths are no longer at the version shown, keeps nothing: `Changed since shown` |
| `words approved <words.json> --step <step> <path>...` | Prints `Approved: W4` while the step's last approval is of exactly these paths as they are. Else `Not approved: never`, `Not approved: changed since W4: menu/menu.json`, `Not approved: taken back in W5`, or `Not approved: W4 is of menu` when other paths are asked about |
| `words notes <words.json> --step <step> [--since <id>]` | Prints the step's comments and answers as JSON, all of them or those after an entry |

- A step is any name. Work that repeats has a name for each time.
- A version is the same however the paths are written. Inside a folder, hidden files don't count. Neither do open questions (an `open-*.json` that holds `questions`), anything with a `made-from` stamp, such as `make-page`'s pages, or `words.json` itself, so a page made again doesn't undo an approval.
- Keep `<words.json>.versions/` beside `words.json`: it holds each approved file's hash, which is how `approved` names what changed.
- Every command exits 0 when it did it or it is so, 1 with one line that says why not, and 2 with its usage when it is typed wrong.

## review-page

`/review-page page=<files> words=<words.json> step=<step> [approve=<files>] [questions=<open-<output>.json>]` shows the owner what a skill made and keeps what they decide about it. It puts each thing up as a private artifact on claude.ai, gives the links, and waits. When the owner says they are done, it keeps every comment, answer and approval with `words`, and ends with whether the approval stands.

The owner gives feedback on each kind in its own place:

| What | Where | How |
| --- | --- | --- |
| A `whiteboard.json` | Comments on the whiteboard | Each round goes up beside the one before, on the same whiteboard, so a comment stays on what it was about |
| `questions`, what a skill left when it asked something | The form: Agree or Disagree, and notes | A question left unanswered is reported as open, never as agreed |
| Any other page, such as a plan | The session | A change is talked through first, with everything else it would change. What the owner agrees to is kept with all of that, so anybody can make the change from it |

- It changes nothing in the work itself. The skill that made it does, from what was kept.
- When a comment could mean two things, or a Disagree doesn't say what instead, it asks.
- An approval of files that changed since they were shown isn't kept: `Not approved: changed since shown`.
- Beside `words.json`, `pages.json` holds where each step's pages are and each version that was shown, and `pages/` what came back each time.
- It needs a session with tools for artifacts. In any other it gives the file's path, and takes everything in the session.

## sort-words

`/sort-words words=<words.json> out=<folder>` reads everything the owner said and writes down what stands now, so a later step never builds from words they took back:

- `wants.json`: `wants`, what they want now, each in a plain sentence with their exact words; `ruled_out`, what they said no to, with the words a later step must not use for it; and `replaced`, what they said first and later changed, with what replaced it.
- `sorted.json`: how far it got, the words that hold no want, such as "thanks", and those a question is still open about.

- Run again, it sorts only what is new. What stood before moves only to `replaced`, and the check holds it to the copy it kept. A file nothing changes is left byte for byte as it was, so nothing made from it is made again.
- Later words about the same thing are a change of mind. When two things the owner said can't both stand, such as a want that needs what they ruled out, it asks them which, with a pick, in `open-wants.json`, and what stood before stands until they answer.

## skill_check

`skill_check/` is the Python library every written skill's check runs on. It holds what is the same in every skill: reading the reply, the inputs and the hook, printing what broke, and running the check's unit tests. What is about one skill's output, its rules and its examples, stays in the skill. The tests of `scripts/check_<output>.py` are cases in the skill's `tests/check_<output>.json`, and `python -m skill_check.testing <the check>` runs them; `skill_check/src/skill_check/testing.py` says what a case holds.

A check names the library in its own first lines, at one commit of this repo, and uv fetches it from GitHub the first time it runs on a machine; after that it needs no network. Until it has been fetched, a hook with no network, or no git, can't check the reply. A skill keeps its version until its check names another. To change the library, commit the change, then put that commit in `skills/write-skill/library.json`; merge with a merge commit, so it stays in the history.

## Checks

`task validate` runs the same checks as CI. You need [Task](https://taskfile.dev), [uv](https://docs.astral.sh/uv/) and Google Chrome; uv fetches the pinned Python, ruff and coverage, and the page of questions is tried in Chrome, with no window. Each step also runs alone:

- `task lint`: ruff with every rule on, preview rules included (`ruff.toml`). The only rules off clash with another rule or with unittest, or cost more than they give, each with its reason beside it.
- `task library`: the commit in `library.json` holds `skill_check` as it is now.
- `task unit`: the unit tests of `skill_check`, the tools, `tools/tests/test_*.py`, then each skill: `tests/check_<output>.json`, the cases of a check that runs on `skill_check`, or `tests/test_check_<output>.py`, beside the tests of its other scripts. A check script with neither fails.
- `task coverage`: `skill_check`, the tools and the skills' scripts covered by their unit tests, lines and branches, at least 80%.

CI also runs `claude plugin validate --strict .`.

`task e2e` runs write-skill with the real `claude` on each made-up case in `skills/write-skill/tests/e2e/`, all at once: `write-standup` writes a skill from scratch, `name-branch` rewrites an old one that ends in a push, and `write-test` writes a skill with a reference file for one area. `task e2e-big` rewrites `rewrite-big`, in `skills/write-skill/tests/e2e-big/`, an old skill as big as a real one, given no words. Rules are planted in it, listed in its `planted.json`: some only a script holds, some on the steps Claude took, some said twice, some that contradict each other, and a push. `skills/write-skill/tests/compare_planted.py` then says what came of each, with the new rule's wording beside it, to be read. The skills they write land in `.e2e/`, to be read. They cost money, so neither `task validate` nor CI runs them.

## Install

```
claude plugin marketplace add bold-minds/skillz_botz
claude plugin install skillz@skillz
```

The skills' checks and `words` run with [uv](https://docs.astral.sh/uv/), which fetches the Python and packages they pin the first time each runs.
