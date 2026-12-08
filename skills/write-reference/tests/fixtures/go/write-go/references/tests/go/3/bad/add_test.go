package calc

import "testing"

func TestAdd(t *testing.T) {
	tests := []struct {
		a, b int
		want int
	}{
		{0, 0, 0},
		{2, 3, 5},
		{-2, 1, -1},
	}
	for _, tt := range tests {
		if got := Add(tt.a, tt.b); got != tt.want {
			t.Fatalf("got %d, want %d", got, tt.want)
		}
	}
}
