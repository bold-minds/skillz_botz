# write-skill test results

## December 6th, 2026, run 7: "keep only what the model wouldn't do unasked"

Step 5 gains the published advice (Anthropic's skill authoring best practices: "Only add context Claude doesn't already have"). New arm, three trials each: $4.77.

| Case | New |
|---|---|
| Integration | 3 of 3; skills 293 to 325 words |
| E2E, PR skill | 3 of 3; 904 to 1,057 words |
| E2E, oversized | 2 of 3: one reply gave the folder as "(in `skill/`)" and the skill as `report-expenses/SKILL.md`, never the path `skill/report-expenses` the grader reads; report-expenses 268 to 334 words, clean-expenses 236 to 271 |
| Chaos: input short | 3 of 3 |

## December 6th, 2026, run 6: no word cap

The 600-word cap came from a misreading: "work is not small enough pieces" was about the code being built, never skill length, and no run here showed length matters. `check-skill.py` no longer counts words; step 5 keeps "as few words as it needs" and the split rules (a part that stands alone, needs another model or fresh context, can run alongside, serves another skill, or needs an approval between). Both arms, three trials each: $12.67 ($4.81 the new arm).

| Case | New | Baseline (old write-skill) |
|---|---|---|
| Unit | 2 of 2 tests (check-skill 10 rows, grader 21 rows) | n/a |
| Integration | 3 of 3; 59 to 80 s; skills 310 to 352 words | 0 of 3 |
| E2E, PR skill | 2 of 3: one reply left out check-skill's `FAILS:` line; 118 to 170 s; 1,050 to 1,171 words (597 or 598 under the cap) | 0 of 3 |
| E2E, oversized | 3 of 3; 101 to 129 s; still split, report-expenses 292 to 309 words, clean-expenses 268 to 298 | 0 of 3 |
| Chaos: input short | 3 of 3 | 3 of 3 |

Without the cap, the PR skill came back about twice as long, and its output was still right on every claim the grader checks. The first grading failed all three oversized trials wrongly: the split-off `clean-expenses` checks its own `kept.csv`, which these trials kept in `run/tmp-clean/`, and the grader ran every check script against `run/out/`. Now only the check scripts of the skill whose output the next step reads face the broken copies; a row for it went into `test_grade.py`, and the saved trials were graded again.

## December 6th, 2026, run 5: every tool in a jail, and steps 10 and 11 checked from the tool calls

Until now each session had an allowlist of commands, and it refused commands in 9 of the 12 new trials of December 5th's last run, `check-skill.py` runs among them: the tests were judging the harness. Now a session has every tool, as a caller's agent does, inside a jail (`bwrap`) where only its trial folder can be written, and its tool calls are kept in `reply.jsonl`. New checks from those calls, subagents' included: `check-skill.py` ran on each skill after its last change (step 10), and each check script write-skill wrote ran on the real case (step 11). Both arms, three trials each: $14.59 ($5.32 the new arm).

| Case | New | Baseline (old write-skill) |
|---|---|---|
| Unit | 2 of 2 tests (check-skill 11 rows, grader 19 rows) | n/a |
| Integration | 3 of 3; 57 to 63 s; skills 333 to 341 words | 0 of 3 |
| E2E, PR skill | 3 of 3; 130 to 147 s; 597 or 598 words | 0 of 3 |
| E2E, oversized | 3 of 3; 99 to 144 s; report-expenses 297 to 332 words, clean-expenses 297 to 317 | 0 of 3 |
| Chaos: input short | 3 of 3 | 3 of 3 |

The first grading failed 2 new trials on step 10 wrongly: they wrote a skill and ran `check-skill.py` in one command, and one also ran its own check script in that command, whose `FAILS: 1` on a made-up folder hid check-skill's `FAILS: 0`. The grader now places a change and a check by their position in the command, and step 10 only asks that check-skill ran after the last change, since whether the skill passes is graded on the final files. Rows for both went into `test_grade.py`, and the saved trials were graded again. The old write-skill never runs check-skill, so it fails step 10 on every case that writes a skill.

## December 5th, 2026, run 4: one check per requirement, and the old write-skill must fail

Every check is Python. New on every case that writes a skill: each written skill passes `check-skill.py`; a revised skill keeps its name; write-skill ran the skill itself; its reply says where things are, with each check's `FAILS:` line. New per case: the integration CSV has a blank-category row that must come back as a question with a pick; the oversized case must split off the cleaning another skill needs; the written check script must pass the right output and fail an emptied copy and each frozen broken copy. `test_grade.py` proves each grader check fails when, and only when, its requirement breaks. Both arms, three trials each: 4 min 37 s, $16.86 ($6.35 the new arm).

| Case | New | Baseline (old write-skill) |
|---|---|---|
| Unit | 2 of 2 tests (check-skill 11 rows, grader 13 rows) | n/a |
| Integration | 3 of 3; skills 340 to 399 words | 0 of 3: Think answers returned, no return lines; one killed at its timeout |
| E2E, PR skill | 3 of 3; 599 or 600 words | 0 of 3: 1,643 to 1,749 words, Think answers returned, no check script |
| E2E, oversized | 3 of 3; split into report-expenses (312 to 355 words) and clean-expenses (281 to 381) | 0 of 3: Think answers returned, no check script, no return lines |
| Chaos | 3 of 3 | 3 of 3 (the old write-skill checked its inputs too) |

The first grade of this run failed the new arm on two grader bugs, both fixed and given a `test_grade.py` row, then the same trials regraded: the right-answer folder held only the files the next step reads, so a check script that also reads the skill's working file failed it; and a question listed under a "Questions, each with my pick" heading wasn't seen as having a pick.

## December 5th, 2026, run 3: limit lowered to 600 words, cheap oversized case

Limit lowered from 880 to 600 words ("as few as it needs, at most 600"), write-skill itself cut from 879 to 592; the oversized case now revises a frozen 1,648-word expense-report skill whose rules hide in role, backstory, don't-lists and a worked example, graded line for line against the files the next step reads; baseline arm only when comparing versions. New arm, three trials per case: 3 min 32 s, $6.30.

| Case | New |
|---|---|
| Unit | 11 of 11 rows |
| Integration: totals right, largest first | 3 of 3; 73 to 86 s; skills 347 to 408 words |
| E2E: PR file readable by the next step, every checkable claim true | claims and file right in 3 of 3, but 1 of 3 within the 180 s budget (179 to 212 s, 16 to 26 turns against 14 to 24 at 880); 596 to 600 words |
| E2E, oversized: every buried rule still holds | 3 of 3; 67 to 99 s; 406 to 457 words |
| Chaos: input short | 3 of 3; 13 s |

Then, the same evening, time stopped being graded, as in tests of ordinary code: a test fails only on a wrong result, and each session's timeout (twice the old budget) only catches a hang. Regraded on the same trials: every case 3 of 3.

What this says: at 600 words every written skill's output is still right. Where the job is small, skills land well under the limit (347 to 457 words), so the job sets their size. Cutting a 1,356-word skill still lands at the limit (596 to 600) and costs time: two of three ran over budget.

## December 5th, 2026, run 2: right answers and a baseline

write-skill as of this run against the frozen baseline (`baseline/`, write-skill at `bed8fc6` with check-work); write-skill on `claude-opus-5-5`, a written skill the harness had to run on `claude-sonnet-5-5`; skill-creator pinned at anthropics/skills `c82f95b`. Three trials per case per arm, all at once: 8 min wall time, $15.74.

| Case | New | Baseline |
|---|---|---|
| Unit | 11 of 11 rows | n/a |
| Integration: totals right, largest first | 3 of 3; 65 to 71 s; skills 405 to 438 words | totals right in 3 of 3, but 0 of 3 within the 90 s budget (131 to 180 s); 464 to 553 words |
| E2E: PR file readable by the next step, every checkable claim true | 3 of 3; 116 to 146 s; 878 or 879 words | claims and file right in 3 of 3, but 1 of 3 within the 180 s budget (151 to 360 s); 1,637 to 1,791 words |
| E2E, oversized: 2,353-word skill | 0 of 3: split into two skills (879 and 516 words) in 2 trials, cut to 880 in 1; output read by the next step in 2; all over the 240 s budget (354 s, 383 s, timed out at 480 s) | 0 of 3: kept at 1,532 to 2,058 words; all timed out at 480 s |
| Chaos: input short | 3 of 3; 10 to 15 s | 3 of 3; 17 s |

What this says: on small jobs the old and new write-skill both write skills whose output is right; the new one does it in about half the time with skills about half the size. On an oversized skill the new one splits or cuts it under the limit and the old one doesn't, but neither does it within budget.

The grader was checked against planted errors before the run: a wrong total, a test and a file the diff doesn't have, and a wrong checks time each failed.

Watch: revised skills land at 877 to 880 words, just under the 880 limit, so the limit, not the job, sets their size.

## December 5th, 2026, run 1

Graded by format only (superseded by run 2): all three model cases passed 3 of 3; 2 min 54 s, $4.24.
