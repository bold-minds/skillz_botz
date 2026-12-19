# skillz

Skills for writing skills that check their own work, plus the shared pieces that any workflow of skills can use:

- `write-skill` writes a new skill from the owner's words, or rewrites an existing skill from what it already says.
- `settle-question` tries to settle a question before it reaches the owner; if it can't, it hands the question back with one pick.
- `review-page` shows the owner what a skill made and records what they decide, in their exact words.
- `sort-words` goes through everything the owner said and works out what is still current.
- `make-page` builds the pages the owner reads, including the form where they answer questions.
- `words` records the owner's words and approvals, and tells you whether an approval still stands.
- `skill_check` is the library that every written skill's check is built on.

You run each one by hand, one at a time, as the sections below describe.

## How a skill is built here

- A skill's `SKILL.md` teaches how to do the work: the method, the judgment calls, which tool to use, and examples.
- If a script or linter can decide a rule by looking at the output, the rule goes in the check, not in a sentence of `SKILL.md`. The one exception is the output the check expects: `## Out` describes it once, so the output comes out right the first time, and no step repeats it. Each check has unit tests that include, for every rule, a broken output the check must fail.
- A skill makes one thing. An action that can't be undone, such as a push, a post or a merge, belongs to the workflow that calls the skill, as a step after the skill's check passes.
- A skill verifies its own work. Its frontmatter lists its inputs, model and effort, and a `Stop` hook runs its check when Claude says it is finished, so the check runs even if Claude skipped it. A broken reply is sent back to be fixed, once. A skill that other skills run in the middle of their work runs in a separate context (`context: fork`). Claude Code doesn't run hooks for it, so its last step runs the check instead. You start a skill by name: `/<plugin>:<skill> <input>=<value> ...`.
- A skill replies in one of three ways: the output, `Missing:` lines for inputs it can't work without, or `Q<n>:` questions, each with a pick.

## write-skill

`/write-skill out=<folder> [sources=<folder>]` writes a new skill from the owner's words, or rewrites an existing one from what it already says, with or without the owner's words on what to change. It needs [uv](https://docs.astral.sh/uv/) and takes two folders:

- `out`: the skill's folder in its plugin, `<plugin>/skills/<name>`, which is where its hook looks for its check. To rewrite a skill, give the folder it is in. The skill is rewritten in place even if the run later fails, so keep it in git.
- `sources`: write-skill's working folder, which sits outside the skill's folder. The owner's words go here, in `.md` or `.txt` files with any name. For a new skill, they say what it does and when it is used; for an existing one, they say what to change, if anything. Transcripts or outputs from real runs in which a model got the work wrong can go in a `failures/` folder there; Claude reads them while sorting, but they aren't the owner's words. Where the owner's words and the old skill disagree, the owner's words win. If you don't give this folder, it is `<plugin>/.sources/<name>`. Add `.sources/` to the plugin's own `.gitignore` before you put any words in it, so they stay out of a public repo. The run also adds a `.gitignore` to the folder before it writes anything else.

Keep one working folder for each skill. It is what lets rulings carry over to the next run, so a run stops if the folder belongs to another skill or if it can't read a file in it. The folder contains the old skill as it was before the first run (`old/`), every row and its ruling (`sentences.json`, `rulings.json`), and the rules the old scripts enforce (`old-units.json`, `old-rules.json`). It also contains `dropped.md`, which lists every dropped row with its pick, then each part of an old script that enforces no rule, with the reason. A run that revises a skill writes `changes.md` too, with a line for each of the owner's notes that says what it changed.

`tools/call_skill.py` runs the steps in `skills/write-skill/skill.json` in order, printing each line as it happens. Scripts decide what is done; Claude does only the five judgment steps. When a check fails, its output goes back to Claude to fix, the first hundred lines at a time. This repeats until two rounds in a row fail to bring the number of broken rules to a new low, so even a long skill gets fixed all the way through. Here are the steps, numbered as the runner prints them:

1. `scripts/list_rules.py` copies the old skill and lists every sentence of the owner's words and of the old skill as a row, plus every other file in the old skill. It skips Python's own files and every `tests/` folder, and says how many files it skipped. It also lists each part of the old skill's scripts: every function, and the code outside them.
2. `scripts/check_scripts.py` fails any part that has no rule and no reason for having none. Claude reads the scripts and writes down each rule they enforce, and whether it is about the output, the inputs or the steps Claude took (`work-scripts.md`).
3. `scripts/list_rules.py` runs again and adds a row for each of those rules.
4. Claude rules each row that has no ruling yet as `teach`, `check` or `drop` (`work-sort.md`). An old rule about the steps Claude took is always dropped, but the owner's words about those steps are kept. An old row that cites the owner, with a date, a source or a quote, counts as the owner's words. A row is dropped because the owner's words say otherwise only when a row of them contradicts it, and its ruling quotes that row. A row that a linter config already enforces is dropped, even when it's the owner's words, because a skill never repeats a linter's rule, and its ruling includes the config's full path and the rule. A dropped row gets a reason and a question with a pick. A kept row gets a question only when an action in it was left out. Claude also decides the skill's model and effort, and asks when the owner's words don't say.
5. `scripts/check_sort.py` fails if a row has no ruling, a dropped row has no reason or question, a kept rule is about the steps, or the model and effort are missing. It also fails a row dropped because the owner's words say otherwise that doesn't quote the row of them that contradicts it, an old row that cites the owner dropped for any other reason except a linter, and a row dropped for a linter when its config can't be found at a full path or doesn't contain that rule. Claude fixes what it prints.
6. A fresh Claude session compares the kept rows with each other (`work-compare.md`). When several rows say the same thing, the skill says it once, and `dropped.md` lists the repeats along with the line or check rule that says them. When two old rows contradict each other, one is kept and a question is asked. When the owner's words contradict an old row, the owner's words always win and no question is asked. A later run compares only what is new.
7. `scripts/check_sort.py` runs again on what that step changed.
8. Claude writes the skill following `references/skill.md`, which describes what makes a good skill (`work-write.md`). It writes `SKILL.md`, a reference file for each area of the work, and a check script with its `rules.json`. The check script is built on the `skill_check` library, so Claude writes only the code that decides its own rules. The first run writes every file from scratch; a later run changes only what new or changed rulings ask for.
9. `scripts/check_sort.py --written` checks the written skill against the rulings and the expected layout: every kept row is in it, rows that say the same thing are said in one place, each old file it still uses is there unchanged, each one it doesn't use is gone, it no longer says what a dropped row's ruling mentions, and each reference starts with its title and a `Read when:` line and never points to another markdown file. `skills/write-skill/rules.json` lists every rule this check can fail, with its fix. Claude fixes what it prints.
10. Claude writes the check's unit tests (`work-tests.md`) as a JSON file of cases that `skill_check` runs: replies that must pass and, for every rule, one reply for each way the rule can be broken. If a test shows the check doesn't do what its rule says, Claude fixes the check.
11. `scripts/check_tests.py` runs those tests. It fails if the check has no tests or if any test fails, which also happens when a rule has no case. Claude fixes what it prints.
12. `scripts/check_sort.py --written` runs once more, because the check may have changed.

At the end, the run says how many rows were dropped and where they are listed, then prints the remaining questions, and finally `call-skill: success` or the step it failed at.

To change the skill, change the owner's words and run it again. A change you make by hand in the skill isn't in any row, so no run lists it, and a later run may overwrite it. If you remove a sentence from the owner's words, it is removed from the skill too: its row stays, marked as dropped, until the skill no longer says it. To overturn a ruling, say so in the owner's words, or change only its `goes_to` field in `rulings.json`, and run again. Leave the rest of the ruling alone, because its `reason` is how a later run knows that the owner put the row back.

The first lines of each script say what it does and how to run it. The runner's settings are in `tools/config/`: the model it uses, and the schema for `skill.json`. write-skill's own settings are in its `sort.json`: which of the old skill's files the listing skips, and which abbreviations don't end a sentence. write-skill's own `SKILL.md` has a single step, which calls the runner.

## settle-question

`/settle-question question=<...> work=<files> words=<file>` tries to settle one question before it reaches the owner. It only reads files and never changes them: first the owner's words, then the work, other files and the installed tools. It replies in one of four ways:

- `settled`: the answer, and the line, file or tool it comes from, with the date of the owner's words when they give one.
- `default`: an answer to go with when nothing settles the question and the choice is easy to undo, or doesn't change what comes next.
- `question`: a question for the owner with one pick. It asks when nothing settles the question, the choice changes what comes next, and it spends money, would take more than an hour to change later, or would be seen by someone outside. It always asks when only the owner can answer.
- `returned`: what the question is missing.

When nothing settles the question, it adds a `Would answer:` line for each MCP that isn't installed but would answer it, so the owner can choose to install one. If it runs into another choice along the way, it reports it as a `New question:` line and doesn't answer it. The skills that write-skill writes run settle-question on every question they would otherwise ask.

## make-page

`make-page <page.html> <data.json> <out.html> [<name>=<file> ...]` turns what a skill wrote into a single page the owner reads and comments on. Every page has the same look in light and dark mode, on a phone and on a computer, and it fetches nothing from the network. While the plugin is enabled, Claude Code puts the command on the Bash tool's `PATH`, so any skill can run it. It needs [uv](https://docs.astral.sh/uv/).

A skill only has to supply its own template, written in [Jinja2](https://jinja.palletsprojects.com/):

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

- The top-level keys of the data become the template's variables. `<name>=<file>` adds one more variable: the parsed JSON for a `.json` file, or the text for any other file. Giving `<name>[]=<file>` once for each file adds them all as one list.
- `tools/page/parts.html` describes the arguments of each macro: `card`, `facts`, `table`, `steps`, `code`, `quote` and `drawing`, which colours the boxes of an SVG by group. All data is escaped. Only `drawing` lets markup through, and it refuses an SVG that contains anything other than shapes, text and arrows, or that has a style of its own, an `on...` attribute or an outside link.
- It prints `Page: <out.html>`, or one line that says what is wrong and where.
- `<meta name="made-from">` contains the sha256 of the data and the added files, so the same data always gives the same stamp.

`make-page questions.html open-<output>.json <out.html>` makes the page for a skill's questions. The owner can agree or disagree with each pick and add notes either way. Everything saves automatically to the page's store (claude.ai's `db`) at `answers/<made-from>`, as `{"Q1": {"agree": true, "notes": ""}}`. If there is no store, the answers stay in the browser, and the page says so.

## words

`words` records everything the owner says about a piece of work in one file, `words.json`, in their exact words. It also tells you whether what they approved is still unchanged. Like `make-page`, any skill can run it, and it needs [uv](https://docs.astral.sh/uv/).

| Command | What it does |
|---|---|
| `words add <words.json> <entries.json>` | Saves each entry in a list like `{"where": "chat", "step": "write-menu", "kind": "comment", "about": "Soup", "version": "", "words": "make it hot"}`, and prints its id. `kind` is `said`, `comment`, `answer`, or `withdrawal`, which takes back the step's approval. An entry that is already there isn't added again, but an answer that was changed and then changed back is saved again |
| `words version <words.json> <path>...` | Prints the version of those files and folders as they are now |
| `words approve <words.json> --step <step> --where <where> --words <file> --shown <version> <path>...` | Saves an approval, in the owner's words from the `--words` file, and prints `Approved: W4`. If the paths have changed since the version that was shown, it saves nothing and prints `Changed since shown` |
| `words approved <words.json> --step <step> <path>...` | Prints `Approved: W4` if the step's last approval covers exactly these paths as they are now. Otherwise it prints `Not approved: never`, `Not approved: changed since W4: menu/menu.json`, `Not approved: taken back in W5`, or `Not approved: W4 is of menu` when you ask about different paths |
| `words notes <words.json> --step <step> [--since <id>]` | Prints the step's comments and answers as JSON: all of them, or only those after a given entry |

- A step can have any name. Work that repeats gets a separate name each time.
- A version is the same no matter how the paths are written. Inside a folder, hidden files don't count. Neither do open questions (an `open-*.json` file that contains `questions`), anything with a `made-from` stamp, such as `make-page`'s pages, or `words.json` itself, so rebuilding a page doesn't undo an approval.
- Keep `<words.json>.versions/` next to `words.json`. It contains the hash of each approved file, which is how `approved` can say what changed.
- Every command exits 0 when it succeeded or the answer is yes, 1 with a one-line reason when not, and 2 with its usage when the command is typed wrong.

## review-page

`/review-page page=<files> words=<words.json> step=<step> [approve=<files>] [questions=<open-<output>.json>]` shows the owner what a skill made and records what they decide about it. It publishes each item as a private artifact on claude.ai, shares the links, and waits. When the owner says they are done, it saves every comment, answer and approval with `words`, and finishes by saying whether the approval stands.

The owner gives feedback on each kind of page in a different place:

| What | Where | How |
| --- | --- | --- |
| A `whiteboard.json` | Comments on the whiteboard | The same whiteboard every time; a changed screen is updated in place |
| `questions`, the file a skill leaves when it asks something | The form: Agree or Disagree, and notes | An unanswered question is reported as open, never as agreed |
| Any other page, such as a plan | The session | A change is discussed first, along with everything else it would change. What the owner agrees to is recorded with all of that, so anyone can make the change from it |

- It doesn't change the work itself. The skill that made the work does that, based on what was recorded.
- If a comment could mean two things, or a Disagree doesn't say what to do instead, it asks.
- An approval of files that changed since they were shown isn't saved: `Not approved: changed since shown`.
- Next to `words.json`, `pages.json` records where each step's pages are and each version that was shown, and `pages/` contains what came back each time.
- It needs a session that has artifact tools. In any other session it gives the file's path instead, and takes all feedback in the session.

## sort-words

`/sort-words words=<words.json> out=<folder>` reads everything the owner said and writes down what is still current, so a later step never builds on words they took back:

- `wants.json` has three lists. `wants` is what the owner wants now, each as a plain sentence with their exact words. `ruled_out` is what they said no to, with the words a later step must not use for it. Words about how the app is built or where it runs are wants for the technical design, which later words can replace like any other. They never go in `ruled_out`, so the screens and requirements aren't checked against them. `replaced` is what they said first and later changed, with what replaced it.
- `sorted.json` records how far it got, the words that don't express a want (such as "thanks"), and the words that a question is still open about.

- When it runs again, it sorts only what is new. Something that was current before can only move to `replaced`, and the check compares it with the copy it saved. A file that nothing changes is left byte for byte as it was, so nothing built from it has to be rebuilt.
- Later words about the same thing count as a change of mind, even when they're worded differently, and a new limit replaces each earlier want that lies outside it. When two things the owner said can't both stand, such as a want that needs something they ruled out, it asks them which one they mean, with a pick, in `open-wants.json`. Until they answer, what was current before stays current.

## skill_check

`skill_check/` is the Python library that every written skill's check is built on. It contains the code that is the same for every skill: reading the reply, the inputs and the hook's input, printing what broke, and running the check's unit tests. Anything specific to one skill's output, such as its rules and examples, stays in the skill. The tests for `scripts/check_<output>.py` are cases in the skill's `tests/check_<output>.json`, and `python -m skill_check.testing <the check>` runs them. `skill_check/src/skill_check/testing.py` describes what a case contains.

A check names the library in its first lines, pinned to one commit of this repo. uv fetches it from GitHub the first time the check runs on a machine, and after that it needs no network. Until it has been fetched, a hook with no network or no git can't check the reply. A skill stays on its library version until its check names a different one. To change the library, commit the change, then put that commit in `skills/write-skill/library.json`. Merge with a merge commit, so that the commit stays in the history.

## Checks

`task validate` runs the same checks as CI. You need [Task](https://taskfile.dev), [uv](https://docs.astral.sh/uv/) and Google Chrome. uv fetches the pinned Python, ruff and coverage, and the questions page is tested in Chrome with no window. You can also run each step on its own:

- `task lint`: ruff with every rule turned on, including preview rules (`ruff.toml`). The only rules turned off are ones that clash with another rule or with unittest, or that cost more than they're worth, each with its reason next to it.
- `task library`: checks that the commit in `library.json` has `skill_check` exactly as it is now.
- `task unit`: runs the unit tests of `skill_check`, then the tools' tests (`tools/tests/test_*.py`), then each skill's. For a skill, that is `tests/check_<output>.json`, the cases for a check built on `skill_check`, or `tests/test_check_<output>.py`, next to the tests of its other scripts. A check script that has neither fails.
- `task coverage`: checks that the unit tests cover at least 80% of the lines and branches of `skill_check`, the tools and the skills' scripts.

CI also runs `claude plugin validate --strict .`.

`task e2e` runs write-skill with the real `claude` on each made-up case in `skills/write-skill/tests/e2e/`, all at the same time. `write-standup` writes a skill from scratch, `name-branch` rewrites an existing one that ends in a push, and `write-test` writes a skill with a reference file for one area. `task e2e-big` rewrites `rewrite-big`, in `skills/write-skill/tests/e2e-big/`, which is an old skill as big as a real one, with no owner's words given. It has rules planted in it, listed in its `planted.json`: some that only a script enforces, some about the steps Claude took, some said twice, some that contradict each other, and a push. `skills/write-skill/tests/compare_planted.py` then reports what happened to each one, with the new rule's wording next to it, for a person to read. The skills these tasks write land in `.e2e/`, also for a person to read. They run the real Claude, so neither `task validate` nor CI runs them.

## Install

```
claude plugin marketplace add bold-minds/skillz_botz
claude plugin install skillz@skillz
```

The skills' checks and `words` run with [uv](https://docs.astral.sh/uv/), which fetches the pinned Python and packages the first time each one runs.
