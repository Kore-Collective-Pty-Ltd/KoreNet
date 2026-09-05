#!/usr/bin/env python3
"""
Safely remove git merge/conflict markers from specific files provided as arguments.
Creates a `.mergebak` backup (timestamped if collision) next to each modified file.
Usage: python Tools/clean_specific_files.py path1 path2 ...
"""

from __future__ import annotations

import os
import re
import shutil
import sys
import time

MARKER_LINE_RE = re.compile(r"^\s*(<{3,}|>{3,}|={3,}).*$")
INLINE_HEAD_RE = re.compile(r"(?:<{2,}HEAD|>{2,}HEAD)")
MERGED_COMMON_RE = re.compile(r"\|{7} merged common ancestors")


def is_binary_bytes(b: bytes) -> bool:
    return b"\x00" in b


def make_backup(path: str, ext: str = ".mergebak") -> str:
    base = path + ext
    if not os.path.exists(base):
        shutil.copy2(path, base)
        return base
    ts = time.strftime("%Y%m%d%H%M%S")
    alt = f"{path}{ext}.{ts}"
    shutil.copy2(path, alt)
    return alt


def clean_text(text: str) -> (str, bool):
    lines = text.splitlines(keepends=True)
    new_lines = []
    changed = False
    for ln in lines:
        if MARKER_LINE_RE.match(ln):
            changed = True
            continue
        if MERGED_COMMON_RE.search(ln):
            changed = True
            continue
        if INLINE_HEAD_RE.search(ln):
            cleaned = INLINE_HEAD_RE.sub("", ln)
            if cleaned.strip() == "":
                changed = True
                continue
            changed = True
            new_lines.append(cleaned)
            continue
        new_lines.append(ln)
    return "".join(new_lines), changed


def process(path: str) -> (bool, str):
    if not os.path.exists(path):
        return False, "not_found"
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
    # strip common BOM if present so marker lines at start of file are detected
    if text.startswith("\ufeff"):
        text = text.lstrip("\ufeff")
    new_text, changed = clean_text(text)
    if not changed:
        return False, "no_markers"
    try:
        backup = make_backup(path, ".mergebak")
    except Exception as e:
        return False, f"backup_failed:{e}"
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(new_text)
    except Exception as e:
        try:
            shutil.copy2(backup, path)
        except Exception:
            pass
        return False, f"write_error:{e}"
    return True, backup


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print("Usage: python Tools/clean_specific_files.py path1 path2 ...")
        return 2
    results = []
    for p in argv:
        p = os.path.normpath(p)
        ok, info = process(p)
        results.append((p, ok, info))
        if ok:
            print(f"MODIFIED: {p} (backup: {info})")
        else:
            print(f"SKIPPED/FAILED: {p} -> {info}")
    # summary
    modified = [r for r in results if r[1]]
    failed = [r for r in results if not r[1]]
    print("\nSummary:")
    print(f"  Files processed: {len(results)}")
    print(f"  Modified: {len(modified)}")
    print(f"  Skipped/Failed: {len(failed)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
