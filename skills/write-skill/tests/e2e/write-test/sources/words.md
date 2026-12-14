# What I want from the test writer

Read the function and its callers before you write anything.
Write one test for each behavior, and name it for the behavior.
Put the test in the test file beside the function's file.
Run the tests before you reply.
Reply with the test file's path on one line.

## When the code is Go

Use a table of cases and run each with `t.Run`.
Call `t.Parallel()` first in every test and in every case.
Compare values with `cmp.Diff`, never with `reflect.DeepEqual`.
Name a test like this:

```go
func TestSlug_LowersCase(t *testing.T) {
	t.Parallel()
}
```

Put a helper in `helpers_test.go` and start it with `t.Helper()`.
