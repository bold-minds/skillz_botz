# The step before write-pr: build-task

Its `## Out`, as written:

Returned to the caller:
- The task's branch and the git worktree it was built in, with its commits, committed locally and not pushed.
- The full checks' result, and how long they took.
- The code lines and the test lines this task changed, counted apart, config left out (the Taskfile, the CI workflow and any other build or CI config), summed from the rows the counting command gives, with the command.
- The questions from `skillz:settle-question`, each with its pick; each change a flow script or another task's test needs, with what it is and why, not made; and each default taken below the design, with the design line it falls under.
- This skill's Think answers, one line per question in step 12's form: the verdict, then only quotes, each with where it is. Kept apart from the work, and followed by the command that checked them and what it printed.

