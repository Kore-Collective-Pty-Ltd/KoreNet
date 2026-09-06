#!/usr/bin/env python3
"""Fail the build when a test starts failing that was not already failing.

The suite has a large inherited failure set, so `pytest -q || true` was the only
way to keep CI moving - at the cost of the result meaning nothing. This keeps the
inherited set quarantined but makes any *new* failure fatal, so the number can
only go down.

Usage:
    pytest -q -rf | python Scripts/check_test_ratchet.py tests/known-failures.txt

Prune the baseline whenever a test is fixed; a stale entry is reported, never
enforced, so pruning is safe to defer but never silently required.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

# pytest -rf emits "FAILED <nodeid> - <message>"; the message is volatile.
RESULT = re.compile(r"^(?:FAILED|ERROR)\s+(\S+?)(?:\s+-\s.*)?$")

# pytest's closing line, e.g.
#   ===== 188 failed, 15944 passed, 55 skipped in 1002.31s (0:16:42) =====
# Absent when the run was killed, which must not be mistaken for a clean run.
SUMMARY = re.compile(
    r"^=+.*\b(?:passed|failed|error|errors|no tests ran)\b.*=+$"
)


def ran_to_completion(lines: list[str]) -> bool:
    return any(SUMMARY.match(line.strip()) for line in lines)


def parse_results(lines: list[str]) -> set[str]:
    seen = set()
    for line in lines:
        match = RESULT.match(line.rstrip())
        if match:
            seen.add(match.group(1))
    return seen


def parse_baseline(path: pathlib.Path) -> set[str]:
    if not path.is_file():
        return set()
    entries = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            entries.add(line)
    return entries


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=pathlib.Path)
    parser.add_argument(
        "--report",
        type=pathlib.Path,
        help="read pytest output from a file instead of stdin",
    )
    args = parser.parse_args()

    source = (
        args.report.read_text(encoding="utf-8", errors="replace").splitlines()
        if args.report
        else sys.stdin.read().splitlines()
    )

    failing = parse_results(source)
    known = parse_baseline(args.baseline)

    if not ran_to_completion(source):
        print(
            "pytest did not run to completion - no summary line in the report. "
            "A run killed by its timeout produces no FAILED lines, which would "
            "otherwise be read as a clean result. Refusing to report a pass.",
            file=sys.stderr,
        )
        return 1

    new = sorted(failing - known)
    fixed = sorted(known - failing)

    print(f"failing now      : {len(failing)}")
    print(f"known failures   : {len(known)}")
    print(f"newly failing    : {len(new)}")
    print(f"fixed since      : {len(fixed)}")

    if fixed:
        print(
            f"\n{len(fixed)} baseline entries no longer fail. Prune them from "
            f"{args.baseline} so the ratchet keeps tightening:"
        )
        for node in fixed[:20]:
            print(f"  {node}")
        if len(fixed) > 20:
            print(f"  ... and {len(fixed) - 20} more")

    if new:
        print(f"\n{len(new)} test(s) started failing:")
        for node in new:
            print(f"  {node}")
        print(
            "\nFix them, or - if the failure is genuinely pre-existing and this "
            f"run simply reached it first - add them to {args.baseline} with a "
            "reason."
        )
        return 1

    print("\nNo new failures.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
