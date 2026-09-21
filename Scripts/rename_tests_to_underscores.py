#!/usr/bin/env python3
"""
Rename test files with hyphens in their names (e.g. test-open-banking-api.py)
to underscore-separated names (test_open_banking_api.py) using `git mv` so git
history is preserved.

Usage:
  python scripts/rename_tests_to_underscores.py

This script only operates on files matching the glob `**/test-*.py`.
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def find_hyphen_tests(root: Path):
    return sorted(root.glob("**/test-*.py"))


def hyphen_to_underscore(p: Path) -> Path:
    return p.with_name(p.name.replace("-", "_"))


def git_mv(src: Path, dst: Path):
    print(f"Renaming: {src} -> {dst}")
    subprocess.check_call(["git", "mv", str(src), str(dst)])


def main():
    files = find_hyphen_tests(ROOT)
    if not files:
        print("No hyphenated test files found.")
        return

    for f in files:
        dst = hyphen_to_underscore(f)
        if dst.exists():
            print(f"Destination already exists, skipping: {dst}")
            continue
        try:
            git_mv(f, dst)
        except subprocess.CalledProcessError as e:
            print(f"git mv failed for {f}: {e}")

    # create a commit if there are staged changes
    try:
        subprocess.check_call(
            [
                "git",
                "commit",
                "-m",
                "chore(tests): rename hyphenated test files to underscores",
            ]
        )
        print("Committed renames.")
    except subprocess.CalledProcessError:
        print("No changes to commit or commit failed.")


if __name__ == "__main__":
    main()
