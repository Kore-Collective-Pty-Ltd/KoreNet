#!/usr/bin/env python3
"""Repair progressively corrupted line endings in source files.

Repeated automated edits have appended extra carriage returns to source files:
most affected controllers carry ``\\r\\r\\n`` and at least one (GfoController)
has already reached ``\\r\\r\\r\\n``. Editors and diff tools render each extra
``\\r`` as a blank line, so a targeted edit silently rewrites every line ending
and produces a whole-file diff that buries the real change.

This normalises any run of carriage returns before a newline back to a single
CRLF. It refuses to write when a file differs by anything other than line
endings, so a bad pattern cannot corrupt content.

Exit codes:
    0  nothing to do, or --apply completed cleanly
    1  content drift detected (nothing written), or --check found corruption
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

# Matches one or more carriage returns immediately preceding a newline.
REPEATED_NEWLINE = re.compile(rb"\r+\n")

# A single trailing CR before LF is already correct; only 2+ indicates corruption.
CORRUPTED_NEWLINE = re.compile(rb"\r\r+\n")


def canonical_content(data: bytes) -> bytes:
    """Return content with every line ending reduced to LF, for comparison only."""
    return REPEATED_NEWLINE.sub(b"\n", data)


def normalise(data: bytes, eol: bytes) -> bytes:
    return REPEATED_NEWLINE.sub(eol, data)


def iter_source_files(root: pathlib.Path, patterns: list[str], recursive: bool):
    for pattern in patterns:
        yield from (root.rglob(pattern) if recursive else root.glob(pattern))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--path", default="KoreNet.API/Controllers", help="directory to scan")
    parser.add_argument("--pattern", action="append", default=None, help="glob (repeatable); default *.cs")
    parser.add_argument("--recursive", action="store_true", help="descend into subdirectories")
    parser.add_argument("--eol", choices=("crlf", "lf"), default="crlf", help="line ending to write")
    parser.add_argument("--apply", action="store_true", help="write changes; otherwise report only")
    args = parser.parse_args()

    root = pathlib.Path(args.path)
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 1

    patterns = args.pattern or ["*.cs"]
    eol = b"\r\n" if args.eol == "crlf" else b"\n"

    corrupted: list[tuple[pathlib.Path, int]] = []
    drifted: list[pathlib.Path] = []
    written: list[pathlib.Path] = []

    for path in sorted(set(iter_source_files(root, patterns, args.recursive))):
        if not path.is_file():
            continue

        original = path.read_bytes()
        matches = CORRUPTED_NEWLINE.findall(original)
        if not matches:
            continue
        corrupted.append((path, len(matches)))

        repaired = normalise(original, eol)

        # Refuse to write if anything other than line endings would change.
        if canonical_content(original) != canonical_content(repaired):
            drifted.append(path)
            continue

        if args.apply:
            path.write_bytes(repaired)
            written.append(path)

    for path, count in corrupted:
        print(f"  {count:>6} corrupted line endings  {path.as_posix()}")

    print()
    print(f"files scanned for pattern(s) {patterns} under {root.as_posix()}")
    print(f"corrupted files : {len(corrupted)}")
    print(f"content drift   : {len(drifted)}")
    print(f"files written   : {len(written)}")

    if drifted:
        print("\nrefused to write (content would change, not just line endings):", file=sys.stderr)
        for path in drifted:
            print(f"  {path.as_posix()}", file=sys.stderr)
        return 1

    if not args.apply:
        if corrupted:
            print("\nre-run with --apply to repair.")
            return 1
        return 0

    remaining = [
        path
        for path in sorted(set(iter_source_files(root, patterns, args.recursive)))
        if path.is_file() and CORRUPTED_NEWLINE.search(path.read_bytes())
    ]
    if remaining:
        print(f"\nstill corrupted after apply: {len(remaining)}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
