"""Tests for verifiable credentials & selective disclosure (E006).

Covers services/shared/verifiable_credentials.py.
"""

from __future__ import annotations

import itertools
import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
import verifiable_credentials as vc  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _kid(n: str) -> str:
    return koreid.mint("AGT", "IDENTITY", {"e": n}, when=FIXED)


def _det_salt():
    counter = itertools.count()
    return lambda: f"salt-{next(counter):04d}"


def _issuer(key="issuer-key"):
    return vc.CredentialIssuer(
        _kid("issuer"), key, salt_source=_det_salt(), clock=lambda: FIXED
    )


def test_issue_and_verify_full_disclosure():
    iss = _issuer()
    cred = iss.issue(
        _kid("holder"),
        "kyc",
        {"name": "Alice", "country": "ZA", "tier": 3},
    )
    assert cred.id.startswith("KID-VC-IDENTITY-")
    verifier = vc.CredentialVerifier({cred.issuer: "issuer-key"}, clock=lambda: FIXED)
    pres = vc.CredentialIssuer.present(cred, ["name", "country", "tier"])
    assert verifier.verify(pres) is True


def test_selective_disclosure_hides_undisclosed():
    iss = _issuer()
    cred = iss.issue(_kid("holder"), "kyc", {"name": "Alice", "country": "ZA"})
    pres = vc.CredentialIssuer.present(cred, ["country"])
    # only the disclosed claim + its salt travel in the presentation
    assert "country" in pres.disclosed
    assert "name" not in pres.disclosed
    assert "name" not in pres.salts
    verifier = vc.CredentialVerifier({cred.issuer: "issuer-key"}, clock=lambda: FIXED)
    assert verifier.verify(pres) is True


def test_tampered_disclosed_value_fails():
    iss = _issuer()
    cred = iss.issue(_kid("holder"), "kyc", {"tier": 3})
    pres = vc.CredentialIssuer.present(cred, ["tier"])
    pres.disclosed["tier"] = 5  # forge a higher tier
    verifier = vc.CredentialVerifier({cred.issuer: "issuer-key"}, clock=lambda: FIXED)
    with pytest.raises(vc.CredentialError, match="commitment check"):
        verifier.verify(pres)


def test_untrusted_issuer_rejected():
    iss = _issuer()
    cred = iss.issue(_kid("holder"), "kyc", {"name": "Alice"})
    pres = vc.CredentialIssuer.present(cred, ["name"])
    verifier = vc.CredentialVerifier({_kid("someone-else"): "k"}, clock=lambda: FIXED)
    with pytest.raises(vc.CredentialError, match="not trusted"):
        verifier.verify(pres)


def test_wrong_key_signature_fails():
    iss = _issuer(key="issuer-key")
    cred = iss.issue(_kid("holder"), "kyc", {"name": "Alice"})
    pres = vc.CredentialIssuer.present(cred, ["name"])
    verifier = vc.CredentialVerifier({cred.issuer: "WRONG-key"}, clock=lambda: FIXED)
    with pytest.raises(vc.CredentialError):
        verifier.verify(pres)


def test_revocation_blocks_verification():
    iss = _issuer()
    cred = iss.issue(_kid("holder"), "kyc", {"name": "Alice"})
    pres = vc.CredentialIssuer.present(cred, ["name"])
    verifier = vc.CredentialVerifier({cred.issuer: "issuer-key"}, clock=lambda: FIXED)
    verifier.revoke(cred.id, "compromised")
    with pytest.raises(vc.CredentialError, match="revoked"):
        verifier.verify(pres)


def test_expiry_enforced():
    iss = _issuer()
    cred = iss.issue(
        _kid("holder"), "kyc", {"name": "Alice"}, expires_at=FIXED + timedelta(days=1)
    )
    pres = vc.CredentialIssuer.present(cred, ["name"])
    later = vc.CredentialVerifier(
        {cred.issuer: "issuer-key"}, clock=lambda: FIXED + timedelta(days=2)
    )
    with pytest.raises(vc.CredentialError, match="expired"):
        later.verify(pres)


def test_public_view_has_no_plaintext_claims():
    iss = _issuer()
    cred = iss.issue(_kid("holder"), "kyc", {"passport": "P-TOPSECRET-123"})
    env = cred.public_view()
    assert "claims" not in env
    assert "P-TOPSECRET-123" not in str(env)  # plaintext value never leaks
    assert "passport" in env["commitments"]  # only the commitment leaf (by name)


def test_issue_requires_koreid_subject():
    iss = _issuer()
    with pytest.raises(koreid.KoreIdError):
        iss.issue("not-a-koreid", "kyc", {"name": "Alice"})


def test_present_unknown_claim_rejected():
    iss = _issuer()
    cred = iss.issue(_kid("holder"), "kyc", {"name": "Alice"})
    with pytest.raises(vc.CredentialError):
        vc.CredentialIssuer.present(cred, ["nonexistent"])


def test_missing_issuer_key_fails_closed():
    with pytest.raises(vc.CredentialError, match="signing key"):
        vc.CredentialIssuer(_kid("issuer"), "", clock=lambda: FIXED)
