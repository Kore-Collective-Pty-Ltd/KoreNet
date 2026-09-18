"""Guard: reconciled directories must not regain a case twin.

Windows and macOS checkouts are case-insensitive, so `Sentinel/x.cs` and
`sentinel/x.cs` collapse onto one file on disk while git tracks both. The
working tree then reports a permanent phantom modification that no `git
checkout` can clear, because restoring one entry re-diverges the other.

Linux CI is case-sensitive, so both trees really exist there and both get
built - which is how 69 duplicate Sentinel sources reached main, every one of
them byte-identical to its twin once line endings were normalised. One `Tools`
pair had genuinely diverged: the lowercase copy seeded the fabricated BICs
`FIABORJ1` and `ABORZA01` in place of the genuine `FIRNZAJJ` and `IVESZAJJ`.

The defect is not only a *collision* - one path tracked under two casings. A
lowercase root with no uppercase counterpart is also harmful, because on Linux
it is a real directory that shadows the canonical one. Both known cases proved
it. `tools/` held two evidence files and nothing else, yet it made Python treat
`tools` as an empty namespace package, so `from tools import generate_payment`
resolved to it instead of `Tools/` and CI collection failed with "cannot import
name 'generate_payment' from 'tools' (unknown location)".
`scripts/kore-collective-root-ca.pem` was the only file under `scripts/`, but
`Scripts/execute_5m_usd_bofa_ach_debit_mlg_iolta.py` loads its CA bundle from
`_SCRIPT_DIR / "kore-collective-root-ca.pem"` - that is `Scripts/`, where on
Linux the file did not exist at all.

So both tests below matter: no path may be tracked under two casings, and no
reconciled root may have a case variant at all.

Roots are added here as they are reconciled.
"""

from __future__ import annotations

import subprocess
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

RECONCILED_ROOTS = {"Sentinel", "Infrastructure", "Transfers", "Tools", "Scripts"}


def _tracked_paths() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in result.stdout.splitlines() if line]


def test_reconciled_roots_have_no_case_collisions() -> None:
    tracked = _tracked_paths()

    by_lowercase: dict[str, list[str]] = defaultdict(list)
    for path in tracked:
        by_lowercase[path.lower()].append(path)

    for canonical in RECONCILED_ROOTS:
        prefix = f"{canonical.lower()}/"

        collisions = {
            lowered: paths
            for lowered, paths in by_lowercase.items()
            if lowered.startswith(prefix) and len(paths) > 1
        }
        assert not collisions, (
            f"{len(collisions)} path(s) under '{canonical}/' are tracked in more "
            f"than one casing. A case-insensitive checkout collapses them onto "
            f"one file, producing a phantom diff that cannot be cleared. Keep "
            f"the canonical casing and drop the other with "
            f"'git rm --cached --sparse <path>'. "
            f"First: {sorted(collisions.values())[:3]}"
        )

        canonical_files = [p for p in tracked if p.startswith(f"{canonical}/")]
        assert canonical_files, (
            f"No files tracked under '{canonical}/' - the canonical tree is "
            "missing, which means the wrong side of a pair was removed."
        )


def test_reconciled_roots_have_no_case_variant_directory() -> None:
    tracked = _tracked_paths()

    for canonical in RECONCILED_ROOTS:
        variants: dict[str, list[str]] = defaultdict(list)
        for path in tracked:
            head = path.split("/", 1)[0]
            if head != canonical and head.lower() == canonical.lower():
                variants[head].append(path)

        assert not variants, (
            f"'{canonical}/' has a case variant tracked: "
            f"{ {k: v[:3] for k, v in variants.items()} }. On Linux that is a "
            f"separate real directory, so it shadows '{canonical}' as a "
            f"namespace package and hides files the canonical path is expected "
            f"to hold. Re-case the entries onto '{canonical}/' rather than "
            f"deleting them - the content is usually unique."
        )
