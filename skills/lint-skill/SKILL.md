---
name: lint-skill
description: Lint one skill folder by reading its files, running nothing - its SKILL.md's frontmatter and sections, the files it names, its check scripts and their tests files, and its sample cases. Use after every change to a skill, before run-skill.
model: haiku
---

# Lint skill

## In

- **A skill folder:** the folder that holds the skill's SKILL.md, such as `skills/<name>/`.

## Out

- The lines `scripts/lint_skill.py` prints, as printed: a `FAIL L<n>: <what>. Fix: <how>` line for each break, then `lint-skill: FAILS: <n>`.

Done: none: the script's lines are the result, and nothing in them is left to judge.

## Think

- Is the folder given the one that holds SKILL.md, and not its parent or a file in it?

## Act

1. Check the input against `## In`. If no folder is given, or it holds no SKILL.md, reply `Missing: skill folder: the folder that holds the skill's SKILL.md`.
2. Run `<this SKILL.md's folder>/scripts/lint_skill.py <skill folder>`.
3. Reply with its lines as printed.
