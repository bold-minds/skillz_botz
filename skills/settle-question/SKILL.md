---
name: settle-question
description: Settle one question that came up in any work from what people said or decided, the work's inputs and the tools already installed (reading only), or hand it back as a default, as a question with one named pick, or as returned when the question falls short. Use before returning any question to a caller, in any kind of work, and whenever a choice comes up that the work can't go on without.
---

# Settle question

## In
- The question: what must be chosen, and what the work can't do until it is.
- The work it came up in.
- What people have said or decided that bears on it, in their words, with dates where known; and the work's inputs. Either may be empty.

## Out
Returned, not written. The reply ends with these lines, one per line, in this order, nothing after them and no code fence around them. Only the lines its result takes:

```
Result: settled | default | question | returned
Question: <the question as given>
Answer: <the answer>                                   settled and default only
Source: <a quote with its date, a file, or a tool>     settled only
Pick: <one named answer the caller can accept as it stands>   question only
Why: <one line>                                        default and question only
Missing: <what the question lacks, and what it must contain>  returned only
Would answer: <an MCP that isn't installed>; <what it would answer>   default and question, any number
New question: <what must be chosen>; blocks: <what the work can't do until it is>   any number, never answered
```

## Think
- Does the question say what must be chosen and what the work can't do until it is?
- Does anything said, decided or in the inputs settle it? Where sources disagree, which one replaces the other?
- Could an installed MCP or tool look it up?
- Does the answer cover every case the inputs show, such as an empty or missing value?
- Is it hard to undo, and does it change what comes next?
- Would an MCP that isn't installed answer it?
- Am I answering only the question given?

## Act
1. Check the question against `## In`. If it doesn't say what must be chosen and what the work can't do until it is, return `Result: returned` with `Missing:`.
2. Read what people said or decided, and the work's inputs. Where they disagree, a later word that replaces an earlier or provisional one stands. If they settle it, return `settled`, with the quote and its date, or the file, as `Source:`.
3. Otherwise look it up with any installed MCP or tool, reading only. If one settles it, return `settled` with the tool as `Source:`.
4. If nothing has settled it, add a `Would answer:` line for each MCP that isn't installed but would answer it.
5. Then, if it is hard to undo and changes what comes next, return `question`: `Pick:` is one named answer, the likeliest on what you have; `Why:` says why.
6. Otherwise return `default`: the answer taken, and `Why:`.
7. Answer only the question given. When settling it turns up another choice the work can't go on without, such as a case the answer doesn't cover, add a `New question:` line and leave it unanswered: answering it here commits the caller to a choice it never saw. Anything the work can go on without stays out.
8. Pipe the result lines into `python3 <this SKILL.md's folder>/scripts/check-result.py -`; fix until `FAILS: 0`, then end the reply with them.
