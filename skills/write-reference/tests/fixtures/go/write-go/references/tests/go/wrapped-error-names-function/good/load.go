package config

import (
	"fmt"
	"os"
	"strconv"
	"strings"
)

// LoadPort reads the file at path and returns the port number in it.
func LoadPort(path string) (int, error) {
	b, err := os.ReadFile(path)
	if err != nil {
		return 0, fmt.Errorf("LoadPort: %w", err)
	}
	n, err := strconv.Atoi(strings.TrimSpace(string(b)))
	if err != nil {
		return 0, fmt.Errorf("LoadPort: %w", err)
	}
	return n, nil
}
