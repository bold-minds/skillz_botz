# settle-question test results

## December 5th, 2026, run 1: rewritten through write-skill

settle-question rewritten by write-skill (`claude-opus-5-5`, 104 s, $0.62): 600 words, a fixed result block every caller reads, a new `returned` result, no Think answers, and `scripts/check-result.py`, which the skill runs on its own result. Old graded `evals/` removed. Both arms, three trials each on `claude-sonnet-5-5`: 31 s wall time, $3.41 ($1.86 the new arm).

| Case | New | Baseline (old settle-question) |
|---|---|---|
| Unit | 2 of 2 tests (check-result 14 rows, grader 20 rows) | n/a |
| Settled from quotes | 3 of 3 | 0 of 3 |
| Settled from a tool | 3 of 3 | 0 of 3 |
| Default | 3 of 3 | 0 of 3 |
| Question, hard to undo | 2 of 3: one trial left out the `Would answer:` line naming the Stripe MCP | 0 of 3 |
| Chaos: question short | 3 of 3 | 0 of 3 |

The old settle-question's judgment was right on every case: it settled from the later quote, found `trunk` with git, took a default, returned the currency as a question with a pick, and sent back the short question. It fails on what changed: no result block a caller can read, and Think answers returned.

## December 6th, 2026, run 2: step 6 made "always check", reverted

Step 6 changed to "always check which MCP that isn't installed would answer it". New arm only, 30 s, $1.80. Worse: 10 of 15 trials passed (run 1: 14 of 15), so step 6 went back to run 1's words.

| Case | New |
|---|---|
| Settled from quotes | 3 of 3 |
| Settled from a tool | 1 of 3: two trials took git's answer as a default and named a GitHub MCP |
| Default | 2 of 3: one trial invented a "user-preferences MCP" |
| Question, hard to undo | 2 of 3: one trial left out the Stripe MCP again, asking for the business country as a new question |
| Chaos: question short | 3 of 3 |

## December 6th, 2026, run 3: the MCP check only when nothing settled it

Step 6 moved up to step 4: "If nothing has settled it, add a `Would answer:` line for each MCP that isn't installed but would answer it", before question or default. Then six more trials each of run 1's words and run 3's words on the three cases that slipped, to tell the change from chance (about $3).

| Case | Run 1 words, 6 trials | Run 3 words, 3 + 6 trials |
|---|---|---|
| Settled from a tool | 1 of 6 | 4 of 9 |
| Default | 6 of 6 | 9 of 9 |
| Question, hard to undo | 3 of 6 | 5 of 9 |

Run 1's 14 of 15 was luck: its words fail the same two cases as often. Both misses trace to the cases, not the skill:
- **Question, hard to undo:** `project-notes.md` says the Stripe account's business country hasn't been set, so a Stripe MCP has nothing to answer with. The trials that left the line out asked for the business country as a new question instead, which is right.
- **Settled from a tool:** git shows `trunk` is the only other branch, but nothing in the repo records it as the target, so trials split between `settled` and a `default` taken from git.

## December 6th, 2026, run 4: the two cases fixed

- `question-hard-to-undo`: the notes now say the account's business country was set when it was made but nobody wrote down which, so a Stripe MCP would answer it.
- `settled-from-tool`: `export-command` now tracks `trunk`, git's own record of where the branch goes.

Both arms, 3 trials, then 6 more of the new arm on the two fixed cases. $4.07 in all.

| Case | New | Baseline (old settle-question) |
|---|---|---|
| Unit | 2 of 2 tests | n/a |
| Settled from quotes | 3 of 3 | 0 of 3 |
| Settled from a tool | 9 of 9 | 0 of 3 |
| Default | 3 of 3 | 0 of 3 |
| Question, hard to undo | 8 of 9: one trial wrote `New question: ...; blocks confirming ...` without the colon | 0 of 3 |
| Chaos: question short | 3 of 3 | 0 of 3 |

`scripts/check-result.py` catches the missing colon, so that trial skipped step 8 or changed the lines after it. The replies don't show which: `--output-format json` keeps no tool calls.

## December 6th, 2026, run 5: every tool in a jail, and step 8 checked from the tool calls

Until now each session could run only reading, `git` and `python3`, and that refused commands in 17 of run 4's 27 trials, step 8's `cat ... | python3 check-result.py -` among them: the tests were judging the harness. Now a session has every tool, as a caller's agent does, inside a jail (`bwrap`) where only its trial folder can be written, and its tool calls are kept in `transcript.jsonl`. New check: `check-result.py` ran on the very lines returned and printed `FAILS: 0`. Both arms, three trials each: $1.65 ($0.89 the new arm), half run 4's cost.

| Case | New | Baseline (old settle-question) |
|---|---|---|
| Unit | 2 of 2 tests (check-result 14 rows, grader 24 rows) | n/a |
| Settled from quotes | 3 of 3 | 0 of 3 |
| Settled from a tool | 2 of 3: one trial checked its lines, then returned a reworded `Source:` line | 0 of 3 |
| Default | 3 of 3 | 0 of 3 |
| Question, hard to undo | 3 of 3 | 0 of 3 |
| Chaos: question short | 3 of 3 | 0 of 3 |
