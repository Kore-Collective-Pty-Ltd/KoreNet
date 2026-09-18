"""The executor build context must not reference paths that do not exist on main.

`stage-runbook-executor-context.ps1` aborts on the first missing required path, so a
`Copy-RepoPath` entry added before its content lands makes the runbook-executor image
unbuildable — and that only surfaces at build time, long after review. It has already
happened twice: entries were added ahead of their branches, and a later whole-file
rewrite silently dropped 23 entries whose files did exist.

This is a ratchet. The known-pending entries below are recorded so their owners are not
blocked, and anything NEW fails immediately. Entries come out as content lands; the list
is never appended to in order to silence a failure.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
STAGER_PATH = "Scripts/deploy/stage-runbook-executor-context.ps1"
# Override to audit a specific commit; CI evaluates the commit under test.
REF = os.environ.get("KORENET_STAGER_GUARD_REF", "HEAD")

# Staged ahead of the branches that carry them. Remove an entry when its content
# lands — do not add to this list to make a failure go away.
KNOWN_PENDING = {
    "config/runbooks/RB-FNB-THORIUM-ACTIVATION-001.yaml",
    "Scripts/rb_matilda_onboarding_001.py",
    "config/runbooks/RB-MATILDA-TENANT-PROVISION-001.yaml",
    "config/runbooks/RB-MATILDA-WELCOME-PUBLISH-001.yaml",
    "deliverables/matilda/KoreNation_Matilda_Melanie_Welcome_Pack_20260910T011955Z.zip",
    "Scripts/rb_bank_vault_create_001.py",
    "config/runbooks/RB-BANK-VAULT-CREATE-001.yaml",
    "config/runbooks/RB-CARD-MANAGER-GRAPH-REPAIR-001.yaml",
}


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(REPO_ROOT), *args],
        capture_output=True, encoding="utf-8", errors="replace", check=False,
    ).stdout


def _staged_paths() -> list[str]:
    # Read the stager from the commit, not the working tree. In a shared checkout the
    # two differ constantly, and the image is built from the commit.
    script = _git("show", f"{REF}:{STAGER_PATH}")
    # Entries containing a PowerShell variable resolve at runtime, not to a literal path.
    return [p for p in re.findall(r'Copy-RepoPath\s+"([^"]+)"', script) if "$" not in p]


def _tracked() -> tuple[set[str], set[str]]:
    listing = _git("ls-tree", "-r", "--name-only", REF)
    files = {line.strip() for line in listing.splitlines() if line.strip()}
    # git lists files only, so a directory entry needs its prefixes reconstructed.
    directories: set[str] = set()
    for path in files:
        parts = path.split("/")
        for index in range(1, len(parts)):
            directories.add("/".join(parts[:index]))
    return files, directories


@pytest.fixture(scope="module")
def staged_paths() -> list[str]:
    if not _git("cat-file", "-t", f"{REF}:{STAGER_PATH}").strip():
        pytest.skip("executor stager not present in this commit")
    paths = _staged_paths()
    assert paths, "no Copy-RepoPath entries parsed; the guard would pass vacuously"
    return paths


def test_no_new_staged_path_is_missing_from_the_repository(staged_paths):
    files, directories = _tracked()
    missing = {p for p in staged_paths if p not in files and p not in directories}
    unexpected = sorted(missing - KNOWN_PENDING)
    assert not unexpected, (
        "stage-runbook-executor-context.ps1 references paths that do not exist, so the "
        "runbook-executor image cannot be staged: " + ", ".join(unexpected)
    )


def test_known_pending_entries_are_removed_once_their_content_lands(staged_paths):
    files, directories = _tracked()
    missing = {p for p in staged_paths if p not in files and p not in directories}
    landed = sorted(KNOWN_PENDING & (files | directories))
    assert not landed, (
        "these paths now exist and must be dropped from KNOWN_PENDING so the ratchet "
        "keeps tightening: " + ", ".join(landed)
    )
    unreferenced = sorted(KNOWN_PENDING - missing)
    assert not unreferenced, (
        "KNOWN_PENDING names entries the stager no longer references; remove them: "
        + ", ".join(unreferenced)
    )
