#!/usr/bin/env python3
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Fail the build when payment evidence is authored locally.

An MT103, a settlement reference or a bank confirmation is evidence a bank
produced. Composing one in our own code asserts a payment the bank never saw,
which is how manufactured SWIFT traces and "SETTLED" statuses reached this
repository before. This guard fails CI when that pattern reappears.

Usage:  python Scripts/check_no_fabricated_payment_evidence.py [root]
Exit 0 when clean, 1 when a violation is found.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

# Directories that legitimately contain sample/fixture payment text.
SKIP_DIRS = {
    ".git", "node_modules", "bin", "obj", "dist", "build", ".venv", "venv",
    "__pycache__", "artifacts", "docs", "_publish", "TestResults",
}

# Only source we compile/ship. Data and evidence files are out of scope: this
# guard is about code that MANUFACTURES evidence, not stored records.
SOURCE_SUFFIXES = {".cs", ".py", ".ts", ".js"}

VIOLATIONS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "swift-mt103-authored-locally",
        # An interpolated SWIFT :20: sender reference - i.e. we are composing the message.
        re.compile(r"[\"@$]*\s*:20:\s*[\{\$]"),
        "SWIFT MT103 message text is being composed in code. MT103s are issued by "
        "the bank; return the bank-issued document from the rail response instead.",
    ),
    (
        "minted-settlement-reference",
        re.compile(r"[\"$]\s*(SETTLE|SETTLEMENT|MT103|SWIFT)[_-]\{|\$\"SETTLE_"),
        "A settlement reference is being minted locally. Use the reference the bank "
        "or settlement service returned.",
    ),
]

# Deliberately NOT checked: a hardcoded "status": "COMPLETED". Across this repo that
# matches ~3.8k lines, almost all of them legitimate - a workflow step marking itself
# complete after doing real work looks identical, to a regex, to a payment asserting
# settlement it never performed. Telling those apart needs review, not a pattern, and a
# check that fires 3.8k times gets switched off. The two rules above are precise:
# composing SWIFT message text or minting a payment reference is never correct here.

# Lines carrying this marker are reviewed exceptions (e.g. parsing a bank's MT103).
ALLOW_MARKER = "evidence-guard:allow"


def nested_repo_roots(root: Path) -> set[Path]:
    """Directories below ``root`` that are their own git worktree or repository.

    A worktree checked out inside the tree is a second copy of this same repo, so
    scanning it reports every violation twice. A guard that doubles its own count
    is one people learn to ignore.
    """
    roots: set[Path] = set()
    for marker in root.rglob(".git"):
        if marker.parent != root:
            roots.add(marker.parent)
    return roots


def iter_source(root: Path):
    nested = nested_repo_roots(root)
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix not in SOURCE_SUFFIXES:
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if any(repo in path.parents for repo in nested):
            continue
        # The guard itself and its tests describe the patterns they detect.
        if path.name == Path(__file__).name or "check_no_fabricated" in path.name:
            continue
        yield path


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    findings: list[str] = []

    for path in iter_source(root):
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for n, line in enumerate(lines, 1):
            if ALLOW_MARKER in line:
                continue
            for name, pattern, why in VIOLATIONS:
                if pattern.search(line):
                    rel = path.relative_to(root).as_posix()
                    findings.append(f"{rel}:{n}: [{name}] {why}\n      {line.strip()[:120]}")
                    break

    if findings:
        print("Fabricated payment evidence detected:\n")
        for f in findings:
            print(f"  {f}")
        print(
            f"\n{len(findings)} violation(s). Payment evidence must come from the bank "
            f"or the settlement service. If a match is a false positive (for example "
            f"parsing a bank-issued message), append '{ALLOW_MARKER}' to that line."
        )
        return 1

    print("No fabricated payment evidence found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
