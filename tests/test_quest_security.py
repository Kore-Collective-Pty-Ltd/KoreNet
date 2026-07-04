"""Tests for Q.U.E.S.T. request validation (services/shared/quest_security.py)."""

from __future__ import annotations

import hashlib
import os
import sys
import time

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
import quest_security as qs  # noqa: E402
from quest_security import (  # noqa: E402
    NonceCache,
    QuestConfig,
    QuestError,
    QuestValidator,
)

NOW = 1_800_000_000  # fixed clock
AGENT = "benjii-core"
LICK_KEY = "unit-test-lick-key"


@pytest.fixture(scope="module")
def rsa_keys():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    priv = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    pub = (
        key.public_key()
        .public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        .decode()
    )
    return priv, pub


def _cfg(pub):
    return QuestConfig(
        issuer="https://auth.korenet.cloud",
        audience="korenet-fleet",
        jwt_algorithm="RS256",
        jwt_key=pub,
        lick_key_resolver=lambda a: LICK_KEY if a == AGENT else None,
    )


def _validator(pub):
    return QuestValidator(
        _cfg(pub), clock=lambda: NOW, nonce_cache=NonceCache(lambda: NOW)
    )


def _token(priv, **over):
    # PyJWT validates iat/exp against the real wall clock, so base them on
    # time.time() (the fixed NOW clock only governs LICK freshness).
    now = int(time.time())
    claims = {
        "iss": "https://auth.korenet.cloud",
        "aud": "korenet-fleet",
        "sub": AGENT,
        "iat": now - 10,
        "exp": now + 300,
    }
    claims.update(over)
    return jwt.encode(claims, priv, algorithm="RS256")


# ---- identity / JWT ----------------------------------------------------
def test_jwt_valid(rsa_keys):
    priv, pub = rsa_keys
    claims = _validator(pub).verify_jwt(_token(priv))
    assert claims["sub"] == AGENT


def test_jwt_expired(rsa_keys):
    priv, pub = rsa_keys
    with pytest.raises(QuestError) as e:
        _validator(pub).verify_jwt(_token(priv, exp=int(time.time()) - 1))
    assert e.value.check == "identity" and e.value.status == 401


def test_jwt_wrong_audience(rsa_keys):
    priv, pub = rsa_keys
    with pytest.raises(QuestError):
        _validator(pub).verify_jwt(_token(priv, aud="someone-else"))


def test_jwt_wrong_issuer(rsa_keys):
    priv, pub = rsa_keys
    with pytest.raises(QuestError):
        _validator(pub).verify_jwt(_token(priv, iss="https://evil.example"))


def test_jwt_key_not_provisioned():
    v = QuestValidator(
        QuestConfig(issuer="i", audience="a", jwt_key=None), clock=lambda: NOW
    )
    with pytest.raises(QuestError) as e:
        v.verify_jwt("whatever")
    assert e.value.status == 503  # fail-closed on missing Key Vault material


# ---- signature / LICK --------------------------------------------------
def test_lick_valid(rsa_keys):
    _, pub = rsa_keys
    v = _validator(pub)
    body = b'{"amount":"100"}'
    sig = v.sign_lick(LICK_KEY, str(NOW), "nonce-1", body)
    assert v.verify_lick(AGENT, str(NOW), "nonce-1", body, sig) is True


def test_lick_tampered_body(rsa_keys):
    _, pub = rsa_keys
    v = _validator(pub)
    sig = v.sign_lick(LICK_KEY, str(NOW), "n2", b"original")
    with pytest.raises(QuestError) as e:
        v.verify_lick(AGENT, str(NOW), "n2", b"tampered", sig)
    assert e.value.check == "signature" and e.value.status == 403


def test_lick_missing_material(rsa_keys):
    _, pub = rsa_keys
    with pytest.raises(QuestError) as e:
        _validator(pub).verify_lick(AGENT, str(NOW), "", b"", "")
    assert e.value.status == 403  # NO_SIGNATURE_NO_TRUST


def test_lick_stale_timestamp(rsa_keys):
    _, pub = rsa_keys
    v = _validator(pub)
    old = str(NOW - 10_000)
    sig = v.sign_lick(LICK_KEY, old, "n3", b"x")
    with pytest.raises(QuestError):
        v.verify_lick(AGENT, old, "n3", b"x", sig)


def test_lick_replay_blocked(rsa_keys):
    _, pub = rsa_keys
    v = _validator(pub)
    body = b"x"
    sig = v.sign_lick(LICK_KEY, str(NOW), "n4", body)
    assert v.verify_lick(AGENT, str(NOW), "n4", body, sig) is True
    with pytest.raises(QuestError) as e:  # same nonce again
        v.verify_lick(AGENT, str(NOW), "n4", body, sig)
    assert "replay" in str(e.value).lower()


def test_lick_key_not_provisioned(rsa_keys):
    _, pub = rsa_keys
    v = _validator(pub)
    sig = v.sign_lick(LICK_KEY, str(NOW), "n5", b"x")
    with pytest.raises(QuestError) as e:
        v.verify_lick("unknown-agent", str(NOW), "n5", b"x", sig)
    assert e.value.status == 503


# ---- koreid ------------------------------------------------------------
def test_koreid_ok(rsa_keys):
    _, pub = rsa_keys
    kid = koreid.mint("TXN", "PAY", {"a": 1})
    assert _validator(pub).verify_koreid(kid) == kid


def test_koreid_missing(rsa_keys):
    _, pub = rsa_keys
    with pytest.raises(QuestError) as e:
        _validator(pub).verify_koreid(None)
    assert e.value.status == 400 and e.value.check == "koreid"


def test_koreid_invalid(rsa_keys):
    _, pub = rsa_keys
    with pytest.raises(QuestError):
        _validator(pub).verify_koreid("not-a-koreid")


# ---- full pipeline -----------------------------------------------------
def test_validate_full_success(rsa_keys):
    priv, pub = rsa_keys
    v = _validator(pub)
    body = b'{"op":"x"}'
    kid = koreid.mint("TXN", "PAY", {"a": 1})
    headers = {
        "Authorization": f"Bearer {_token(priv)}",
        "X-Kore-Agent-Id": AGENT,
        "X-Kore-LICK-Timestamp": str(NOW),
        "X-Kore-LICK-Nonce": "nfull",
        "X-Kore-LICK-Signature": v.sign_lick(LICK_KEY, str(NOW), "nfull", body),
        "X-Kore-Id": kid,
    }
    ctx = v.validate(headers, body)
    assert (
        ctx["agent_id"] == AGENT
        and ctx["kore_id"] == kid
        and ctx["claims"]["sub"] == AGENT
    )


def test_validate_identity_checked_first(rsa_keys):
    _, pub = rsa_keys
    v = _validator(pub)
    # no bearer -> identity failure even though other material is absent too
    with pytest.raises(QuestError) as e:
        v.validate({"X-Kore-Id": "x"}, b"")
    assert e.value.check == "identity"
