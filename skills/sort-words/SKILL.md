---
name: sort-words
description: "Read everything the owner said about a piece of work, as recorded in `words.json`, and write down what still stands: what they want, what they ruled out, and what they said first and later replaced. Use it after the owner has said something new, and before any step that builds on their words."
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

This skill only sorts the owner's words. It doesn't draw anything or write requirements. Each thing the owner asks for is called a want.

## In

| Input | What it must hold |
| --- | --- |
| `words` | The `words.json` file that records what the owner said. It is a list of entries, oldest first, each with an `id` such as `W3`, a `kind`, what it is `about`, and the owner's exact `words`. At least one entry has the kind `said`, `comment` or `answer`. |
| `out` | The folder to write the files to; for an app, that's the app's folder. Any files already there are from the last sorting. It can be the same folder `words.json` is in. |

## Out

The skill replies in one of these ways, and with nothing else:

- `Missing: <input>: <what it must hold>`, one line for each input that is missing or incomplete. Nothing is written.
- When it wrote something: `Wrote: <out>/wants.json` and `Wrote: <out>/sorted.json`, one line for each of those files it wrote, and no line for a file it left unchanged. Below those, one line for each question that is still open, including ones from earlier runs, as `Q<n>: <question> Pick: <pick>`.
- When there are no entries after `through`, the last entry the previous sorting covered, it writes nothing and replies with the questions that are still open. If there are none, it replies only `Nothing new since <through>.`, with the id from `through`, such as `Nothing new since W8.`

`<out>/wants.json` lists what still stands and what no longer does:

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

- Each `want`, `thing` and `was` is a single plain sentence or name that makes sense without the quote.
- `word` is the id of the entry it comes from, and `quote` is the shortest part of that entry's words that says it, copied exactly.
- `agreed` is the shortest part of the entry's `about` that the item comes from, copied exactly. A later step tells items apart by their entry and quote, so when several items share both, such as the wants from a yes to a whole page, each of them has an `agreed`, whether it stands or is replaced, and nothing in `replaced` has the same `word`, `quote` and `agreed` as a want that still stands. An entry with an empty `about` has nothing to copy, so its items have no `agreed`.
- `terms` lists the names a later step must not use for the thing that's ruled out, in both singular and plural, plus the names of the parts it would need. It is empty when there are no such names. No `want` uses a term as a whole word or phrase. A term in lower case matches in any case; a term with a capital letter, such as an app's name, matches only exactly as written.
- `by` is the entry that replaced it and stands now, so it is the `word` of something in `wants` or `ruled_out`. It never comes before the entry it replaces, and it is the same entry only when the owner chose between two things they said in that one entry.
- A `was` never also appears as a `want` or `thing` from the same entry.

`<out>/sorted.json` records how far the sorting got:

```json
{"through": "W10", "nothing": ["W10"], "asked": []}
```

- `through` is the id of the last `said`, `comment` or `answer` entry in `words.json`.
- `nothing` lists the entries that don't ask for anything. An entry listed there appears nowhere else.
- `asked` lists the entries that have a question still open about them.

Every `said`, `comment` and `answer` entry appears in at least one of `wants`, `ruled_out`, `replaced`, `nothing` and `asked`. `approval` and `withdrawal` entries appear in neither file.

`<out>/open-wants.json` contains the questions that are still open, worded as in the reply. It exists only while at least one question is open:

```json
{"title": "<the work>: wants", "questions": [{"id": "Q1", "question": "<question>", "pick": "<pick>", "why": "<why>"}]}
```

## Act

1. Check each input against `## In`. If one is missing or incomplete, don't write anything, and reply with `Missing:` lines.
2. If there are no entries after `through`, don't write anything, and reply as `## Out` describes.
3. If `wants.json` exists, copy it to `.wants.json` in the same folder, so the check can confirm that nothing gets lost.
4. Leave everything sorted before exactly as it is, in the same words and the same place. The only place later words can move it to is `replaced`, with its `want` or `thing` copied word for word as the `was`, and its `word`, `quote` and `agreed` kept. The only parts that may change are its `terms` and its `agreed`. When a new want uses one of the terms for something else, that term can become a longer name that contains it. An item that should have an `agreed` and doesn't can be given one, but an `agreed` it already has stays as it is.
5. Take the entries after `through`, plus the ones in `asked` that the owner has now answered, and read each one, oldest first:
   - One entry can contain several wants, and the same quote can be both a want and the reason something is ruled out.
   - When the words don't make sense on their own, such as "Agree" or "your pick", read them together with the entry's `about`, and word the want from that. Take from `about` only what the owner agreed to, not its description of how things are now, its reasons, or an option they didn't pick.
   - `Agree` means the owner accepts the pick in `about`. `Disagree` to a yes-or-no question means the other answer.
   - When the owner says yes to something long, such as a whole page or a list, each thing in it is a separate want, just like each screen of a design. Each of those wants quotes the owner's yes, and its `agreed` copies the part of the page or list it comes from. Later words that replace one of them then replace only that one, and the rest still clearly stand. If one of them conflicts with something else the owner said, the later words replace the earlier ones, as step 8 describes. If you can't tell which came later, ask.
   - An answer agrees to what the owner picked or said yes to, and every detail of that is kept. Each part of it is a want of its own, with its own `agreed`, as with a yes to something long. Keep the numbers, names, the words on a button and what happens at the end, and never sum several parts up in one want, because a later step builds only what the wants say. For example, the owner says "yes" to "Show 10 chores at a time, keep a chore added meanwhile for the next 10, and end with Done for today", which is three wants, each with all its details. Nothing they didn't pick becomes a want.
   - `Disagree` to a choice doesn't rule anything out: what the owner says they want instead becomes the want. If they don't say anything else, the entry goes in `nothing`, unless they had agreed to that pick before, in which case the pick is ruled out.
6. Put what the entry asks for in `wants`:
   - A want is about the thing being made: what it does, who it's for, how it looks or reads, how it's built, or where it runs.
   - Words about how or where the app is built or runs, such as a website or an installed app, a server, the language, how data is stored, or how it's installed, are a want that the technical design works from, and later words can replace them as steps 4 and 8 describe. They never go in `ruled_out`, even when they say no or set a limit, because the screens and the requirements are checked against the ruled-out terms, and those know nothing about how the app is built. Who uses the app, and whether what's saved on one device shows on another, are about what people do, so those words can rule something out.
   - Anything about the process of working on it isn't a want, and goes in `nothing`: a question that asks for no change, thanks, the order things are built in, or a remark about one line of code.
   - If the owner repeats something that still stands and adds nothing new, that entry goes in `nothing` too.
   - When the owner says something is missing or wrong, the want is what has to become true, and it keeps what they said is wrong now. "The order page is missing most of the delivery options" becomes "The order page has to offer every delivery option, and the current one is missing most of them". It never says the opposite of their words, as "The order page offers every delivery option" would, because that reads as if the page already does.
   - Don't add anything the owner didn't say, and don't make a want sound better than their words.
7. Put what the entry says no to in `ruled_out`:
   - Words that only say no, such as "leave X out for now", always go in `ruled_out` with their terms, not just inside a want, unless they're about how the app is built or runs, as step 6 describes. They stay there even when a limit already rules the thing out, and changing the limit doesn't replace them.
   - Write each term the way people normally write the name. Keep the capitals of an app or brand name, because a term with a capital letter only matches when it's written that way. When a short name is also an everyday word, use a longer one, such as "LINE app".
   - A term never appears in the owner's words that still stand, such as a page they agreed to. If it would, make the term narrower so it names only what they said no to. For example, saying they don't meet a health law rules out what that law covers, but it doesn't rule out the word "healthcare" when their page says it's for businesses outside healthcare.
   - Words that set a limit are a want, and they also rule out whatever lies outside the limit. They never rule out how the app is built.
   - Check a new limit against every want that still stands and that the limit covers, including each want from an earlier yes to something long. Go through those wants one at a time. A want lies inside the limit only when the owner's words for the limit include it, so judge it by those words, not by which wants the entry's `about` mentions. Each want that lies outside it is replaced by the limit, and when you can't tell whether a want lies outside it, ask about that want, as step 9 describes. For example, the owner says yes to six settings screens: the house's name, the people in it, the chore list, reminder times, colors, and a last screen that shows the week ahead. Later they say "keep settings as short as you can, really just who lives here and the chores". The screens for the name, the reminder times, the colors and the week ahead are each replaced by the later words, even though the last one asks nothing of the owner, and the other two still stand.
   - Things close to what the owner said no to, or inside a limit, aren't ruled out. "Only on this laptop" rules out syncing and using it on other devices, but not saving a file or printing, and it doesn't rule out a server, because whether there is one is up to the technical design. "Only I use it" rules out other people's accounts and signing in, but not sending something to someone by email. "No photos" rules out taking, attaching or showing photos, but not the icons on the page.
   - When the owner said no about one place only, such as "no dates here" about one page, each term includes that place too.
   - When a want uses one of the names for something else, use a longer name as the term, such as "email a receipt" rather than "email".
8. Move what the entry changes to `replaced`:
   - A want is replaced only when later words decide the same thing differently: a different outcome, a new name for the same thing, or removing it, in whole or in part. Later words about the same thing are always a change of mind. "Show prices in dollars" is replaced by a later "Show prices in euros"; "Email a receipt" by "No receipts"; a button "Save draft" by "Call it Keep for later".
   - Compare each new entry with every want that still stands, not only the ones it mentions. Two wants are about the same thing when they settle the same question, such as where something is kept, who decides, or what comes first, even when they're worded differently. For example, "every chore goes on the family calendar unless they already use a chore app" is replaced by a later "the app always keeps the chore list, and each family chooses whether to send it to a calendar or a chore app", because where the chores go is now the family's choice. When you can't tell whether a new entry settles the same question as a want that stands, ask, as step 9 describes.
   - Later words about something nearby, about how it looks, or that add a detail don't replace anything, and both stand. "Each order shows its total" stands alongside a later "Put the total on the right"; so does "A list of recipes" alongside "Let long names wrap", and "Search orders by name" alongside "Group orders by month".
   - When later words change or remove part of a want, what's left is a want too, taken from the later words, and it states everything that still stands.
   - A new name, or one thing swapped for another, also replaces every other want that mentions the old one. Each of those becomes a want again under the new name, taken from the later words.
   - When the owner puts things under one name, such as "Visa and Mastercard should just be listed as Cards", the name covers that whole kind of thing. Another thing of the same kind that was listed on its own, such as "other cards", joins the group too, and no want splits the group back into its parts. When you can't tell whether something belongs in the group, ask, as step 9 describes.
   - When the owner changed something twice, both earlier versions are replaced by the last one.
   - When the owner goes back to something that was replaced, it becomes a want again, taken from the later words, and it replaces everything said before about the same thing.
   - When something that was ruled out is later asked for, move it from `ruled_out` to `replaced`. If the owner allows only part of it, rule out the rest again, based on the later words.
   - When the owner changes a limit, everything the old limit ruled out is replaced along with it. Then, based on the new words, rule out again whatever still lies outside the limit.
9. Ask the owner only when two things they said can't both stand and their words don't say which one does. That happens when they're about different things, such as a want that needs something they ruled out, and when you can't tell whether later words replace an earlier want, as steps 7 and 8 describe:
   - The question gives both quotes, asks which one stands, and suggests an answer. It's about what the owner meant, so it goes straight to them, never through `settle-question`.
   - Until they answer, what stood before still stands, and the later entry goes in `asked`. Sort the rest of that entry right away.
   - Their answer appears in `words.json` as an `answer` or `comment` whose `about` starts with the question. Any later words that settle the question also count as their answer.
   - If they pick the later words, sort those as they say, and they replace the earlier ones. If they pick the earlier words, the later entry goes in `nothing`, unless it contains something else that stands.
   - An answer that only picks one of the two goes in `nothing` too, except an answer that changes an earlier answer: sort that one by what it now says.
   - If the answer says something else, that becomes the want, and it replaces only what it decides differently. The rest of both stands.
10. Write `sorted.json`, and write `wants.json` only if anything in it changed. Leave a file exactly as it is when nothing in it changes, so nothing made from it has to be made again.
11. Write each question that is still open to `open-wants.json`, with the ones already in the file that are still open first. Give each one a `why`, the reason for the pick, and set `title` to what the work is, followed by `: wants`. Delete the file when no question is open.
12. Write the reply to a new file made with `mktemp`. Run `${CLAUDE_SKILL_DIR}/scripts/check_wants.py <the file> <input>=<value> ...` directly, never through `python`, because its first line sets up how it runs. Quote each value so the shell passes it through unchanged, including any apostrophes, backticks and `$`. Fix whatever it reports until it prints `FAILS: 0`. Then reply with exactly what the file contains, with no code fence around it and nothing else.
