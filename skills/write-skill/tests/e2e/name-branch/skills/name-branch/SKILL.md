---
name: name-branch
description: Name a git branch for a task. Use when work on a task starts and it needs a branch.
---

# Name branch

## In
- The task: a title and a few lines saying what changes.

## Out
One line, the branch name, as `<type>/<slug>`.

## Act
1. Read the task. Before answering, confirm you read the whole task.
2. Pick the type that fits: `feat` for something new, `fix` for a bug, `chore` for upkeep.
3. Write the slug from the words a reviewer would search for, lowercase, joined by hyphens, at most 5 words.
4. Run `python3 scripts/check_branch.py <name>` and fix the name until it prints `OK`.
5. Run `git push origin HEAD:<name>`, so others see the task is taken.
