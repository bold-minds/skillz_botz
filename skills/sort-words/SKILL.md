---
name: sort-words
description: "Read everything the owner said about a piece of work, kept in `words.json`, and write down what stands now: what they want, what they ruled out, and what they said first and later replaced. Use it after the owner has said something new, and before any step that builds from their words."
arguments: [words, out]
model: sonnet
effort: medium
hooks:
  Stop:
    - hooks:
        - type: command
          command: '"${CLAUDE_PLUGIN_ROOT}"/skills/sort-words/scripts/check_wants.py --hook'
          once: true
---

# Sort words

It sorts the owner's words and nothing else: it draws nothing, and makes no requirements.

## In

| Input | What it must hold |
| --- | --- |
| `words` | The `words.json` that keeps what the owner said, a list of entries, oldest first, each with an `id` such as `W3`, its `kind`, what it is `about` and the owner's exact `words`. At least one entry is a `said`, a `comment` or an `answer`. |
| `out` | The folder the files go in, for an app the app's folder. What is there already is the last sorting. It may be the folder `words.json` is in. |

## Out

The skill replies in one of these ways, and with nothing else:

- `Missing: <input>: <what it must hold>`, a line for each input that is missing or short, and nothing written.
- When it wrote something, a line for each of `wants.json` and `sorted.json` that it wrote, `Wrote: <out>/wants.json` and `Wrote: <out>/sorted.json`, and no line for one it left as it is. Under those, a line for each question still open, the ones from before too, as `Q<n>: <question> Pick: <pick>`.
- When there is nothing after `through`, it writes nothing, and replies with the questions still open, or, when there are none, only `Nothing new since <through>.`, such as `Nothing new since W8.`, with the id `through` holds.

`<out>/wants.json`, what stands and what doesn't any more:

```json
{
  "wants": [
    {"want": "One page shows today's chores for everyone in the house", "word": "W1", "quote": "a page that shows today's chores for everyone in the house"},
    {"want": "Whoever is late with a chore gets a text at 7 in the evening", "word": "W6", "quote": "text them at 7 instead"}
  ],
  "ruled_out": [
    {"thing": "Signing in", "word": "W2", "quote": "no logins", "terms": ["login", "logins", "log in", "sign in", "account", "accounts", "password"]}
  ],
  "replaced": [
    {"was": "Whoever is late with a chore gets a text at 8 in the evening", "word": "W3", "quote": "text whoever is late at 8 in the evening", "by": "W6"}
  ]
}
```

- `want`, `thing` and `was` are one plain sentence or name that can be understood without the quote.
- `word` is the entry's id, and `quote` the shortest words of that entry that say it, letter for letter.
- `terms` are the names a later step must not use for what is ruled out, one and many, and the parts it would need. It is empty when there is no such name. No `want` uses a term as a whole word or phrase. A term in lower case matches in any case; a term with a capital letter, such as an app's name, matches only as it is written.
- `by` is the entry that stands now: it is the `word` of something in `wants` or `ruled_out`. It never comes earlier than what it replaces, and is the same entry only when the owner chose between two things they said in it.
- A `was` never stands as a `want` or `thing` of the same entry.

`<out>/sorted.json`, how far it got:

```json
{"through": "W10", "nothing": ["W10"], "asked": []}
```

- `through` is the last `said`, `comment` or `answer` in `words.json`.
- `nothing` lists the entries that hold no want. An entry in it is nowhere else.
- `asked` lists the entries a question is still open about.

Every `said`, `comment` and `answer` is in at least one of `wants`, `ruled_out`, `replaced`, `nothing` and `asked`. An `approval` or a `withdrawal` is in neither file.

`<out>/open-wants.json` holds the questions still open, as the reply gives them, and is there only while there is one:

```json
{"title": "<the work>: wants", "questions": [{"id": "Q1", "question": "<question>", "pick": "<pick>", "why": "<why>"}]}
```

## Act

1. Check each input against `## In`. When one is missing or short, write nothing and reply `Missing:`.
2. When there is nothing after `through`, write nothing, and reply as `## Out` says.
3. Copy `wants.json`, when it is there, to `.wants.json` beside it, so the check can see that nothing gets lost.
4. Leave what was sorted before as it is, in the same words and the same place. Later words move it only into `replaced`, its `want` or `thing` word for word as its `was`. Only its `terms` may change, each to a longer name that holds it, when a new want uses one for something else.
5. Take the entries after `through`, and those in `asked` that the owner has answered, oldest first, and read each:
   - It may hold several wants, and one quote may be both a want and the reason something is ruled out.
   - When its words don't say it alone, such as "Agree" or "your pick", read them with its `about`, and word the want from that. Take from `about` only what the owner agreed to, not what it says is so now, its reasons, or an option they didn't pick.
   - `Agree` takes the pick in `about`. `Disagree` to a yes or no means the other one.
   - When the owner says yes to something long, such as a whole page or a list, each thing it says is a want of its own, the same as each screen of a design. Each one quotes their yes. If one of them disagrees with something else the owner said, the later words replace the earlier ones, as step 8 says. If you can't tell which came later, ask.
   - `Disagree` to a choice rules nothing out: what the owner says they want instead is the want. When they say nothing else it goes in `nothing`, unless they had agreed to that pick before: then the pick is ruled out.
6. Put in `wants` what it asks for:
   - A want is about the thing being made: what it does, who it is for, how it looks or reads, how it is built, or where it runs.
   - What is about the work on it holds no want, and goes in `nothing`: a question that asks for no change, thanks, the order things are built in, or a remark about one line of code.
   - Something said before that still stands, said again with nothing new in it, goes in `nothing` too.
   - Add nothing the owner didn't say, and make no want nicer than their words.
7. Put in `ruled_out` what it says no to:
   - Words that only say no, such as "leave X out for now", always go in `ruled_out` with their terms, never only inside a want. They stay there even when a limit already rules the thing out, and changing the limit doesn't replace them.
   - Write a term the way people write the name. Keep an app's or a brand's capitals, because a term with a capital letter only matches with it. When a short name is also an everyday word, use a longer one, such as "LINE app".
   - A term never appears in the owner's words that still stand, such as a page they agreed to. When it would, make the term narrower so it names only what they said no to. Saying they don't meet a health law rules out what that law covers; it doesn't rule out the word "healthcare" when their page says it is for businesses outside healthcare.
   - Words that set a limit are a want, and they rule out what lies outside the limit.
   - What is next to what the owner said no to, or inside a limit, isn't ruled out. "Only on this laptop" rules out syncing, a server and other devices; not saving a file or printing. "Only I use it" rules out other people's accounts and signing in; not sending something to somebody by email. "No photos" rules out taking, attaching or showing photos; not the icons on the page.
   - When the owner said no in one place only, such as "no dates here" about one page, each term names that place too.
   - When a want uses one of the names for something else, give the longer name as the term, such as "email a receipt" and not "email".
8. Move to `replaced` what it changes:
   - A want is replaced only when later words decide the same thing differently: another outcome, a new name for the same thing, or taking it away, for all of it or a part. Later words about the same thing are always a change of mind. "Show prices in dollars" is replaced by a later "Show prices in euros"; "Email a receipt" by "No receipts"; a button "Save draft" by "Call it Keep for later".
   - Later words about something near it, about how it looks, or that add a detail, replace nothing, and both stand. "Each order shows its total" stands beside a later "Put the total on the right"; "A list of recipes" beside "Let long names wrap"; "Search orders by name" beside "Group orders by month".
   - When later words change or take away a part, what is left is a want too, from the later words, and says all that still stands.
   - A new name, or one thing swapped for another, also replaces every other want that names the old one: each is a want again under the new name, from the later words.
   - What the owner changed twice is replaced by the last of them, both times.
   - When the owner goes back to something replaced, it is a want again, from the later words, and everything before it about the same thing is replaced by it.
   - What was ruled out and is later asked for goes out of `ruled_out` and into `replaced`. When the owner allows only a part of it, the rest is ruled out again from the later words.
   - When the owner changes a limit, all that it ruled out is replaced with it. Rule out again, from the new words, what still lies outside.
9. Ask only when two things the owner said are about something different, and can't both stand, such as a want that needs what they ruled out:
   - The question gives both quotes and asks which stands, with a pick. It is about what the owner meant, so it goes straight to them, and never through `settle-question`.
   - Until they answer, what stood before stands, and the later entry goes in `asked`. Sort at once what else that entry holds.
   - Their answer is in `words.json`, as an `answer` or a `comment` whose `about` starts with the question. Any later words that settle the question count as their answer too.
   - When they pick the later words, sort those as they say, and the earlier ones are replaced by them. When they pick the earlier words, the later ones go in `nothing`, unless their entry holds something else that stands.
   - An answer that only picks one goes in `nothing` too, but for one that changes an earlier answer: sort that one as what it now says.
   - When the answer says something else, it is the want, and replaces only what it decides differently. The rest of both stands.
10. Write `sorted.json`, and `wants.json` when anything in it changed: leave a file exactly as it is when nothing in it changes, so nothing made from it has to be made again.
11. Write each question still open to `open-wants.json`, those already in it that are still open first, with `why`, the reason for the pick, and `title`, what the work is, then `: wants`. Delete it when none is open.
12. Write the reply to a new file from `mktemp`. Run `${CLAUDE_SKILL_DIR}/scripts/check_wants.py <the file> <input>=<value> ...` as it stands, never through `python`: its first line starts it. Quote each value so the shell takes it as written, with its apostrophes, backticks and `$`. Fix what it prints until it prints `FAILS: 0`. Then reply with what the file holds, word for word, with no code fence around it and nothing else.
