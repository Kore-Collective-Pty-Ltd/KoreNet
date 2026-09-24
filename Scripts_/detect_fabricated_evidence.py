"""Detect fabricated financial evidence — literal-outcome detection only.

Deliberately matches a literal COUNTERPARTY OUTCOME, never a function or variable
name. A module called ``execute_forced_ops`` that performs a real HTTP call and
records the genuine response is honest; matching on names flagged 24 such files.

Four families are checked:
  ack       hardcoded positive counterparty outcome on an outcome-bearing field
  hash      a self-referential keyless digest presented as a signature/seal
  minted    an identifier minted locally that mimics a real external reference
            (UETR, MT103 TRN, SWIFT MT reference, EVM tx hash)
  custody   an external-CSD registration status asserted as a literal

Exit code 1 when a finding appears outside the burn-down baseline.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

SKIP_DIRS = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        "bin",
        "obj",
        "dist",
        "build",
        "site-packages",
        ".mypy_cache",
        ".pytest_cache",
        ".tmp",
    }
)

SOURCE_SUFFIXES = (".py", ".cs", ".ts", ".js")

# Files that exist to describe or enforce the patterns, so they legitimately
# contain them.
SELF_REFERENTIAL = frozenset(
    {
        "bank_acknowledgement_guard.py",
        "custody_registration_guard.py",
        "detect_fabricated_evidence.py",
        "test_no_fabricated_bank_acknowledgements.py",
        "test_no_fabricated_evidence_detector.py",
        "test_no_fabricated_uetrs.py",
    }
)

OUTCOME_FIELD = (
    r"(?:swift|bank|settlement|ledger|rtgs|samos|counterparty|beneficiary|"
    r"correspondent|custodian|clearing|csd)"
    r"_?(?:ack|acknowledgement|response|status|confirmation|reply)"
)
POSITIVE = r"(?:POSITIVE|ACKNOWLEDGED|ACK|CONFIRMED|SETTLED|RELEASED|ACCEPTED|CREDITED)"

PATTERNS: dict[str, re.Pattern[str]] = {
    # A field naming a counterparty outcome assigned a positive literal.
    "ack": re.compile(
        rf"""(?ix)
          ["']{OUTCOME_FIELD}["']\s*[:=]\s*["']{POSITIVE}["']
        | \[["']{OUTCOME_FIELD}["']\]\s*=\s*["']{POSITIVE}["']
        | \b{OUTCOME_FIELD}\s*=\s*["']{POSITIVE}["']
        | FORCED[_]POSITIVE
        | FORCED[_]CUSTOMER[_]RELEASE
        """
    ),
    # A digest computed over the payload itself, then stored as a signature or
    # seal. Hashing your own document proves authorship, not authorisation.
    "hash": re.compile(
        r"""(?ix)
        ["'](?:\w*(?:signature|seal|attestation|certification|authorisation|
                     authorization)\w*)["']\s*[:=]\s*
        (?:f?["'][^"']*\{)?\s*(?:hashlib\.\w+|sha256|sha512|md5)\s*\(
        """
    ),
    # An external reference minted locally rather than returned by the network
    # that owns that namespace.
    "minted": re.compile(
        r"""(?ix)
          ["']\w*uetr\w*["']\s*[:=]\s*(?:f["'][^"']*\{|str\(\s*uuid|uuid\.uuid4)
        | \buetr\s*=\s*(?:str\(\s*)?uuid\.uuid4
        | ["']\w*(?:mt103|trn|swift_ref\w*|swift_reference)\w*["']\s*[:=]\s*
            f?["'][A-Z0-9]{2,}[^"']*\{
        | ["']\w*(?:tx_hash|transaction_hash|txid|blockchain_hash)\w*["']\s*[:=]\s*
            (?:f?["']0x["']\s*\+|f["']0x\{|["']0x["']\s*\+)
        """
    ),
    # An external-CSD registration asserted as a literal status.
    "custody": re.compile(
        r"""(?ix)
        ["'][^"']*(?:euroclear|clearstream|dtcc?)[^"']*["']\s*[:=]\s*
        ["'][^"']*(?:REGISTERED|LISTED|ELIGIBLE|ACCEPTED|CONFIRMED)[^"']*["']
        | FORCE_REGISTERED
        """
    ),
}

BASELINE_PATH = Path(__file__).with_name("fabricated_evidence_baseline.json")


def _is_nested_repo(path: Path) -> bool:
    try:
        return (path / ".git").exists()
    except OSError:
        return False


def iter_sources(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d
            for d in dirnames
            if d not in SKIP_DIRS and not _is_nested_repo(Path(dirpath) / d)
        ]
        for filename in filenames:
            if filename.endswith(SOURCE_SUFFIXES) and filename not in SELF_REFERENTIAL:
                yield Path(dirpath) / filename


def scan(root: Path = REPO_ROOT) -> dict[str, list[str]]:
    """Return {family: [relative paths]} for every literal-outcome fabrication."""
    findings: dict[str, set[str]] = {name: set() for name in PATTERNS}
    for path in iter_sources(root):
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        rel = path.relative_to(root).as_posix()
        for family, pattern in PATTERNS.items():
            if pattern.search(text):
                findings[family].add(rel)
    return {family: sorted(paths) for family, paths in findings.items()}


def load_baseline() -> dict[str, list[str]]:
    if not BASELINE_PATH.is_file():
        return {family: [] for family in PATTERNS}
    data = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    return {family: sorted(data.get(family, [])) for family in PATTERNS}


def main(argv: list[str]) -> int:
    findings = scan()
    if "--write-baseline" in argv:
        BASELINE_PATH.write_text(json.dumps(findings, indent=2), encoding="utf-8")
        print(f"baseline written: {BASELINE_PATH}")
        return 0

    baseline = load_baseline()
    new = {
        family: sorted(set(findings[family]) - set(baseline[family]))
        for family in PATTERNS
    }
    print(
        json.dumps(
            {
                "counts": {f: len(v) for f, v in findings.items()},
                "baselineCounts": {f: len(v) for f, v in baseline.items()},
                "new": {f: v for f, v in new.items() if v},
            },
            indent=2,
        )
    )
    return 1 if any(new.values()) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
