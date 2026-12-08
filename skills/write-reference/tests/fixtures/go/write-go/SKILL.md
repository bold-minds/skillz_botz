---
name: write-go
description: Write or change Go code for a service, to the team's standards, and say which files changed. Use whenever Go code is written or changed.
---

# Write go

Before writing or changing Go code, read references/go.md.

## In
- What the code must do, and the package it goes in.

## Out
- The Go files, and a returned line `Changed: <file>` for each.

## Think
- Is this one job for one function?

## Act
1. Check the request against `## In`. If it is missing, return what it must contain.
2. Write the code, with tests beside it.
3. Run `go vet ./...` and return each `Changed:` line.
