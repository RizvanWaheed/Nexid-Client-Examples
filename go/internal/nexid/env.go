// Package nexid holds what every Go example shares: settings from examples/.env, the issuer and its discovery
// document, token requests and a client-credentials token cache. Standard library only.
package nexid

import (
	"bufio"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"sync"
)

var (
	fileOnce   sync.Once
	fileValues map[string]string
)

// Required returns a setting or exits with a hint to run the seed. A variable set in the environment wins over
// examples/.env (written by `python3 examples/seed/seed.py`).
func Required(key string) string {
	if v := Optional(key, ""); v != "" {
		return v
	}
	fmt.Fprintf(os.Stderr, "%s is not set. Run `python3 examples/seed/seed.py` against the running stack, or set it in the environment.\n", key)
	os.Exit(2)
	return ""
}

// Optional returns a setting, or fallback when it is empty.
func Optional(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	fileOnce.Do(loadFile)
	if v := fileValues[key]; v != "" {
		return v
	}
	return fallback
}

// loadFile finds examples/.env from the working directory upwards (the examples run from the repository, examples/ or
// examples/go).
func loadFile() {
	fileValues = map[string]string{}
	dir, err := os.Getwd()
	if err != nil {
		return
	}
	for {
		for _, candidate := range []string{filepath.Join(dir, ".env"), filepath.Join(dir, "examples", ".env")} {
			if values, ok := parse(candidate); ok {
				fileValues = values
				return
			}
		}
		parent := filepath.Dir(dir)
		if parent == dir {
			return
		}
		dir = parent
	}
}

// parse reads KEY=value lines (# comments, optional quotes); ok only for the examples' file (it holds NEXID_ISSUER).
func parse(path string) (map[string]string, bool) {
	f, err := os.Open(path)
	if err != nil {
		return nil, false
	}
	defer f.Close()
	values := map[string]string{}
	scanner := bufio.NewScanner(f)
	for scanner.Scan() {
		line := strings.TrimSpace(scanner.Text())
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		key, value, found := strings.Cut(line, "=")
		if !found {
			continue
		}
		value = strings.TrimSpace(value)
		if len(value) >= 2 && (value[0] == '"' || value[0] == '\'') && value[len(value)-1] == value[0] {
			value = value[1 : len(value)-1]
		}
		values[strings.TrimSpace(key)] = value
	}
	_, ok := values["NEXID_ISSUER"]
	return values, ok
}

// List splits a comma-separated setting.
func List(key string) []string {
	var out []string
	for _, item := range strings.Split(Optional(key, ""), ",") {
		if item = strings.TrimSpace(item); item != "" {
			out = append(out, item)
		}
	}
	return out
}
