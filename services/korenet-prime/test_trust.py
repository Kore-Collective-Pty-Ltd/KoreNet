"""Sovereign Identity & Trust Layer tests (#3) — KoreID, VCs, LICK, risk."""

from __future__ import annotations

import time

import pytest

from trust import TrustEngine, TrustError


def _engine() -> TrustEngine:
    return TrustEngine(signing_key=b"unit-signing-key", lick_key=b"unit-lick-key")


# -- KoreID auth tokens ------------------------------------------------------
def test_koreid_mint_and_verify_roundtrip():
    eng = _engine()
    token = eng.mint_koreid("agent:sentinel", tier=1, scope=["read:events"])
    claims = eng.verify_koreid(token)
    assert claims["sub"] == "agent:sentinel"
    assert claims["tier"] == 1
    assert claims["scope"] == ["read:events"]
    assert claims["iss"] == "korenet-prime"


def test_koreid_tampered_signature_rejected():
    eng = _engine()
    token = eng.mint_koreid("agent:x", tier=0, scope=[])
    prefix, payload, sig = token.split(".")
    tampered = f"{prefix}.{payload}.{sig[:-2]}XY"
    with pytest.raises(TrustError):
        eng.verify_koreid(tampered)


def test_koreid_wrong_key_rejected():
    a = _engine()
    b = TrustEngine(signing_key=b"different-key", lick_key=b"l")
    token = a.mint_koreid("agent:x", tier=0, scope=[])
    with pytest.raises(TrustError):
        b.verify_koreid(token)


def test_koreid_expiry_rejected():
    eng = _engine()
    token = eng.mint_koreid("agent:x", tier=0, scope=[], ttl=1)
    time.sleep(2.2)
    with pytest.raises(TrustError):
        eng.verify_koreid(token)


def test_koreid_invalid_tier_fail_closed():
    eng = _engine()
    with pytest.raises(TrustError):
        eng.mint_koreid("s", tier=5, scope=[])


# -- Verifiable credentials --------------------------------------------------
def test_credential_issue_and_verify():
    eng = _engine()
    vc = eng.issue_credential("korenet-prime", "user:alice", {"role": "operator"})
    body = eng.verify_credential(vc)
    assert body["issuer"] == "korenet-prime"
    assert body["subject"] == "user:alice"
    assert body["claims"] == {"role": "operator"}


def test_credential_tamper_rejected():
    eng = _engine()
    vc = eng.issue_credential("korenet-prime", "user:alice", {"role": "operator"})
    vc["credential"]["claims"]["role"] = "admin"  # privilege escalation attempt
    with pytest.raises(TrustError):
        eng.verify_credential(vc)


# -- LICK request signing ----------------------------------------------------
def test_lick_sign_and_verify_roundtrip():
    eng = _engine()
    headers = eng.lick_sign("POST", "/api/v1/orchestrate", '{"objective":"x"}')
    assert eng.lick_verify(
        "POST", "/api/v1/orchestrate", '{"objective":"x"}',
        headers["X-Kore-LICK-Signature"],
        headers["X-Kore-LICK-Timestamp"],
        headers["X-Kore-LICK-Nonce"],
    )


def test_lick_replay_rejected():
    eng = _engine()
    headers = eng.lick_sign("GET", "/health", "")
    args = (
        "GET", "/health", "",
        headers["X-Kore-LICK-Signature"],
        headers["X-Kore-LICK-Timestamp"],
        headers["X-Kore-LICK-Nonce"],
    )
    assert eng.lick_verify(*args)  # first use ok
    with pytest.raises(TrustError):  # replay of same nonce
        eng.lick_verify(*args)


def test_lick_body_tamper_rejected():
    eng = _engine()
    headers = eng.lick_sign("POST", "/pay", '{"amount":100}')
    with pytest.raises(TrustError):
        eng.lick_verify(
            "POST", "/pay", '{"amount":1000000}',  # body swapped
            headers["X-Kore-LICK-Signature"],
            headers["X-Kore-LICK-Timestamp"],
            headers["X-Kore-LICK-Nonce"],
        )


# -- Adaptive risk-based access ---------------------------------------------
def test_risk_low_allows():
    eng = _engine()
    r = eng.risk_score(
        {"deviceAttested": True, "passkeyPresent": True, "knownDevice": True}
    )
    assert r["decision"] == "allow"
    assert r["score"] < 30


def test_risk_medium_steps_up():
    eng = _engine()
    r = eng.risk_score(
        {"deviceAttested": True, "passkeyPresent": False, "knownDevice": False}
    )
    assert r["decision"] == "step-up"


def test_risk_high_denies():
    eng = _engine()
    r = eng.risk_score(
        {
            "deviceAttested": False,
            "passkeyPresent": False,
            "knownDevice": False,
            "impossibleTravel": True,
        }
    )
    assert r["decision"] == "deny"
    assert "impossible-travel" in r["reasons"]


def test_engine_requires_keys_fail_closed():
    with pytest.raises(TrustError):
        TrustEngine(signing_key=b"", lick_key=b"x")
