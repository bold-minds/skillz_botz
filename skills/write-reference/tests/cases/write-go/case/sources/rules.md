# Go rulings

The owner's rulings on Go code.

1. A wrapped error starts with the name of the function that wraps it, then `: `. For example `fmt.Errorf("ReadConfig: %w", err)`.
2. A table test names its slice `cases` and its loop variable `tc`, and runs each case with `t.Run(tc.name, ...)`.
3. A package's sentinel errors live in its `errors.go`, in one `var` block, each named `Err<Reason>`.
4. A function takes `ctx context.Context` as its first argument.
5. A test file sits in the package it tests, never in an external `_test` package.
