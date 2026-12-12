---
name: write-skill
description: Write, revise, split or review a skill as a function whose output, in a fixed format, the next step reads; proven on a real case. Use whenever a skill is created or changed.
---

# Write skill

## In
- What the skill must do, for what kind of work, and when it is used.
- The skill being revised, split or reviewed, if any: its full text.
- In a chain of skills: the step before's `## Out` and the step after's `## In`, as written.
- A real case: inputs of the kind its caller gives, and a folder for the output.
- The `skill-creator` skill.

## Out
- `<skills folder>/<name>/SKILL.md`, and any reference files.
- `<name>/scripts/check-<output>.py`, when a script can check what the next step needs: `python3 check-<output>.py <output folder>` prints each FAIL, then `FAILS: <n>`.
- The skill's output on the real case, in the folder given.
- Returned: where both are, and each check's last line.

## Think
- Is this one job, small enough to come out right in one go?
- In a chain: does `## In` take the step before's `## Out` as written, and does `## Out` give what the next `## In` asks?
- Which steps fit a smaller model or can run at once, and what least context does each need?
- Is every line needed, in scope, with no person, project or date?

## Act
1. Check each input against `## In`. If one is missing or short, write nothing; return which and what it must contain.
2. Load `skill-creator` for layout and description, not its test cases or benchmarks. These steps win.
3. Revising, splitting or reviewing: read the skill first; keep its `name`.
4. Frontmatter: `name` as `[action]-[object]`; a `description` of what it does and when to use it.
5. One job, in as few words as it needs; keep only what the model wouldn't do unasked; move a fixed format into a script. Split off a part that stands alone, needs another model or fresh context, can run alongside, serves another skill, or needs an approval between. Write for every case the skill will meet: no name, phrase or example taken from the real case or a test case, and no fixed list of things the output must always hold; what the output holds comes from the caller's inputs.
6. Write it as a function; whoever runs it is "the caller".
   - `## In`: each input and what it must contain, not where it comes from. For another skill's output, name that skill and output. Name only skills it uses, never a caller.
   - `## Out`: what it returns, where, and its exact headings and line forms.
   - The first Act step checks inputs against `## In`, handing a missing one to the skill that makes it or returning what's missing.
   - Questions go back to the caller with a pick, and so does anything needing approval.
7. `## Think`: questions the model asks itself while working; their answers aren't returned.
8. `## Act`: short imperative steps, a why only where one would be misread. Name each subagent's smallest good model, effort and inputs. Start independent steps together.
9. Where a script can check what the next step needs, write it in `scripts/` and have the skill run it until it passes. No AI judges or graded test cases; chains are proven end to end by script. Its unit tests (`tests/test_*.py`, `unittest`) run side by side and fast, nothing skipped or weakened for speed:
   - Build an expensive fixture once per module or class; a test that changes it works on its own copy.
   - Run a table's independent rows at once, then assert each in its own `subTest`; in processes, not threads, when the code under test swaps `sys.argv`, stdout, the working folder or the environment.
   - No sleeps: wait on the condition, with a timeout.
10. Run `python3 <this SKILL.md's folder>/scripts/check-skill.py <the skill's folder>`; fix until `FAILS: 0`.
11. Run the skill once on the real case in a fresh subagent given only its `## In`, then its own check. Don't rerun; shortfalls go to the caller.
12. Return what `## Out` says.
