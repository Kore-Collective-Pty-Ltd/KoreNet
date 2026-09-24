#!/usr/bin/env python3

"""

Recursively remove Git merge/conflict marker lines from text files.



Backup policy: original files are copied to the same path with extension

`.mergebak` before being modified. Binary files and common large dirs are skipped.



Usage examples:

  python tools/remove_merge_markers.py --root "C:\\path\\to\\repo"    # production run

  python tools/remove_merge_markers.py --root . --dry-run                 # list files only

"""

from __future__ import annotations


import argparse

import os

import re

import shutil

import sys

import time

from typing import Tuple


DEFAULT_SKIP_DIRS = {
    ".git",
    "node_modules",
    "venv",
    "env",
    "__pycache__",
    "dist",
    "build",
}


def is_binary_bytes(b: bytes) -> bool:

    return b"\x00" in b


def make_backup(path: str, backup_ext: str) -> str:

    backup_path = path + backup_ext

    if not os.path.exists(backup_path):

        shutil.copy2(path, backup_path)

        return backup_path

    ts = time.strftime("%Y%m%d%H%M%S")

    alt = f"{path}{backup_ext}.{ts}"

    shutil.copy2(path, alt)

    return alt


def process_file(
    path: str, marker_re: re.Pattern, dry_run: bool, backup_ext: str
) -> Tuple[bool, str]:

    try:

        with open(path, "rb") as f:

            b = f.read()

    except Exception as e:

        return False, f"read_error:{e}"

    if is_binary_bytes(b):

        return False, "binary_skipped"

    try:

        text = b.decode("utf-8", errors="replace")

    except Exception as e:

        return False, f"decode_error:{e}"

    lines = text.splitlines(keepends=True)

    new_lines = []

    found = False

    for ln in lines:

        if marker_re.match(ln):

            found = True

            continue

        # handle inline variants like '' or '' or similar

        if re.search(r"(<<+HEAD|>>+HEAD|<{2,}HEAD|>{2,}HEAD)", ln):

            found = True

            cleaned = re.sub(r"(<<+HEAD|>>+HEAD|<{2,}HEAD|>{2,}HEAD)", "", ln)

            if cleaned.strip() == "":

                continue

            new_lines.append(cleaned)

            continue

        new_lines.append(ln)

    if not found:

        return False, "no_markers"

    if dry_run:

        return True, "would_modify"

    try:

        backup = make_backup(path, backup_ext)

    except Exception as e:

        return False, f"backup_failed:{e}"

    try:

        with open(path, "w", encoding="utf-8") as f:

            f.writelines(new_lines)

    except Exception as e:

        # attempt to restore

        try:

            shutil.copy2(backup, path)

        except Exception:

            pass

        return False, f"write_error:{e}"

    return True, backup


def main(argv=None) -> int:

    p = argparse.ArgumentParser(
        description="Recursively remove git merge/conflict marker lines from text files"
    )

    p.add_argument(
        "--root",
        default=".",
        help="Root directory to scan (default: current directory)",
    )

    p.add_argument(
        "--dry-run",
        action="store_true",
        help="List files that would be changed (do not modify)",
    )

    p.add_argument(
        "--skip", default="", help="Comma-separated additional directory names to skip"
    )

    p.add_argument(
        "--backup-ext",
        default=".mergebak",
        help="Backup extension to use for original files",
    )

    p.add_argument("--verbose", action="store_true", help="Print verbose progress")

    args = p.parse_args(argv)

    extra_skip = {x.strip() for x in args.skip.split(",") if x.strip()}

    skip_dirs = DEFAULT_SKIP_DIRS.union(extra_skip)

    # marker: lines that start (optionally whitespace) with 3+ < or > or =

    marker_re = re.compile(r"^\s*(<{3,}|>{3,}|={3,}).*$", flags=re.MULTILINE)

    files_scanned = 0

    files_changed = []

    files_failed = []

    root = os.path.abspath(args.root)

    for dirpath, dirnames, filenames in os.walk(root):

        # modify dirnames in-place to skip directories

        dirnames[:] = [d for d in dirnames if d not in skip_dirs]

        for fname in filenames:

            path = os.path.join(dirpath, fname)

            files_scanned += 1

            success, info = process_file(path, marker_re, args.dry_run, args.backup_ext)

            if success:

                files_changed.append((path, info))

                if args.verbose:

                    print(f"FOUND: {path} -> {info}")

            else:

                if info not in ("no_markers", "binary_skipped"):

                    files_failed.append((path, info))

    print(f"Scanned files: {files_scanned}")

    print(f"Files changed: {len(files_changed)}")

    for pth, info in files_changed:

        if args.dry_run:

            print(f" WOULD MODIFY: {pth}")

        else:

            print(f" MODIFIED: {pth} (backup: {info})")

    if files_failed:

        print(f"Files with errors: {len(files_failed)}")

        for pth, err in files_failed:

            print(f"  {err}: {pth}")

    return 0


if __name__ == "__main__":

    raise SystemExit(main())

#!/usr/bin/env python3

"""Recursively remove Git merge/conflict marker lines from text files.



Usage:

  python tools/remove_merge_markers.py [--dry-run] [--root ROOT] [--skip DIRS] [--backup-ext EXT]



This script will create a backup of any file it modifies using the provided backup extension

(default: .mergebak). It skips common binary and dependency directories.

"""

import os

import sys

import argparse

import re

import shutil

import time


def is_binary_string(bytes_data: bytes) -> bool:

    return b"\x00" in bytes_data


def make_backup(path: str, backup_ext: str) -> str:

    base = path + backup_ext

    if not os.path.exists(base):

        shutil.copy2(path, base)

        return base

    ts = time.strftime("%Y%m%d%H%M%S")

    alt = f"{path}{backup_ext}.{ts}"

    shutil.copy2(path, alt)

    return alt


def process_file(path: str, marker_re: re.Pattern, dry_run: bool, backup_ext: str):

    try:

        with open(path, "rb") as f:

            b = f.read()

    except Exception as e:

        return False, f"read_error:{e}"

    if is_binary_string(b):

        return False, "binary_skipped"

    try:

        text = b.decode("utf-8", errors="replace")

    except Exception as e:

        return False, f"decode_error:{e}"

    lines = text.splitlines(keepends=True)

    new_lines = []

    found = False

    for ln in lines:

        if marker_re.match(ln):

            found = True

            continue

        if re.search(r"<<+HEAD|>>+HEAD", ln):

            found = True

            cleaned = re.sub(r"<<+HEAD|>>+HEAD", "", ln)

            if cleaned.strip() == "":

                continue

            new_lines.append(cleaned)

            continue

        new_lines.append(ln)

    if not found:

        return False, "no_markers"

    if dry_run:

        return True, "would_modify"

    try:

        backup_path = make_backup(path, backup_ext)

    except Exception as e:

        return False, f"backup_failed:{e}"

    try:

        with open(path, "w", encoding="utf-8") as f:

            f.writelines(new_lines)

    except Exception as e:

        try:

            shutil.copy2(backup_path, path)

        except Exception:

            pass

        return False, f"write_error:{e}"

    return True, backup_path


def main(argv=None):

    if argv is None:

        argv = sys.argv[1:]

    parser = argparse.ArgumentParser(
        description="Recursively remove Git merge/conflict marker lines from text files."
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Do not modify files, just print which files would be changed.",
    )

    parser.add_argument(
        "--root",
        default=".",
        help="Root directory to scan (default: current directory).",
    )

    parser.add_argument(
        "--skip",
        default="",
        help="Comma-separated directory names to skip in addition to defaults.",
    )

    parser.add_argument(
        "--backup-ext",
        default=".mergebak",
        help="Backup extension to use for original files.",
    )

    args = parser.parse_args(argv)

    default_skip = {
        ".git",
        "node_modules",
        "venv",
        "env",
        "__pycache__",
        "dist",
        "build",
    }

    extra = (
        {x.strip() for x in args.skip.split(",") if x.strip()} if args.skip else set()
    )

    skip_dirs = default_skip.union(extra)

    marker_re = re.compile(r"^\s*(<{3,}|>{3,}|={3,}).*$", flags=re.MULTILINE)

    files_scanned = 0

    files_changed = []

    files_failed = []

    for dirpath, dirnames, filenames in os.walk(args.root):

        dirnames[:] = [d for d in dirnames if d not in skip_dirs]

        for fname in filenames:

            path = os.path.join(dirpath, fname)

            files_scanned += 1

            success, info = process_file(path, marker_re, args.dry_run, args.backup_ext)

            if success:

                files_changed.append((path, info))

            else:

                if info not in ("no_markers", "binary_skipped"):

                    files_failed.append((path, info))

    print(f"Scanned files: {files_scanned}")

    print(f"Files changed: {len(files_changed)}")

    for p, info in files_changed:

        if args.dry_run:

            print(f" WOULD MODIFY: {p}")

        else:

            print(f" MODIFIED: {p} (backup: {info})")

    if files_failed:

        print(f"Files with errors: {len(files_failed)}")

        for p, err in files_failed:

            print(f"  {err}: {p}")

    return 0


if __name__ == "__main__":

    sys.exit(main())
