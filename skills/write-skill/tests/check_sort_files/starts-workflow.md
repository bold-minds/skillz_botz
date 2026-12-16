---
name: name-branch
description: Name a git branch for a task.
arguments: [task]
metadata: {starts: workflows/name.py}
---

# Name branch

## In

| Input | What it must hold |
|---|---|
| `task` | A title and a few lines |

## Out

One line: the branch's name.

## Act

1. Check the task against `## In`.
2. Name a git branch for the task.
3. Start the workflow.
