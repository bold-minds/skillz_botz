---
name: settle-question
description: Settle one question that came up in any work from what people said or decided, the work's inputs and the tools already installed (reading only), or hand it back as a default, as a question with one named pick, or as returned when the question falls short. Use before returning any question to a caller, in any kind of work, and whenever a choice comes up that the work can't go on without.
arguments: [question, work, words]
model: sonnet
effort: medium
context: fork
background: false
---

# Settle question

Other skills run it on each question they are about to ask the owner, and wait for it. The owner can also run it.
The skill calls the person the work is for the owner.
The caller is often another skill, so the words, the pick, what only the owner can say and the questions are the owner's, never the caller's.

## In

| Input | What it must hold |
| --- | --- |
| `question` | What must be chosen, and what the work can't do until it is. |
| `work` | The files or folders the question came up in, separated by spaces. |
| `words` | A file that holds the owner's words, what they said or decided that bears on it, with dates where known. |

`work` and `words` may each be none.

## Out

These lines, in this order, and nothing before or after them:

```
Result: settled | default | question | returned
Question: <as given>
Answer: <the answer>
Source: "<quote>" in <file>:<line> | <file>:<line> | tool: <name>
Pick: <one answer the owner can accept as it stands>
Why: <one line>
Lacks: <what the question lacks>
New question: <what must be chosen>; blocks: <what the work can't do until it is>
```

- `settled` has `Answer:` and `Source:`.
- `default` has `Answer:` and `Why:`.
- `question` has `Pick:` and `Why:`.
- `returned` has `Lacks:`.
- Any of them may have `New question:` lines, as many as it needs.
- Every result has `Result:` and `Question:`, and no line that isn't its own.
- `Source:` names a file by its full path.
- When a source quotes a file, the quote is in that file, on that line.
- A pick has no blank left to fill in, and takes nothing for a fact that nobody said.
- Don't reply with a `Would answer:` line that names a tool that isn't installed.

## Think

- Does the answer cover every case the inputs show, such as an empty or missing value?

## Act

1. Check each input against `## In`. When `question` is not given, write nothing and reply `Missing: question: what must be chosen, and what the work can't do until it is`. When it doesn't say what must be chosen, or what the work can't do until it is, the result is `returned`; reply with it, and read nothing else.
2. Only read: never change a file, and never start anything that costs money.
3. Never settle what only the owner can say: what they meant, what to drop, what they like, or an approval. That is always `question`, whatever you found.
4. Read the owner's words, then the work, then other files, then the installed tools, in that order, reading only.
5. When the owner said two different things, the later one stands: a later word that replaces an earlier or provisional one wins.
6. A source has to settle the question, not only mention it. One that only comes near settles nothing, and `Why:` gives it.
7. If anything said, decided or in the inputs settles it, or an installed MCP or tool does, the result is `settled`, with the quote and its file and line, the file and line, or the tool, as `Source:`.
8. When nothing settles it and it is easy to undo, the result is `default`.
9. When nothing settles it and it is hard to undo, the result is `question`. Hard to undo means it would cost more than an hour to change later, or somebody outside would see it.
10. Answer only the question you were given. Anything the work can go on without stays out.
11. When settling it turns up another choice the work can't go on without, such as a case the answer doesn't cover, add a `New question:` line and leave it unanswered: answering it here commits the owner to a choice they never saw.
12. Write the reply to a new file from `mktemp`. Run `${CLAUDE_SKILL_DIR}/scripts/check_result.py <the file> question=<question> work=<work> words=<words>` as it stands, never through `python`: its first line starts it. Fix what it prints until it prints `FAILS: 0`. Then reply with what the file holds, word for word, with no code fence around it and nothing else.
