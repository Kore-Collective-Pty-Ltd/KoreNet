"""Inbound JWT contract tests for Treasury OS."""

from __future__ import annotations

import time

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from tos.config import Settings
from tos.security import JwtVerifier, SecurityError

ISSUER = "https://auth.korenet.cloud"
AUDIENCE = "korenet-fleet"
HMAC_SECRET = "test-only-tos-mcp-hmac-secret-32-bytes-minimum"


def _claims() -> dict[str, object]:
    now = int(time.time())
    return {
        "sub": "mcp-treasury-os",
        "iss": ISSUER,
        "aud": AUDIENCE,
        "role": "observer",
        "iat": now,
        "nbf": now,
        "exp": now + 300,
    }


def _settings(**overrides) -> Settings:
    values = {
        "auth_enforce": True,
        "auth_issuer": ISSUER,
        "auth_audience": AUDIENCE,
        "korenet_jwt_secret": HMAC_SECRET,
    }
    values.update(overrides)
    return Settings(**values)


def test_verifier_accepts_hs256_mcp_token_with_tos_claims():
    token = jwt.encode(_claims(), HMAC_SECRET, algorithm="HS256")

    claims = JwtVerifier(_settings(jwt_public_key=None)).verify(token)

    assert claims["verified"] is True
    assert claims["sub"] == "mcp-treasury-os"


def test_verifier_accepts_rs256_without_hmac_fallback():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = (
        private_key.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode("ascii")
    )
    token = jwt.encode(_claims(), private_key, algorithm="RS256")

    claims = JwtVerifier(
        _settings(jwt_public_key=public_key, korenet_jwt_secret=None)
    ).verify(token)

    assert claims["verified"] is True


def test_verifier_fails_closed_when_hs256_key_is_missing():
    token = jwt.encode(_claims(), HMAC_SECRET, algorithm="HS256")

    with pytest.raises(SecurityError) as exc_info:
        JwtVerifier(_settings(jwt_public_key=None, korenet_jwt_secret=None)).verify(
            token
        )

    assert exc_info.value.code == "JWT_HMAC_KEY_NOT_PROVISIONED"
    assert exc_info.value.http_status == 503


def test_verifier_rejects_unsupported_algorithm_before_key_selection():
    token = jwt.encode(_claims(), key="", algorithm="none")

    with pytest.raises(SecurityError) as exc_info:
        JwtVerifier(_settings(jwt_public_key=None)).verify(token)

    assert exc_info.value.code == "JWT_ALGORITHM_NOT_ALLOWED"
    assert exc_info.value.http_status == 401


def test_verifier_does_not_use_rsa_public_key_as_hmac_secret():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = (
        private_key.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode("ascii")
    )
    token = jwt.encode(_claims(), "attacker-controlled-secret", algorithm="HS256")

    with pytest.raises(SecurityError) as exc_info:
        JwtVerifier(
            _settings(jwt_public_key=public_key, korenet_jwt_secret=HMAC_SECRET)
        ).verify(token)

    assert exc_info.value.code == "JWT_INVALID"
    assert exc_info.value.http_status == 401
