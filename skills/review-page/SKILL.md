---
name: review-page
description: Show the owner something a skill made, and keep what they decide about it, in their exact words, with whether they approve. Use after any skill that replies with a page or with questions.
arguments: [page, words, step, approve, questions]
model: sonnet
effort: low
hooks:
  Stop:
    - hooks:
        - type: command
          command: '"${CLAUDE_PLUGIN_ROOT}"/skills/review-page/scripts/check_review.py --hook'
          once: true
---

# Review page

What is reviewed comes in three kinds, and the owner gives feedback on each in its own place: a whiteboard by comments on it, questions on their form, and any other page by talking here in the session.

## In

| Input | What it must hold |
| --- | --- |
| `page` | What to show the owner, one or more files separated by spaces: a page that `make-page` made, or a `whiteboard.json`, in which anything that changed has a new id and a new place, with its round in its title. May be none when `questions` is given. |
| `words` | The `words.json` that keeps what the owner says. It may not be there yet. |
| `step` | The step of the work it is for, by its name. |
| `approve` | The files and folders the owner's approval covers, separated by spaces, never the folder `words.json` is in. None when nothing is up for approval. |
| `questions` | The `open-<output>.json` a skill left when it asked the owner something. May be none when `page` is given. |

## Out

Between showing the work and the owner saying they are done, talk with them freely. Every other reply is one of these, and nothing else:

- `Missing: <input>: <what it must hold>`, a line for each input that is missing or short, and nothing written.
- When everything is shown, a `Page:` line for each, and this question, which invites the owner to talk:

```
Page: <link or path>
Q1: Say here what you think, and when you are done. Pick: done
```

- When a comment on a whiteboard or an answer on a form isn't clear, only the questions, each with a pick:

```
Q1: <what was said>, on <where>: <what it could mean>? Pick: <one meaning>
```

- When the owner is done, these lines, in this order, each only when there is something to say, and the last one always:

```
Kept: W5, W6
Q1: Agree
Q2: Disagree: <notes>
Open: Q3, Q4
Approved: W7 | Not approved | Not approved: changed since shown | No approval asked
```

`Kept:` names every entry kept this time but the approval. With `approve`, the last line is `Approved:` and an id exactly when `words approved` prints that, so also for an earlier approval that still stands. Without it, the last line is `No approval asked`.

It writes no `open-review.json`. Beside `words.json` it writes `pages.json`, with each time as `date -Iseconds` prints it, no `done` until the owner has been done once, and `approve` empty when `approve` is none:

```
{"<step>": {"done": "<time>", "pages": {"<page>": {"address": "<link>", "shown": [{"at": "<time>", "made-from": "<its stamp>", "approve": "<what words version printed for approve>"}]}}}}
```

## Act

1. Check each input against `## In`. When `step` or `words` is missing, or neither `page` nor `questions` is given, write nothing and reply `Missing:`.
2. When `page` holds a page that isn't a whiteboard, run `cat ${CLAUDE_SKILL_DIR}/references/page.md` and follow every rule it prints.
3. When `page` holds a `whiteboard.json`, run `cat ${CLAUDE_SKILL_DIR}/references/whiteboard.md` and follow every rule it prints.
4. When `questions` is given, run `cat ${CLAUDE_SKILL_DIR}/references/questions.md` and follow every rule it prints.
5. Publish each thing it shows as a private artifact. When one was published for this step before, use that one again, at the same address.
6. Commit the folder each page is in, when it is in a local git repo that has no remote, so every version the owner saw is kept.
7. Keep in `pages.json` what was shown and when the owner was last done, each page by its path from `words.json`'s folder.
8. When something can't be published, or this session has no tool for it, give the file's path in place of the link, and take what the owner says about it here.
9. Reply with what is shown, as the last step says, and wait for the owner.
10. Write each thing the owner says down as they say it, in a list in `pages/<step>-<n>.json`, beside `words.json`, with the next number, in the form `words add` takes, so nothing is lost when the session ends. When the newest one isn't in `words.json` yet, go on in it.
11. Keep `words` as the owner's exact words, never shortened, joined or tidied. A message that says several things is an entry for each, cut between them and nowhere else.
12. What the owner says here that asks for a change is a `comment`, about a whiteboard or a form too: `about` is the title of the card, picture or heading it is about, or else the page's title. What asks for no change, such as a question, is `said`.
13. `where` is `whiteboard`, `page` for an answer on the form, or `chat`.
14. `version` is the `made-from` stamp of what was shown when the owner said it.
15. Only the owner's own words are an approval. Having nothing to say isn't one, and agreeing with every question isn't one.
16. Words that only approve, or only say the owner is done, aren't put in the list. A sentence that also asks for something is kept as both.
17. When the owner takes an approval back, keep those words as a `withdrawal`, `about` what was approved.
18. With `approve` none, words that approve are `said`.
19. When the owner says they are done, put what is on the whiteboard and the form first in the list, since what they said here came later.
20. Keep an approval before you add the list, with `words approve` and the version of `approve` that `pages.json` says the owner was shown when they said it, so what came with it is still worked in. A `withdrawal` the owner said before it goes before it, in a file of its own for `words add`, and not in the list.
21. When `words approve` says the files changed since they were shown, keep the rest, and end with `Not approved: changed since shown`.
22. Give the list to `words add`.
23. When something on the whiteboard or the form isn't clear, ask about all of it at once, as the last step says. Keep what they answer as a `comment`, in a new list that you give to `words add` too: `about` is that of what you asked about, then `: ` and what was asked, with its pick.
24. Once all is kept, put in the step's `done` the time the owner said they were done.
25. Write the reply to a new file from `mktemp`. Run `${CLAUDE_SKILL_DIR}/scripts/check_review.py <the file> <input>=<value> ...` as it stands, never through `python`: its first line starts it. Quote each value so the shell takes it as written, with its apostrophes, backticks and `$`. Fix what it prints until it prints `FAILS: 0`. Then reply with what the file holds, word for word, with no code fence around it and nothing else.
