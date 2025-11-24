package main

import (
	"log"
	"os"
	"strconv"
)

func main() {
	raw, err := os.ReadFile("remote_flag.png")
	if err != nil {
		log.Fatalf("read failed: %v", err)
	}

	// Treat file contents as a Go-style quoted string with escapes.
	s := string(raw)
	unquoted, err := strconv.Unquote("\"" + s + "\"")
	if err != nil {
		log.Fatalf("unquote failed: %v", err)
	}

	if err := os.WriteFile("remote_flag_real.png", []byte(unquoted), 0644); err != nil {
		log.Fatalf("write failed: %v", err)
	}
}

