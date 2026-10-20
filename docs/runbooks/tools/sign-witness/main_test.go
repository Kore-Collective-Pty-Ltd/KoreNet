package main

import (
	"bytes"
	"encoding/json"
	"os"
	"testing"
)

func TestCanonicalizeMatchesPython(t *testing.T) {
	raw, err := os.ReadFile("canon_vectors.json")
	if err != nil {
		t.Fatal(err)
	}
	var pairs []struct {
		In       any    `json:"in"`
		Expected string `json:"expected"`
	}
	if err := json.Unmarshal(raw, &pairs); err != nil {
		t.Fatal(err)
	}
	for i, p := range pairs {
		// re-decode input with UseNumber to mirror runtime path
		inRaw, _ := json.Marshal(p.In)
		dec := json.NewDecoder(bytes.NewReader(inRaw))
		dec.UseNumber()
		var v any
		if err := dec.Decode(&v); err != nil {
			t.Fatal(err)
		}
		got := canonicalize(v)
		if got != p.Expected {
			t.Errorf("vector %d:\n got      %s\n expected %s", i, got, p.Expected)
		}
	}
}
