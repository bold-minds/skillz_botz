---
name: review-page
description: Show the owner a page a skill made, and bring back everything they say about it, word for word, with whether they approve. Use after any skill that replies with a page or with questions.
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

## In

| Input | What it must hold |
| --- | --- |
| `page` | What to show the owner, one or more files, separated by spaces: a page that `make-page` made, or a `whiteboard.json`. It may be none when `questions` is given. |
| `words` | The `words.json` that keeps what the owner says. It may not be there yet. |
| `step` | The step of the work the page is for, by its name. |
| `approve` | The files and folders the owner's approval covers, separated by spaces, never the folder `words.json` is in. It is none when the page isn't for approval. |
| `questions` | The `open-<output>.json` a skill left when it asked the owner something. It may be none when `page` is given. |

## Out

The reply is one of these, and nothing else.

While it waits for the owner, a `Page:` line for each page, and this question:

```
Page: <link or path>
Q1: Have you finished? Say so here when you have. Pick: finished
```

When it must ask the owner what they meant, only the questions, each with a pick:

```
Q1: "make it smaller", on Soup: the title or the photo? Pick: the photo
```

When the owner has finished, these lines, in this order, each only when there is something to say, and the last one always:

```
Kept: W5, W6
Q1: Agree
Q2: Disagree: yes, weekly
Open: Q3, Q4
Approved: W7 | Not approved | Not approved: changed since shown | No approval asked
```

When an input is missing or short, a `Missing: <input>: <what it must hold>` line for each, and nothing else.

- A `Q<n>:` line is the answer's kept words on one line, then `: ` and what the owner said instead, when it had to ask.
- A line that starts `Q<n>: Agree` or `Q<n>: Disagree` is always an answer, never a question, whatever comes after it.
- `Open:` names every question with no answer yet, also one left open in an earlier review. It is never taken as agreed.
- With `approve`, the last line is `Approved:` and an id exactly when `words approved` prints that, so also for an approval from an earlier review that still stands.
- The last line is `No approval asked` exactly when `approve` is none.
- Its own questions are only for this chat, so it writes no `open-review.json`.
- Every entry of the newest `pages/<step>-<n>.json` is in `words.json`, the same in all six of `where`, `step`, `kind`, `about`, `version` and `words`.
- `where` is `page`, `whiteboard` or `chat`.
- An id in the reply is in `words.json`, and an `Approved:` one is an approval of a version the owner was shown.

## Act

1. Check each input against `## In`. When `words` or `step` is missing, or neither `page` nor `questions` is given, write nothing and reply `Missing:`.
2. With `questions`, make `pages/` beside `words.json`, run `make-page questions.html <questions> <that folder>/<step>-questions.html` from where you are, and show that page too.
3. Commit the folder each page is in, when it is in a local git repo that has no remote, so every version the owner saw is kept.
4. Publish each page as a private artifact. When one was published for this step before, publish a new version of that one. Give a questions page the page store, the `db` capability, so the owner's answers save.
5. Show a `whiteboard.json` the same way: make a private whiteboard, and write its `ops` to its store, in order.
6. When what it shows has changed, bring back what the owner wrote on the old whiteboard, then make a new one, so one with comments on it is never drawn over.
7. Keep `pages.json`, beside `words.json`, of what was shown and when it was read, each page by its path from that folder: `{"<step>": {"read": "<time>", "pages": {"<page>": {"address": "<link>", "shown": [{"at": "<time>", "made-from": "<its stamp>", "approve": "<what words version printed for approve>"}]}}}}`. With `approve` none, its `approve` is empty.
8. Then reply with a link for each page and wait. Don't look for anything in the meantime.
9. When a page can't be published, or this session has no tool for it, give the file's path in place of the link, and take the owner's comments in chat.
10. When the owner says they have finished, read their comments on the page, and the answers saved at `answers/<made-from>`, under the stamp of the version shown last.
11. Bring back only the comments the owner wrote since the step's `read` in `pages.json`, so an old one isn't asked about again and an old approval never counts for a newer version. Once all is kept, and before you reply that the owner has finished, put there the time you began reading, also when you had to ask them something in between.
12. An answer has no time: bring it back unless it is already the question's last one in `words.json`.
13. Only what the owner wrote is theirs: leave out a reply from Claude, and a comment by anybody else.
14. An answer is saved as `{"Q1": {"agree": false, "notes": "yes, weekly"}}`.
15. Write all of it as a list in `pages/<step>-<n>.json`, beside `words.json`, with the next number, in the form `words add` takes, and then give that file to `words add`.
16. An entry's `words` are the owner's exact words, never shortened, joined or tidied.
17. For an answer, `words` is `Agree` or `Disagree`, then `: ` and the owner's notes when there are any, and `about` is the question, then ` Pick: ` and its pick.
18. Notes with no button pressed are a comment with an answer's `about`, and the question stays open.
19. For a comment, `about` is the title of the card or heading it sits under, or else the page's title, then `: ` and the text it marks when it marks any. On a whiteboard it is the title of the picture, or the text of the block.
20. `version` is the `made-from` stamp of the version that was shown when the owner wrote it, the last one in `pages.json` before its time.
21. What the owner says about the page in chat is kept the same way, `about` the card or block it names. A message that says several things is an entry for each, cut between them and nowhere else, so together they are all of it. When there is a questions page, `Q<n>` in chat means its question, unless you have just asked what they meant.
22. When a comment could mean two things, or sits on a whole screen and could mean any part of it, ask the owner which. When they disagree without a note and the pick wasn't a yes or no, ask what they want instead. Keep the approval first when there is one, then the comments and answers, and only then ask, all of it at once.
23. What the owner answers is kept as a `comment`, `where` `chat`, with the `about` and `version` of what it was asked about.
24. Never answer a comment, and never change the work.
25. Only the owner's own words are an approval. No comments isn't one, and agreeing with every question isn't one.
26. When the owner approves, keep it first, with `words approve` and the version of `approve` that `pages.json` says they were shown when they wrote it, and only then add their comments, so a comment that came with an approval is still worked in.
27. Words that only approve are the approval's, and not a comment too. A sentence that does both is kept whole, as both. When the owner takes an approval back, keep those words with `words add` as a `withdrawal`, `about` what was approved.
28. When `words approve` says the files changed since they were shown, keep the comments, keep no approval, and end the reply with `Not approved: changed since shown`.
29. With `approve` none, words that approve are a comment.
30. Write the reply to a new file from `mktemp`. Run `${CLAUDE_SKILL_DIR}/scripts/check_review.py <the file> <input>=<value> ...` as it stands, never through `python`: its first line starts it. Quote each value so the shell takes it as written, with its apostrophes, backticks and `$`. Fix what it prints until it prints `FAILS: 0`. Then reply with what the file holds, word for word, with no code fence around it and nothing else.
