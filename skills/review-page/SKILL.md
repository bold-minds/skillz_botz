---
name: review-page
description: Show the owner something a skill made, and record what they decide about it in their exact words, including whether they approve it. Use after any skill that replies with a page or with questions.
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

The owner reviews three kinds of work and gives feedback on each in a different place: they comment directly on a whiteboard, they answer questions on a form, and they talk about any other page here in the session.

## In

| Input | What it must hold |
| --- | --- |
| `page` | The files to show the owner, separated by spaces. Each one is a page that `make-page` made, or a `whiteboard.json`. It can be left out when `questions` is given. |
| `words` | The `words.json` file that records what the owner says. It might not exist yet. |
| `step` | The name of the step of the work this review is for. |
| `approve` | The files and folders the owner's approval covers, separated by spaces. It never includes the folder `words.json` is in. Leave it out when nothing is up for approval. |
| `questions` | The `open-<output>.json` file a skill left behind when it asked the owner questions. It can be left out when `page` is given. |

## Out

After you show the work, and until the owner says they're done, talk with them freely. Write any date the owner reads, in a reply, a question or the talk, the way people write it, with the month's name and the day's ending, such as "<Month> <day>th, <year>", and any time of day on a 12-hour clock. Copy a date word for word as the caller gives it, and never reformat it. The machine times in `pages.json` are only a record, so never show them to the owner. Every other reply takes one of these forms, with nothing else in it:

- `Missing: <input>: <what it must hold>`, one line for each input that is missing or incomplete. Nothing is written.
- Once everything is shown, a `Page:` line for each thing shown, followed by this question, which invites the owner to talk:

```
Page: <link or path>
Q1: Say here what you think, and when you are done. Pick: done
```

- When a comment on the whiteboard or an answer on the form is unclear, only your questions about it, each with the answer you suggest:

```
Q1: <what was said>, on <where>: <what it could mean>? Pick: <one meaning>
```

- When the owner is done, these lines in this order. Leave out any line that has nothing to say, except the last one, which is always there:

```
Kept: W5, W6
Q1: Agree
Q2: Disagree: <notes>
Open: Q3, Q4
Approved: W7 | Not approved | Not approved: changed since shown | No approval asked
```

`Kept:` lists every entry recorded this time, except the approval. When `approve` is given, the last line is `Approved:` with an id exactly when `words approved` prints that, which includes an earlier approval that still stands. When `approve` isn't given, the last line is `No approval asked`.

The skill never writes an `open-review.json`. It writes `pages.json` in the same folder as `words.json`. Every time in it is in the form `date -Iseconds` prints. There is no `done` until the owner has said they're done at least once, and `approve` is an empty string when the `approve` input wasn't given:

```
{"<step>": {"done": "<time>", "pages": {"<page>": {"address": "<link>", "shown": [{"at": "<time>", "made-from": "<its stamp>", "approve": "<what words version printed for approve>"}]}}}}
```

## Act

1. Check each input against `## In`. If `step` or `words` is missing, or neither `page` nor `questions` is given, don't write anything, and reply with `Missing:` lines.
2. If `page` includes a page that isn't a whiteboard, run `cat ${CLAUDE_SKILL_DIR}/references/page.md` and follow every rule it prints.
3. If `page` includes a `whiteboard.json`, run `cat ${CLAUDE_SKILL_DIR}/references/whiteboard.md` and follow every rule it prints.
4. If `questions` is given, run `cat ${CLAUDE_SKILL_DIR}/references/questions.md` and follow every rule it prints.
5. Publish each thing you show as a private artifact. If one was already published for this step, reuse it at the same address.
6. If a page's folder is in a local git repo with no remote, commit that folder, so every version the owner saw is saved.
7. Record in `pages.json` what was shown and when the owner was last done. Key each page by its path relative to the folder `words.json` is in.
8. If something can't be published, or this session has no tool to publish it, give the file's path instead of a link, and take the owner's feedback on it here in the session.
9. Reply with what you showed, as the last step describes, and wait for the owner.
10. Write down each thing the owner says as they say it, in a list in `pages/<step>-<n>.json` in the folder `words.json` is in, using the next number for `<n>`. Use the entry format that `words add` accepts, so nothing is lost if the session ends. If the newest of these files hasn't been added to `words.json` yet, keep adding to it instead.
11. Each entry's `words` is the owner's exact words. Don't shorten, join or tidy them. If one message says several things, make an entry for each, and split the message only between them.
12. When something the owner says here asks for a change, record it as a `comment`, even when it's about the whiteboard or the form. Its `about` is the title of the card, picture or heading it refers to, or the page's title if there isn't one. Anything that asks for no change, such as a question, is recorded as `said`.
13. Set `where` to `whiteboard`, to `page` for an answer on the form, or to `chat`.
14. Set `version` to the `made-from` stamp of what the owner was shown when they said it.
15. Only the owner's own words count as an approval. Having nothing to say doesn't count, and neither does agreeing with every question.
16. Don't put words that only approve, or only say the owner is done, in the list. If the same sentence also asks for something, record it as both.
17. If the owner takes back an approval, record their words as a `withdrawal`, with `about` set to what they had approved.
18. If `approve` wasn't given, record words that approve as `said`.
19. When the owner says they're done, put their comments from the whiteboard and their answers from the form first in the list, because what they said here in the session came later.
20. Record an approval before you add the list. Run `words approve` with the version of `approve` that `pages.json` says the owner was shown when they approved, so what they said along with it still gets worked in. If the owner made a `withdrawal` before the approval, record the withdrawal first, in its own file for `words add`, not in the list.
21. If `words approve` says the files changed since they were shown, record everything else anyway, and end the reply with `Not approved: changed since shown`.
22. Pass the list to `words add`.
23. If something on the whiteboard or the form is unclear, record everything else first, then ask about all the unclear parts at once, as `## Out` describes. Record each answer as a `comment` in a new list, and pass that list to `words add` too. Its `about` is the `about` of the thing you asked about, then `: `, then the question you asked with its pick.
24. Once everything is recorded, set the step's `done` to the time the owner said they were done.
25. Write the reply to a new file made with `mktemp`. Run `${CLAUDE_SKILL_DIR}/scripts/check_review.py <the file> <input>=<value> ...` directly, never through `python`, because its first line sets up how it runs. Quote each value so the shell passes it through unchanged, including any apostrophes, backticks and `$`. Fix whatever it reports until it prints `FAILS: 0`. Then reply with exactly what the file contains, with no code fence around it and nothing else.
