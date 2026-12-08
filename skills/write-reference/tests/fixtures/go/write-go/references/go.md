# Go

Read when: writing or changing Go code or Go tests.

## Errors

**R1. Start the message of a wrapped error with the name of the function that wraps it, then `: `.**
Source: rules.md, "A wrapped error starts with the name of the function that wraps it"
Good:
```go
func ReadConfig(path string) ([]byte, error) {
	b, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("ReadConfig: %w", err)
	}
	return b, nil
}
```
Bad:
```go
func ReadConfig(path string) ([]byte, error) {
	b, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("failed to read file: %w", err)
	}
	return b, nil
}
```

**R2. Declare a package's sentinel errors in its `errors.go`, in one `var` block, each named `Err<Reason>`.**
Source: rules.md, "A package's sentinel errors live in its `errors.go`"
Good:
```go
// errors.go
var (
	ErrEmpty   = errors.New("empty")
	ErrTooLong = errors.New("too long")
)
```
Bad:
```go
// parse.go
var ErrEmpty = errors.New("empty")
```

## Tests

**R3. Name a table test's slice `cases` and its loop variable `tc`, and run each case with `t.Run(tc.name, ...)`.**
Source: rules.md, "A table test names its slice `cases` and its loop variable `tc`"
Good:
```go
cases := []struct {
	name string
	in   string
	want int
}{{"empty", "", 0}}
for _, tc := range cases {
	t.Run(tc.name, func(t *testing.T) {
		if got := Len(tc.in); got != tc.want {
			t.Fatalf("got %d, want %d", got, tc.want)
		}
	})
}
```
Bad:
```go
tests := []struct {
	in   string
	want int
}{{"", 0}}
for _, tt := range tests {
	if got := Len(tt.in); got != tt.want {
		t.Fatalf("got %d, want %d", got, tt.want)
	}
}
```
