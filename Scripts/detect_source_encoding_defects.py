"""Detect encoding and line-ending defects in tracked C# sources.

Exists because several `Common.Fabric` sources are not valid UTF-8 (ReconciliationService.cs
carries a bare 0xA6 byte) and some files contain corrupted `\\r\\r\\n` line endings. A naive
UTF-8 round-trip silently rewrites the invalid bytes as U+FFFD and persists the loss -- that
corrupted seven files on a first remediation attempt. The detector exists so the defect class
is visible and cannot regress; it never rewrites a file.

Read-only. Exits non-zero when a file carries MORE defects of a class than the recorded
baseline, or carries a defect class the baseline does not record at all.

Defect classes:
  invalid_utf8  bytes that do not decode as UTF-8 (data loss on a naive round-trip)
  replacement   U+FFFD (EF BF BD) -- a byte that was already lost in an earlier round-trip
  crcrlf        \\r\\r\\n -- a double-CR sequence that breaks literal string matching
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BASELINE_PATH = REPO_ROOT / "Scripts" / "source_encoding_defect_baseline.json"

REPLACEMENT_BYTES = b"\xef\xbf\xbd"
CRCRLF_BYTES = b"\r\r\n"

CLASS_INVALID_UTF8 = "invalid_utf8"
CLASS_REPLACEMENT = "replacement"
CLASS_CRCRLF = "crcrlf"
DEFECT_CLASSES = (CLASS_INVALID_UTF8, CLASS_REPLACEMENT, CLASS_CRCRLF)


def tracked_sources(pattern: str) -> list[Path]:
    """Every git-tracked file matching the pattern, as absolute paths."""
    result = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "-z", "--", pattern],
        capture_output=True,
        check=True,
    )
    names = result.stdout.decode("utf-8", "surrogateescape").split("\0")
    return [REPO_ROOT / name for name in names if name]


def find_invalid_utf8(data: bytes) -> list[int]:
    """Byte offsets where a UTF-8 decode fails. One entry per contiguous invalid run."""
    offsets: list[int] = []
    pos = 0
    while pos < len(data):
        try:
            data[pos:].decode("utf-8")
            break
        except UnicodeDecodeError as exc:
            offsets.append(pos + exc.start)
            pos += max(exc.end, exc.start + 1)
    return offsets


def find_all(data: bytes, needle: bytes) -> list[int]:
    offsets: list[int] = []
    start = data.find(needle)
    while start != -1:
        offsets.append(start)
        start = data.find(needle, start + 1)
    return offsets


def scan_file(path: Path) -> dict[str, list[int]]:
    """Byte offsets per defect class for one file. Absent classes are omitted."""
    data = path.read_bytes()
    found = {
        CLASS_INVALID_UTF8: find_invalid_utf8(data),
        CLASS_REPLACEMENT: find_all(data, REPLACEMENT_BYTES),
        CLASS_CRCRLF: find_all(data, CRCRLF_BYTES),
    }
    return {cls: offsets for cls, offsets in found.items() if offsets}


def scan(pattern: str) -> dict[str, dict[str, list[int]]]:
    """Defect offsets keyed by repo-relative POSIX path, then defect class."""
    findings: dict[str, dict[str, list[int]]] = {}
    for path in tracked_sources(pattern):
        if not path.is_file():
            # Tracked but deleted from the working tree; nothing to inspect.
            continue
        defects = scan_file(path)
        if defects:
            findings[path.relative_to(REPO_ROOT).as_posix()] = defects
    return findings


def to_counts(findings: dict[str, dict[str, list[int]]]) -> dict[str, dict[str, int]]:
    return {path: {cls: len(offs) for cls, offs in defects.items()} for path, defects in findings.items()}


def load_baseline() -> dict[str, dict[str, int]]:
    if not BASELINE_PATH.is_file():
        return {}
    payload = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    return payload.get("files", {})


def compare(counts: dict[str, dict[str, int]], baseline: dict[str, dict[str, int]]) -> tuple[list[str], list[str]]:
    """Return (regressions, improvements). A regression is a count above the baseline."""
    regressions: list[str] = []
    improvements: list[str] = []
    for path in sorted(set(counts) | set(baseline)):
        actual = counts.get(path, {})
        allowed = baseline.get(path, {})
        for cls in DEFECT_CLASSES:
            have, permitted = actual.get(cls, 0), allowed.get(cls, 0)
            if have > permitted:
                regressions.append(f"{path}: {cls} {have} > baseline {permitted}")
            elif have < permitted:
                improvements.append(f"{path}: {cls} {have} < baseline {permitted}")
    return regressions, improvements


def write_baseline(counts: dict[str, dict[str, int]], pattern: str) -> None:
    payload = {
        "_comment": (
            "Recorded debt in tracked sources. A count may only DECREASE. "
            "Regenerate with: python Scripts/detect_source_encoding_defects.py --update-baseline"
        ),
        "pattern": pattern,
        "files": {path: dict(sorted(classes.items())) for path, classes in sorted(counts.items())},
    }
    BASELINE_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pattern", default="*.cs", help="git pathspec to scan (default: *.cs)")
    parser.add_argument("--json", action="store_true", help="emit findings as JSON")
    parser.add_argument("--update-baseline", action="store_true", help="rewrite the baseline from the current scan")
    args = parser.parse_args()

    findings = scan(args.pattern)
    counts = to_counts(findings)

    if args.update_baseline:
        write_baseline(counts, args.pattern)
        print(f"Baseline written to {BASELINE_PATH.relative_to(REPO_ROOT).as_posix()} ({len(counts)} file(s)).")
        return 0

    if args.json:
        print(json.dumps({"pattern": args.pattern, "files": findings}, indent=2))
    else:
        if not findings:
            print(f"No encoding defects in tracked sources matching {args.pattern!r}.")
        for path, defects in sorted(findings.items()):
            print(path)
            for cls in DEFECT_CLASSES:
                offsets = defects.get(cls)
                if offsets:
                    shown = ", ".join(str(o) for o in offsets[:10])
                    more = f" (+{len(offsets) - 10} more)" if len(offsets) > 10 else ""
                    print(f"  {cls:<13} x{len(offsets):<4} at byte offset {shown}{more}")

    regressions, improvements = compare(counts, load_baseline())
    for line in improvements:
        print(f"  IMPROVED {line} -- run --update-baseline to tighten", file=sys.stderr)
    for line in regressions:
        print(f"  REGRESSION {line}", file=sys.stderr)
    if regressions:
        print(f"\n{len(regressions)} new encoding defect(s) relative to baseline.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
