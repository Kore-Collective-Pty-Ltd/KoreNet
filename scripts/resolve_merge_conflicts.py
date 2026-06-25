#!/usr/bin/env python3
"""Resolve leftover git conflict markers from incomplete merge resolution."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

CONFLICT_START = "<<<<<<< HEAD"
MARKER = re.compile(
    rf"^{re.escape(CONFLICT_START)}\n(.*?)^=======\n(.*?)^>>>>>>> origin/main\n?",
    re.MULTILINE | re.DOTALL,
)

ATTR_ONLY = re.compile(r'^\s*\[(Http(?:Get|Post|Put|Delete|Patch))\("([^"]+)"\)\]\s*$')
SCAN_SUFFIXES = {".cs", ".py", ".yml", ".yaml", ".sh", ".md", ".json"}


def resolve_block(head: str, theirs: str) -> str:
    head_stripped = head.rstrip("\n")
    theirs_stripped = theirs.rstrip("\n")

    # Duplicate attribute on main side; method already declared above in HEAD.
    if head_stripped and not theirs_stripped:
        return head
    if not head_stripped and theirs_stripped:
        theirs_lines = [ln for ln in theirs_stripped.splitlines() if ln.strip()]
        if len(theirs_lines) == 1 and ATTR_ONLY.match(theirs_lines[0]):
            return ""
        return head

    head_lines = head_stripped.splitlines()
    theirs_lines = theirs_stripped.splitlines()

    if (
        len(theirs_lines) == 1
        and ATTR_ONLY.match(theirs_lines[0])
        and head_stripped
        and "public" in head_stripped
    ):
        return head

    if (
        len(theirs_lines) == 2
        and ATTR_ONLY.match(theirs_lines[0])
        and "public" in theirs_lines[1]
        and head_stripped
        and "public" in head_stripped
    ):
        return head

    # GET status endpoint: keep GET, adopt main payment path when helper uses it.
    if "GetCrossIntegrationStatus" in head_stripped or "GetCrossIntegrationStatus" in theirs_stripped:
        attr = '[HttpGet("payment/cross-integration/status")]'
        sig = next(
            (ln for ln in head_lines + theirs_lines if "GetCrossIntegrationStatus" in ln),
            head_lines[-1] if head_lines else theirs_lines[-1],
        )
        return f"{attr}\n{sig}\n"

    # Entire duplicate file pasted from main - drop it.
    if len(theirs_stripped) > 500 and "namespace KoreNet.API.Controllers" in theirs_stripped:
        return head

    if head_stripped == theirs_stripped:
        return head

    # Prefer HEAD for method bodies; main often only adds duplicate route attributes.
    if head_stripped and "public" in head_stripped:
        return head

    return head if head_stripped else theirs


def resolve_text(text: str) -> tuple[str, int]:
    count = 0

    def repl(match: re.Match[str]) -> str:
        nonlocal count
        count += 1
        return resolve_block(match.group(1), match.group(2))

    resolved = MARKER.sub(repl, text)
    return resolved, count


def has_conflict_markers(text: str) -> bool:
    return CONFLICT_START in text and ">>>>>>> origin/main" in text


def iter_conflict_files(root: Path, skip: Path | None) -> list[Path]:
    skip_resolved = skip.resolve() if skip else None
    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix not in SCAN_SUFFIXES:
            continue
        if ".git" in path.parts:
            continue
        if skip_resolved and path.resolve() == skip_resolved:
            continue
        original = path.read_text(encoding="utf-8", errors="ignore")
        if has_conflict_markers(original):
            files.append(path)
    return files


def process(root: Path, *, check: bool, skip: Path | None) -> int:
    touched = 0
    blocks = 0
    remaining: list[str] = []

    for path in iter_conflict_files(root, skip):
        original = path.read_text(encoding="utf-8", errors="ignore")
        resolved, n = resolve_text(original)
        if has_conflict_markers(resolved):
            remaining.append(str(path))
        if resolved != original:
            touched += 1
            blocks += n
            if not check:
                path.write_text(resolved, encoding="utf-8", newline="\n")

    mode = "check" if check else "resolve"
    print(f"mode={mode} conflict_files={touched} blocks={blocks}")
    if remaining:
        print(f"remaining_files={len(remaining)}")
        for item in remaining[:20]:
            print(f"  {item}")
        if len(remaining) > 20:
            print(f"  ... and {len(remaining) - 20} more")
    elif check and touched == 0:
        print("no conflict markers found")
    return 1 if remaining else 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Resolve or inspect leftover git merge conflict markers.",
    )
    parser.add_argument(
        "root",
        nargs="?",
        default=".",
        help="Repository root to scan (default: current directory)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Report conflict markers without modifying files",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    root = Path(args.root).resolve()
    skip = Path(__file__).resolve()
    return process(root, check=args.check, skip=skip)


if __name__ == "__main__":
    raise SystemExit(main())
