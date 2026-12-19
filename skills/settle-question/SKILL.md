---
name: settle-question
description: Settle one question that came up during the work, using the owner's words, the work's files and the installed tools. If they don't settle it, hand it back as a default, as a question for the owner with one suggested answer, or as returned when the question itself is incomplete. Other skills run it on each question they are about to ask the owner, and wait for the result; the owner can also run it by hand.
arguments: [question, work, words]
model: sonnet
effort: medium
context: fork
background: false
---

# Settle question

The owner is the person the work is for. The caller is often another skill.

## In

| Input | What it must hold |
| --- | --- |
| `question` | What must be chosen, and what the work can't do until it is. |
| `work` | The files or folders the question came up in, separated by spaces. |
| `words` | A file with the owner's words: what they said or decided that bears on the question, with dates where known. |

`work` and `words` can each be left out.

## Out

Reply with these lines, in this order, and nothing before or after them:

```
Result: settled | default | question | returned
Question: <as given>
Answer: <the answer>
Source: "<quote>" in <file>:<line> | "<quote>" (<date>) in <file>:<line> | <file>:<line> | tool: <name>
Pick: <one answer the owner can accept as it stands>
Why: <one line>
Lacks: <what the question lacks>
Would answer: <a tool that isn't installed>; <what it would answer>
New question: <what must be chosen>; blocks: <what the work can't do until it is>
```

- A `settled` result has `Answer:` and `Source:`.
- A `default` result has `Answer:` and `Why:`.
- A `question` result has `Pick:` and `Why:`.
- A `returned` result has `Lacks:`.
- A `default` or `question` result can add a `Would answer:` line for each tool or MCP server that isn't installed but would answer the question, so the owner can choose to install it.
- Any result can add as many `New question:` lines as it needs.
- Every result has `Result:` and `Question:`, and no line that belongs to a different result.
- `Source:` gives the file's full path. When the owner's words give the date of the quote, `Source:` includes it, because when the owner said two different things, the later one stands.
- When `Source:` quotes a file, the quote must be on that line of that file.
- A pick is a complete answer with no blank left to fill in, and it doesn't treat as fact anything that nobody said.

## Think

- Does the answer cover every case the inputs show, such as an empty or missing value?

## Act

1. Check each input against `## In`. If `question` isn't given, don't write anything, and reply `Missing: question: what must be chosen, and what the work can't do until it is`. If the question doesn't say what must be chosen, or what the work can't do until it is chosen, the result is `returned`: reply with it, and don't read anything else.
2. Only read. Don't change any file, and don't start anything that costs money.
3. Don't settle anything only the owner can decide: what they meant, what to drop, what they like, or whether they approve. Those are always a `question`, whatever you found.
4. Look in the owner's words, then the work, then other files, then the installed tools, in that order.
5. When the owner said two different things, the later one stands, and so does anything that replaces something they called provisional.
6. A source has to settle the question, not just mention it. A source that only comes close settles nothing, and you mention it in `Why:`.
7. If anything that was said or decided, anything in the inputs, or an installed MCP server or tool settles it, the result is `settled`. Its `Source:` is the quote with its file and line, and its date when the owner's words give one, just the file and line, or the tool.
8. When nothing settles it, and it is easy to undo or doesn't change what comes next, the result is `default`.
9. When nothing settles it, and it is hard to undo and also changes what comes next, the result is `question`. Hard to undo means it spends money, it would take more than an hour to change later, or someone outside would see it. It changes what comes next when the next piece of work would be built differently depending on the answer. If the answer depends on a fact only the owner knows, pick an answer that doesn't need that fact, and spell it out in full. Never pick one that hands the question back.
10. When nothing settles it, add a `Would answer:` line for each tool or MCP server that isn't installed but would answer the question, and say what it would answer. Don't install it.
11. Answer only the question you were given. Leave out anything the work can go on without.
12. If settling it turns up another choice the work can't go on without, such as a case the answer doesn't cover, add a `New question:` line and leave it unanswered, because answering it here would commit the owner to a choice they never saw.
13. Write the reply to a new file made with `mktemp`. Run `${CLAUDE_SKILL_DIR}/scripts/check_result.py <the file> question=<question> work=<work> words=<words>` directly, never through `python`, because its first line sets up how it runs. Quote each value so the shell passes it through unchanged, including any apostrophes, backticks and `$`. Fix whatever it reports until it prints `FAILS: 0`. Then reply with exactly what the file contains, with no code fence around it and nothing else.
