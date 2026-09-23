"""A UETR must be a UUID. Ours are not always UUIDs.

A UETR is defined by ISO 20022 and SWIFT gpi as a UUIDv4 - 32 hexadecimal
digits. Hexadecimal means ``0-9a-f`` and nothing else. An identifier containing
``g`` or ``z`` was never issued by a payment system, and no amount of downstream
processing can make it real.

The settlement table currently holds 21 such values. Nine of them form an
unbroken chain in which each is the previous one with every character
incremented by one::

    e7bdc3f9-248e-5c39-9f84-g4cg0e95dd75   ZAR      50,000,000
    f8cec4g0-359f-6d40-0g95-h5dh1f06ee86   USD     200,000,000
    g9dfd5h1-460g-7e51-1h06-i6ei2g17ff97   USD      25,000,000
    ...
    j2gig8k4-793j-0h84-4k39-l9hl5j40ii20   USD 500,000,000,000

No random generator produces that. They were typed or scripted, they are seeded
from ``HIST-*`` historical-import fixtures, and downstream classification marked
every one of them ``SPENDABLE``. Fabricated identifiers became spendable funds.

Two distinct things must not be confused, because conflating them accuses
genuine records:

* ``a087cd7017984093af43fe3916771148`` - a real UUID stored without hyphens.
  This is a FORMATTING difference and is accepted here. The owner-confirmed
  genuine ZAR 1.5tn transfer is in this set.
* ``j2gig8k4-793j-...`` - contains non-hex characters. This cannot be a UETR
  under any formatting convention, and is what this test fails on.

The estate starts with a known set, so this is a ratchet against
``fabricated_uetr_baseline.txt``: a new impossible UETR fails the build, and
removing one requires deleting its line.

Regenerate after fixing a path -- ON LINUX, never on Windows::

    docker run --rm -v "$PWD":/w -w /w python:3.11-slim \
        sh -c "pip install -q pytest; python tests/test_no_fabricated_uetrs.py --update-baseline"

This repo tracks ``Scripts/`` and ``scripts/`` as two directories of 1802 files
each. Linux treats them as distinct; Windows does not, so a baseline generated
on Windows reads the same file twice and records BOTH spellings. Eighteen such
phantom ``scripts/`` entries shipped in the original baseline and failed
``test_baseline_has_no_stale_entries`` on every CI run until they were removed.
A local pass on Windows is not evidence this guard passes in CI.
"""

from __future__ import annotations

import csv
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
BASELINE_PATH = Path(__file__).with_name("fabricated_uetr_baseline.txt")

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "obj",
    "bin",
    "__pycache__",
    "dist",
    "build",
    "site-packages",
    "_publish",
    "tests",
    "test",
}

SCANNED_SUFFIXES = {".json", ".csv", ".sql", ".py", ".cs", ".ts", ".yaml", ".yml"}


def _is_test_fixture(path: Path) -> bool:
    """Test doubles are deliberately fake; ``UETR-boom`` is doing its job."""
    if any(
        part.lower().endswith(("tests", ".tests", "testing")) for part in path.parts
    ):
        return True
    name = path.name.lower()
    return name.startswith("test_") or name.endswith(
        ("tests.cs", "test.cs", "_test.py", ".spec.ts", ".test.ts")
    )


# Canonical 8-4-4-4-12, or the same 32 hex digits with the hyphens omitted.
_HYPHENATED = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I
)
_BARE_HEX32 = re.compile(r"^[0-9a-f]{32}$", re.I)

# The same 8-4-4-4-12 shape but over the whole alphabet. A value matching this
# and NOT _HYPHENATED is wearing the costume of a UUID without being one, which
# is the only class a reviewer cannot catch by eye.
_UUID_SHAPED = re.compile(
    r"^[0-9a-z]{8}-[0-9a-z]{4}-[0-9a-z]{4}-[0-9a-z]{4}-[0-9a-z]{12}$", re.I
)

# ``"uetr": "V"`` / ``'uetr': 'V'`` / ``Uetr = "V"`` / ``uetr=V``.
_KEY_VALUE = re.compile(
    r"""(?i)\buetr\b["']?\s*[:=]\s*["']([^"'\r\n]{1,80})["']""",
)

# Values that are obviously a template rather than a claimed identifier.
_PLACEHOLDER_MARKERS = ("{", "}", "$", "<", ">", "%", "?", "*", "(", ")", "@", "+")


def is_valid_uetr(value: str) -> bool:
    """True when ``value`` is a UUID, hyphenated or bare."""
    return bool(_HYPHENATED.match(value) or _BARE_HEX32.match(value))


def is_disguised_uetr(value: str) -> bool:
    """True for a value shaped like a UUID that cannot be one.

    Deliberately narrow. ``UETR-001`` is obviously a placeholder and is left to
    the reader; this catches only the values that pass as genuine.
    """
    return bool(_UUID_SHAPED.match(value)) and not is_valid_uetr(value)


def _is_template(value: str) -> bool:
    """Interpolation targets and empty strings are not claimed identifiers."""
    if not value or value.isspace():
        return True
    return any(marker in value for marker in _PLACEHOLDER_MARKERS)


def _scan_csv(path: Path, text: str) -> list[str]:
    """Pull values from a column literally named ``uetr``."""
    try:
        rows = list(csv.reader(text.splitlines()))
    except csv.Error:
        return []
    if not rows:
        return []
    header = [c.strip().lower() for c in rows[0]]
    if "uetr" not in header:
        return []
    index = header.index("uetr")
    return [r[index].strip() for r in rows[1:] if len(r) > index and r[index].strip()]


def _scan_key_value(text: str) -> list[str]:
    return [m.group(1).strip() for m in _KEY_VALUE.finditer(text)]


def _candidate_files(root: Path) -> list[Path]:
    """Tracked files only - rglob over this repo takes minutes and sees build output."""
    try:
        listing = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            capture_output=True,
            check=True,
            timeout=120,
        ).stdout.decode("utf-8", "ignore")
        return [root / name for name in listing.split("\0") if name]
    except (OSError, subprocess.SubprocessError):
        return [p for p in root.rglob("*") if p.is_file()]


def collect_findings(root: Path) -> list[str]:
    """Return sorted ``relative/path::value`` for every impossible UETR."""
    findings: set[str] = set()
    for path in _candidate_files(root):
        if path.suffix.lower() not in SCANNED_SUFFIXES:
            continue
        if any(part in EXCLUDED_DIRS for part in path.parts):
            continue
        if _is_test_fixture(path) or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if "uetr" not in text.lower():
            continue

        values = _scan_csv(path, text) if path.suffix.lower() == ".csv" else []
        values += _scan_key_value(text)

        relative = path.relative_to(root).as_posix()
        for value in values:
            if _is_template(value) or not is_disguised_uetr(value):
                continue
            findings.add(f"{relative}::{value}")
    return sorted(findings)


def load_baseline() -> set[str]:
    if not BASELINE_PATH.exists():
        return set()
    return {
        line.strip()
        for line in BASELINE_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }


@pytest.fixture(scope="module")
def repository_findings() -> frozenset[str]:
    return frozenset(collect_findings(REPO_ROOT))


def test_no_new_fabricated_uetrs(repository_findings) -> None:
    findings = repository_findings
    baseline = load_baseline()

    added = sorted(findings - baseline)
    assert not added, (
        "A UETR must be a UUID (hex only). These are not, so they cannot have "
        "been issued by any payment system:\n  "
        + "\n  ".join(added)
        + "\n\nIf a value here is a genuine UUID stored without hyphens it is "
        "already accepted - check for non-hex characters."
    )


def test_baseline_has_no_stale_entries(repository_findings) -> None:
    findings = repository_findings
    stale = sorted(load_baseline() - findings)
    assert not stale, (
        "These baseline entries no longer exist. Delete them so the ratchet "
        "cannot loosen:\n  " + "\n  ".join(stale)
    )


def test_validator_accepts_unhyphenated_and_rejects_non_hex() -> None:
    # The genuine ZAR 1.5tn transfer, stored without hyphens.
    assert is_valid_uetr("a087cd7017984093af43fe3916771148")
    assert is_valid_uetr("0b05d9cf-99d8-45ff-968e-419585846ebf")
    assert not is_disguised_uetr("a087cd7017984093af43fe3916771148")
    # 'g' and beyond are not hexadecimal, but the shape is a UUID's.
    assert is_disguised_uetr("j2gig8k4-793j-0h84-4k39-l9hl5j40ii20")
    assert is_disguised_uetr("m5jlj1n7-026m-3k17-7n62-o2ko8m73ll53")
    # Obvious placeholders are out of scope - they mislead nobody.
    assert not is_disguised_uetr("GENERATED")
    assert not is_disguised_uetr("UETR-20250924152325-002")


if __name__ == "__main__":
    if "--update-baseline" in sys.argv:
        found = collect_findings(REPO_ROOT)
        BASELINE_PATH.write_text(
            "# Impossible UETRs (non-hex characters) present when this guard "
            "was introduced.\n"
            "# Ratchet only: entries may be deleted after a fix, never added.\n"
            + "\n".join(found)
            + "\n",
            encoding="utf-8",
        )
        print(f"wrote {len(found)} entries to {BASELINE_PATH}")
    else:
        for entry in collect_findings(REPO_ROOT):
            print(entry)
