"""Guards the Technical Custodian attestation on KORE-SSCD-2025-001.

Nothing else executes Scripts/verify_sscd_attestation.py, so without this the
attestation could stop verifying and no one would find out.
"""

from __future__ import annotations

import hashlib
import importlib.util
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DECLARATION = ROOT / "docs/governance/SUPERSEDING_SOVEREIGN_CONTROL_DECLARATION.md"

# ci.yml installs cryptography best-effort (`|| true`); skip rather than break collection.
pytest.importorskip("cryptography")


def _load_verifier():
    path = ROOT / "Scripts/verify_sscd_attestation.py"
    spec = importlib.util.spec_from_file_location("verify_sscd_attestation", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


verifier = _load_verifier()


def _checks(declaration: pathlib.Path) -> tuple[bool, bool, bool]:
    body = verifier.attested_body_sha256(declaration)
    digest = hashlib.sha256(verifier.canonical_payload(body).encode("utf-8")).digest()
    return (
        body == verifier.RECORDED["declarationBodySha256"],
        digest.hex() == verifier.RECORDED["payloadSha256"],
        verifier.verify_signature(digest),
    )


def _copy(tmp_path: pathlib.Path, old: str, new: str) -> pathlib.Path:
    text = DECLARATION.read_text(encoding="utf-8")
    assert old in text, f"fixture anchor no longer present: {old!r}"
    target = tmp_path / "declaration.md"
    target.write_text(text.replace(old, new), encoding="utf-8")
    return target


def test_attestation_holds_or_is_spent_by_a_recorded_signature():
    if all(_checks(DECLARATION)):
        return
    # The attested body ends at the attestation heading, so it contains the blank
    # Sovereign Authority block; recording a signature there invalidates it by design.
    assert not verifier.sovereign_block_unsigned(DECLARATION), (
        "The declaration text above the attestation heading changed while the "
        "Sovereign Authority block is still blank. This is not an expected "
        "invalidation - treat it as tampering until the diff is explained."
    )
    pytest.skip(
        "Attestation spent: a signature is recorded in the declaration. "
        "Re-issue the custodian attestation over the signed text, or strike it."
    )


def test_body_altered_above_the_anchor_is_rejected(tmp_path):
    altered = _copy(tmp_path, "Kore Collective Pty Ltd", "Some Other Entity")
    assert not any(_checks(altered))
    assert verifier.sovereign_block_unsigned(altered)


def test_recorded_signature_is_distinguishable_from_tampering(tmp_path):
    signed = _copy(
        tmp_path,
        verifier.SOVEREIGN_PLACEHOLDER,
        "| **Sovereign Authority** | Bryan Wayne Maiden | /s/ B.W. Maiden |",
    )
    assert not any(_checks(signed))
    assert not verifier.sovereign_block_unsigned(signed)


def test_anchor_must_be_unique(tmp_path):
    duplicated = _copy(
        tmp_path,
        "**Technical Custodian attestation",
        "**Technical Custodian attestation (copy)**\n\n**Technical Custodian attestation",
    )
    with pytest.raises(SystemExit):
        verifier.attested_body_sha256(duplicated)
