#!/usr/bin/env python3
"""Resolve leftover git conflict markers from incomplete merge resolution."""
from __future__ import annotations

import re
import sys
from pathlib import Path

MARKER = re.compile(
    r"^<<<<<<< HEAD\n(.*?)^=======\n(.*?)^>>>>>>> origin/main\n?",
    re.MULTILINE | re.DOTALL,
)

ATTR_ONLY = re.compile(r'^\s*\[(Http(?:Get|Post|Put|Delete|Patch))\("([^"]+)"\)\]\s*$')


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


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    suffixes = {".cs", ".py", ".yml", ".yaml", ".sh", ".md", ".json"}
    touched = 0
    blocks = 0
    remaining: list[str] = []

    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix not in suffixes:
            continue
        if ".git" in path.parts:
            continue
        original = path.read_text(encoding="utf-8", errors="ignore")
        if "<<<<<<< HEAD" not in original:
            continue
        resolved, n = resolve_text(original)
        if "<<<<<<< HEAD" in resolved:
            remaining.append(str(path))
        if resolved != original:
            path.write_text(resolved, encoding="utf-8", newline="\n")
            touched += 1
            blocks += n

    print(f"resolved_files={touched} blocks={blocks}")
    if remaining:
        print(f"remaining_files={len(remaining)}")
        for item in remaining[:20]:
            print(f"  {item}")
    return 1 if remaining else 0


if __name__ == "__main__":
    raise SystemExit(main())
