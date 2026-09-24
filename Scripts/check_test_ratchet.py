#!/usr/bin/env python3
"""Fail the build when a test starts failing that was not already failing.

The suite has a large inherited failure set, so `pytest -q || true` was the only
way to keep CI moving - at the cost of the result meaning nothing. This keeps the
inherited set quarantined but makes any *new* failure fatal, so the number can
only go down.

Usage:
    pytest -q -rfE | python Scripts/check_test_ratchet.py tests/known-failures.txt

Prune the baseline whenever a test is fixed; a stale entry is reported, never
enforced, so pruning is safe to defer but never silently required.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

# pytest -rfE emits "FAILED/ERROR <nodeid> - <message>"; the message is volatile.
RESULT = re.compile(r"^(?:FAILED|ERROR)\s+([^\s\[]+(?:\[[^\r\n]*?\])?)(?:\s+-\s.*)?$")

# The runner appends the pytest exit status as the last line. Output cannot be
# used for this: pyproject sets addopts "-q", so a "-q" on the command line
# makes it doubly quiet and pytest prints no closing count line at all.
EXIT = re.compile(r"^PYTEST_EXIT=(\d+)$")

# 0 = all passed, 1 = tests failed. Anything else - 124 from timeout, 137 from
# SIGKILL, 2 from a collection abort - means the run never finished, and a run
# that stops early emits fewer FAILED lines, which would otherwise read as an
# improvement.
COMPLETED_EXITS = {0, 1}


def completion_status(lines: list[str]) -> int | None:
    for line in reversed(lines):
        match = EXIT.match(line.strip())
        if match:
            return int(match.group(1))
    return None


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

    status = completion_status(source)
    if status is None:
        print(
            "No PYTEST_EXIT line in the report, so the run cannot be shown to "
            "have finished. The step must append it: "
            'pytest ...; echo "PYTEST_EXIT=$?" >> pytest-report.txt',
            file=sys.stderr,
        )
        return 1
    if status not in COMPLETED_EXITS:
        print(
            f"pytest exited {status}, so the run did not finish - 124 is the "
            "timeout, 137 a kill. A truncated run reports fewer failures than "
            "it would have, which must not be read as an improvement. "
            "Refusing to report a pass.",
            file=sys.stderr,
        )
        return 1

    if status == 1 and not failing:
        print(
            "pytest reported failures but no FAILED or ERROR node IDs were "
            "captured. Use -rfE to include setup/teardown errors. "
            "Refusing to treat an incomplete report as a pass.",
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
