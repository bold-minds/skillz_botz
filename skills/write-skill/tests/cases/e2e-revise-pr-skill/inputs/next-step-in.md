# The step after write-pr: opening the PRs

The next step opens one PR per task, from the main session, with
`gh pr create --base <base> --head <branch> --title <title> --body-file <file>`.

For each task it reads one file, `<task id>.pr.md` (for example `T3.pr.md`), in this form:

```
Branch: <the task's branch>
Base: <the branch it builds on>
Title: <what the PR adds, under about 70 characters>

<the description in Markdown, the rest of the file>
```
