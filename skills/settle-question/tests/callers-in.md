# What every caller of settle-question reads

The result is the last thing in the reply: these lines, one per line, nothing after them. A caller reads the `Result:` line, then the lines for that result.

```
Result: settled | default | question | returned
Question: <the question as given>
Answer: <the answer>                                   settled and default only
Source: <where it came from: a quote with its date, a file, or a tool>   settled only
Pick: <one named answer, the caller can accept as it stands>             question only
Why: <one line>                                        default and question only
Missing: <what the question lacks, and what it must contain>            returned only
Would answer: <an MCP that isn't installed>; <what it would answer>     default and question, any number
New question: <what must be chosen>; blocks: <what the work can't do until it is>   any number, never answered
```
