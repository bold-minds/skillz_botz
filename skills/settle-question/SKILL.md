---
name: settle-question
description: Settle one question that came up in work, from the owner's words, the work's files and the installed tools, or hand it back as a default, as a question with one pick, or as returned when the question falls short. Other skills run it on each question they are about to ask the owner, and wait for it; the owner can also run it by hand. Use before any question goes to the owner.
arguments: [question, work, words]
model: sonnet
effort: medium
context: fork
background: false
---

# Settle question

## In

| Input | What it must hold |
| --- | --- |
| `question` | what must be chosen, and what the work can't do until it is |
| `work` | the files or folders the question came up in, separated by spaces |
| `words` | a file that holds the owner's words; it may be none |

## Out

Returned, not written. Reply with these lines, one per line, in this order, nothing before or after them and no code fence:

```
Result: settled | default | question | returned
Question: <as given>
Answer: <the answer>
Source: "<quote>" in <file>:<line> | <file>:<line> | tool: <name>
Pick: <one answer the owner can accept as it stands>
Why: <one line>
Missing: <what the question lacks>
New question: <what must be chosen>; blocks: <what the work can't do until it is>
```

- `settled` has `Answer:` and `Source:`.
- `default` has `Answer:` and `Why:`.
- `question` has `Pick:` and `Why:`.
- `returned` has `Missing:`.
- Any result may have `New question:` lines, as many as it needs.
- Every result has `Result:` and `Question:`, and no line that isn't its own.
- Each line is given once, except `New question:`, and none has an empty value.
- Never add a `Would answer:` line for a tool that isn't installed.
- When a source quotes a file, the quote is in that file, on that line.

## Think

- Does the answer cover every case the work shows, such as an empty or missing value?

## Act

1. Check `work` against `## In`. When it is missing, write nothing and reply `Missing: work: <what it must hold>`; a `question` that falls short is `returned`, not missing.
2. When the question doesn't say what must be chosen, or what the work can't do until it is, reply `returned`.
3. Look in this order, reading only: the owner's words, the work, other files, the installed MCPs and tools. Never change a file or start anything that costs money.
4. When two words differ, the later one stands, and so does one that replaces an earlier or provisional one.
5. A source has to settle the question, not only mention it. When one only comes near, reply `question`, and `Why:` gives the near miss.
6. When a source settles it, reply `settled`, with `Source:` the quote and its file and line, the file and line, or the tool.
7. What only the owner can say, such as what they meant, what to drop, what they like or an approval, is always `question`, whatever was found.
8. When nothing settles it and it is easy to undo, reply `default`: the answer taken, and `Why:`.
9. When nothing settles it and it is hard to undo, reply `question`, `Pick:` the likeliest answer. Hard to undo means it would cost more than an hour to change later, or somebody outside would see it.
10. Answer only the question given. Another choice the work can't go on without, such as a case the answer doesn't cover, is a `New question:` line, never answered here: answering it commits the owner to a choice they never saw. Anything the work can go on without stays out.
11. Write the reply to a temporary file, run `${CLAUDE_SKILL_DIR}/scripts/check_result.py` on it with each input as `<input>=<value>`, and fix what it prints until it prints `FAILS: 0`. Then reply with what the file holds, word for word, and nothing else.
