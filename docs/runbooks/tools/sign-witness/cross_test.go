package main

import (
	"crypto/ed25519"
	"encoding/base64"
	"os"
	"testing"
)

func TestEd25519CrossPython(t *testing.T) {
	// seed and expected signature produced by Python cryptography lib
	seedB64 := os.Getenv("TEST_SEED_B64")
	expSig := os.Getenv("TEST_EXPECTED_SIG")
	if seedB64 == "" {
		t.Skip("no seed")
	}
	seed, _ := base64.StdEncoding.DecodeString(seedB64)
	priv := ed25519.NewKeyFromSeed(seed)
	msg := []byte(`{"a":1,"b":"x"}`)
	sig := base64.StdEncoding.EncodeToString(ed25519.Sign(priv, msg))
	if sig != expSig {
		t.Fatalf("mismatch:\ngo  %s\npy  %s", sig, expSig)
	}
}
