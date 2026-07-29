<<<<<<< HEAD
"""
KoreID off-spec minter RATCHET guard.

The KoreID Display Number specification defines the single non-negotiable form
(DDMMYYTT/PPTNNNNN-CCCK-AAAA-BBBB-PPPPTCCCCRRR). Historically many modules
minted their own off-spec ids (``KORE-<TYPE>-...``, ``KORE{yyyyMMdd}...``,
interpolated ``$"KORE-{...}"`` / ``f"KORE-{...}"``). The canonical generators
(``symbolic/core/koreid_display_service.build_display_number`` and the .NET
``Common.Fabric`` ``KoreIdService`` / ``KoreIdDisplayFormatService``) are now
spec-compliant; this guard stops the *bleeding*:

* It scans the controlled source roots for off-spec KoreID **minting**.
* Every file that currently offends is frozen in
  ``tests/koreid_offspec_baseline.json``.
* If a file **not** in the baseline mints an off-spec id, this test FAILS —
  no NEW off-spec minter can land.
* If a baselined file no longer offends (migrated), the test FAILS asking you
  to remove it from the baseline — the ratchet only tightens.

Scope: source code only. Historical output artifacts (root-level result JSON,
PDFs, .fin/.txt receipts) are immutable audit records and out of scope.
"""

import json
import pathlib
import re

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
_BASELINE_PATH = _REPO_ROOT / "tests" / "koreid_offspec_baseline.json"

# Controlled, actively-developed source roots. Root-level historical scripts and
# artifact dirs are deliberately excluded.
_ROOTS = [
    "services",
    "Common.Fabric",
    "korenet_infrastructure",
    "symbolic",
    "KoreNet.API",
    "src/modules",
]
_EXCLUDE_PARTS = {
    "bin",
    "obj",
    "node_modules",
    "__pycache__",
    ".git",
    "TeamsAgentManifests",
    "production_zips",
    "wwwroot",
}
_EXTS = {".py", ".cs", ".ts", ".tsx", ".js"}

# Off-spec KoreID *minting* signatures: an interpolated string that begins a
# KoreID (``$"KORE-`` / ``f"KORE{``) or a hardcoded typed-id literal prefix.
_MINT_RE = re.compile(
    r"""([fF$]["']KORE[-{])"""
    r"""|(["']KORE-(TXN|VLT|MSG|ENT|VCH|KRP|LCK|BIO|SOV|SAT|ASR|CLR|CRD|STL|PAR|SYN|BRD|REG)-)"""
)


def _scan_offenders() -> set[str]:
    offenders: set[str] = set()
    for root in _ROOTS:
        rp = _REPO_ROOT / root
        if not rp.exists():
            continue
        for p in rp.rglob("*"):
            if p.suffix.lower() not in _EXTS:
                continue
            if any(part in _EXCLUDE_PARTS for part in p.parts):
                continue
            if "test" in p.name.lower():
                continue
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if _MINT_RE.search(txt):
                rel = p.relative_to(_REPO_ROOT).as_posix()
                offenders.add(rel)
    return offenders


def _load_baseline() -> set[str]:
    data = json.loads(_BASELINE_PATH.read_text(encoding="utf-8"))
    return set(data["baseline"])


def test_no_new_offspec_koreid_minters():
    """A file NOT in the baseline must never mint an off-spec KoreID."""
    offenders = _scan_offenders()
    baseline = _load_baseline()
    new_offenders = sorted(offenders - baseline)
    assert not new_offenders, (
        "New off-spec KoreID minter(s) detected. Use the canonical generator "
        "(symbolic/core/koreid_display_service.build_display_number or the .NET "
        "Common.Fabric KoreIdService) instead of hand-building 'KORE-...' ids:\n  "
        + "\n  ".join(new_offenders)
    )


def test_baseline_has_no_stale_entries():
    """A migrated (now-clean) file must be removed from the baseline (ratchet)."""
    offenders = _scan_offenders()
    baseline = _load_baseline()
    stale = sorted(baseline - offenders)
    assert not stale, (
        "These files no longer mint off-spec KoreIDs — remove them from "
        "tests/koreid_offspec_baseline.json so the ratchet tightens:\n  "
        + "\n  ".join(stale)
    )
=======
"""
KoreID off-spec minter RATCHET guard.

The KoreID Display Number specification defines the single non-negotiable form
(DDMMYYTT/PPTNNNNN-CCCK-AAAA-BBBB-PPPPTCCCCRRR). Historically many modules
minted their own off-spec ids (``KORE-<TYPE>-...``, ``KORE{yyyyMMdd}...``,
interpolated ``$"KORE-{...}"`` / ``f"KORE-{...}"``). The canonical generators
(``symbolic/core/koreid_display_service.build_display_number`` and the .NET
``Common.Fabric`` ``KoreIdService`` / ``KoreIdDisplayFormatService``) are now
spec-compliant; this guard stops the *bleeding*:

* It scans the controlled source roots for off-spec KoreID **minting**.
* Every file that currently offends is frozen in
  ``tests/koreid_offspec_baseline.json``.
* If a file **not** in the baseline mints an off-spec id, this test FAILS —
  no NEW off-spec minter can land.
* If a baselined file no longer offends (migrated), the test FAILS asking you
  to remove it from the baseline — the ratchet only tightens.

Scope: source code only. Historical output artifacts (root-level result JSON,
PDFs, .fin/.txt receipts) are immutable audit records and out of scope.
"""

import json
import pathlib
import re

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
_BASELINE_PATH = _REPO_ROOT / "tests" / "koreid_offspec_baseline.json"

# Controlled, actively-developed source roots. Root-level historical scripts and
# artifact dirs are deliberately excluded.
_ROOTS = [
    "services",
    "Common.Fabric",
    "korenet_infrastructure",
    "symbolic",
    "KoreNet.API",
    "src/modules",
]
_EXCLUDE_PARTS = {
    "bin",
    "obj",
    "node_modules",
    "__pycache__",
    ".git",
    "TeamsAgentManifests",
    "production_zips",
    "wwwroot",
}
_EXTS = {".py", ".cs", ".ts", ".tsx", ".js"}

# Off-spec KoreID *minting* signatures: an interpolated string that begins a
# KoreID (``$"KORE-`` / ``f"KORE{``) or a hardcoded typed-id literal prefix.
_MINT_RE = re.compile(
    r"""([fF$]["']KORE[-{])"""
    r"""|(["']KORE-(TXN|VLT|MSG|ENT|VCH|KRP|LCK|BIO|SOV|SAT|ASR|CLR|CRD|STL|PAR|SYN|BRD|REG)-)"""
)


def _scan_offenders() -> set[str]:
    offenders: set[str] = set()
    for root in _ROOTS:
        rp = _REPO_ROOT / root
        if not rp.exists():
            continue
        for p in rp.rglob("*"):
            if p.suffix.lower() not in _EXTS:
                continue
            if any(part in _EXCLUDE_PARTS for part in p.parts):
                continue
            if "test" in p.name.lower():
                continue
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if _MINT_RE.search(txt):
                rel = p.relative_to(_REPO_ROOT).as_posix()
                offenders.add(rel)
    return offenders


def _load_baseline() -> set[str]:
    data = json.loads(_BASELINE_PATH.read_text(encoding="utf-8"))
    return set(data["baseline"])


def test_no_new_offspec_koreid_minters():
    """A file NOT in the baseline must never mint an off-spec KoreID."""
    offenders = _scan_offenders()
    baseline = _load_baseline()
    new_offenders = sorted(offenders - baseline)
    assert not new_offenders, (
        "New off-spec KoreID minter(s) detected. Use the canonical generator "
        "(symbolic/core/koreid_display_service.build_display_number or the .NET "
        "Common.Fabric KoreIdService) instead of hand-building 'KORE-...' ids:\n  "
        + "\n  ".join(new_offenders)
    )


def test_baseline_has_no_stale_entries():
    """A migrated (now-clean) file must be removed from the baseline (ratchet)."""
    offenders = _scan_offenders()
    baseline = _load_baseline()
    stale = sorted(baseline - offenders)
    assert not stale, (
        "These files no longer mint off-spec KoreIDs — remove them from "
        "tests/koreid_offspec_baseline.json so the ratchet tightens:\n  "
        + "\n  ".join(stale)
    )
>>>>>>> origin/main
