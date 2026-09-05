"""Guard: directories that have been de-duplicated must not regain a case twin.

Windows and macOS checkouts are case-insensitive, so `Sentinel/x.cs` and
`sentinel/x.cs` collapse onto one file on disk while git tracks both. The
working tree then reports a permanent phantom modification that no `git
checkout` can clear, because restoring one entry re-diverges the other.

Linux CI is case-sensitive, so both trees really exist there and both get
built - which is how 69 duplicate Sentinel sources reached main, every one of
them byte-identical to its twin once line endings were normalised.

Roots are added here as they are reconciled. `Scripts`, `Tools`,
`Infrastructure` and `Transfers` still carry twins and are deliberately absent.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Canonical casing for roots already de-duplicated. The other casing must have
# zero tracked files.
DEDUPLICATED_ROOTS = {"Sentinel"}


def _tracked_paths() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in result.stdout.splitlines() if line]


def test_deduplicated_roots_have_no_case_twin() -> None:
    tracked = _tracked_paths()

    for canonical in DEDUPLICATED_ROOTS:
        wrong_case = canonical.lower()
        assert wrong_case != canonical, f"{canonical} must be capitalised"

        offenders = [p for p in tracked if p.startswith(f"{wrong_case}/")]
        assert not offenders, (
            f"{len(offenders)} file(s) tracked under '{wrong_case}/' which is a "
            f"case twin of '{canonical}/'. Move them to '{canonical}/' and remove "
            f"the duplicate index entries with 'git rm --cached'. "
            f"First offenders: {offenders[:5]}"
        )

        canonical_files = [p for p in tracked if p.startswith(f"{canonical}/")]
        assert canonical_files, (
            f"No files tracked under '{canonical}/' - the canonical tree is "
            "missing, which means the wrong side of the pair was removed."
        )
