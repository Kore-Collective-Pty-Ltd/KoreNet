package controller

import (
	"bytes"
	"io"
	"os"
	"path/filepath"
	"sync"
	"testing"
)

func TestAtomicPublicationPreservesOpenReader(t *testing.T) {
	if os.PathSeparator == '\\' {
		t.Skip("Production replacement semantics require Linux")
	}
	dir := t.TempDir()
	path := filepath.Join(dir, "nginx.conf")
	old := bytes.Repeat([]byte("old-config\n"), 1024)
	next := bytes.Repeat([]byte("new-config\n"), 2048)
	if err := os.WriteFile(path, old, 0600); err != nil {
		t.Fatal(err)
	}
	reader, err := os.Open(path)
	if err != nil {
		t.Fatal(err)
	}
	defer reader.Close()
	if err := writeConfigAtomic(path, next, 0600); err != nil {
		t.Fatal(err)
	}
	retained, err := io.ReadAll(reader)
	if err != nil || !bytes.Equal(retained, old) {
		t.Fatalf("Open reader observed rewritten content: %v", err)
	}
	got, err := os.ReadFile(path)
	if err != nil || !bytes.Equal(got, next) {
		t.Fatalf("New reader did not receive full new configuration: %v", err)
	}
	stat, err := os.Stat(path)
	if err != nil || stat.Mode().Perm() != 0600 {
		t.Fatalf("Configuration permissions changed: %v", err)
	}
}

func TestInPlaceWriteDemonstratesShortReadMechanism(t *testing.T) {
	path := filepath.Join(t.TempDir(), "nginx.conf")
	if err := os.WriteFile(path, bytes.Repeat([]byte("a"), 8192), 0600); err != nil {
		t.Fatal(err)
	}
	reader, err := os.Open(path)
	if err != nil {
		t.Fatal(err)
	}
	defer reader.Close()
	if err := os.WriteFile(path, []byte("short"), 0600); err != nil {
		t.Fatal(err)
	}
	buffer := make([]byte, 4083)
	n, err := reader.ReadAt(buffer, 0)
	if n != 5 || err != io.EOF {
		t.Fatalf("Expected truncated live-file read, got %d bytes and %v", n, err)
	}
}

func TestConcurrentReadersSeeOnlyCompleteVersions(t *testing.T) {
	if os.PathSeparator == '\\' {
		t.Skip("Production replacement semantics require Linux")
	}
	path := filepath.Join(t.TempDir(), "nginx.conf")
	first := bytes.Repeat([]byte("A"), 32768)
	second := bytes.Repeat([]byte("B"), 65536)
	if err := writeConfigAtomic(path, first, 0600); err != nil {
		t.Fatal(err)
	}
	var group sync.WaitGroup
	failures := make(chan error, 4)
	for i := 0; i < 4; i++ {
		group.Add(1)
		go func() {
			defer group.Done()
			for j := 0; j < 200; j++ {
				got, err := os.ReadFile(path)
				if err != nil {
					failures <- err
					return
				}
				if !bytes.Equal(got, first) && !bytes.Equal(got, second) {
					failures <- io.ErrUnexpectedEOF
					return
				}
			}
		}()
	}
	for i := 0; i < 50; i++ {
		content := first
		if i%2 == 0 {
			content = second
		}
		if err := writeConfigAtomic(path, content, 0600); err != nil {
			t.Fatal(err)
		}
	}
	group.Wait()
	close(failures)
	for err := range failures {
		t.Error(err)
	}
}

func TestPublicationFailurePreservesTargetAndCleansTemporaryFile(t *testing.T) {
	dir := t.TempDir()
	target := filepath.Join(dir, "nginx.conf")
	if err := os.Mkdir(target, 0700); err != nil {
		t.Fatal(err)
	}
	if err := writeConfigAtomic(target, []byte("candidate"), 0600); err == nil {
		t.Fatal("Expected rename failure against directory")
	}
	entries, err := os.ReadDir(dir)
	if err != nil || len(entries) != 1 || !entries[0].IsDir() {
		t.Fatalf("Original target or temporary-file cleanup failed: %v", err)
	}
}
