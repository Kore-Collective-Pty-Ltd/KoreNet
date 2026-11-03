package controller

import (
	"errors"
	"os"
	"path/filepath"
)

// Publish by rename so an NGINX master holding the old file keeps a complete inode.
func writeConfigAtomic(filename string, content []byte, mode os.FileMode) (result error) {
	file, err := os.CreateTemp(filepath.Dir(filename), ".nginx-config-*")
	if err != nil {
		return err
	}
	name := file.Name()
	closed := false
	defer func() {
		if !closed {
			result = errors.Join(result, file.Close())
		}
		if err := os.Remove(name); err != nil && !os.IsNotExist(err) {
			result = errors.Join(result, err)
		}
	}()
	if err := file.Chmod(mode); err != nil {
		return err
	}
	if _, err := file.Write(content); err != nil {
		return err
	}
	if err := file.Sync(); err != nil {
		return err
	}
	err = file.Close()
	closed = true
	if err != nil {
		return err
	}
	return os.Rename(name, filename)
}
