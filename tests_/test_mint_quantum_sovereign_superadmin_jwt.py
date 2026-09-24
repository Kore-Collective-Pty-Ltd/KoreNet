"""Tests for the quantum-sovereign superadmin JWT minter.

No real key is used — a throwaway HS256 secret proves the mint/verify contract.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import importlib.util
import json
import os
from pathlib import Path

import pytest

_SCRIPT = (
    Path(__file__).resolve().parent.parent
    / "Scripts"
    / "mint_quantum_sovereign_superadmin_jwt.py"
)
_spec = importlib.util.spec_from_file_location("mint_qs_superadmin_jwt", _SCRIPT)
mint = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mint)  # type: ignore[union-attr]


def _b64url_decode(seg: str) -> bytes:
    return base64.urlsafe_b64decode(seg + "=" * (-len(seg) % 4))


def test_build_claims_matches_quantum_sovereign_superadmin_contract():
    claims = mint.build_claims(now=1_000_000)
    assert claims["iss"] == "https://auth.korenet.cloud"
    assert claims["aud"] == ["korenet-fleet", "api.korenet.cloud"]
    assert claims["roles"] == ["superadmin"]
    assert claims["role"] == "superadmin"
    assert claims["purpose"] == "superadmin"
    assert claims["authority"] == "superadmin"
    assert claims["scope"] == "universal"
    assert claims["sovereigntyTier"] == "quantum-sovereign"
    assert claims["exp"] - claims["iat"] == mint.DEFAULT_TTL_SECONDS
    assert claims["iat"] == claims["nbf"] == 1_000_000
    assert claims["jti"]  # non-empty


def test_build_claims_rejects_nonpositive_ttl():
    with pytest.raises(ValueError):
        mint.build_claims(ttl_seconds=0)


def test_mint_hs256_produces_a_verifiable_token():
    secret = "throwaway-test-secret"
    claims = mint.build_claims(
        principal="ops@korenet.cloud", ttl_seconds=60, now=2_000_000
    )
    token = mint.mint_hs256(claims, secret)
    header_seg, payload_seg, sig_seg = token.split(".")

    # Signature verifies with the same secret (and only that secret).
    expected = (
        base64.urlsafe_b64encode(
            hmac.new(
                secret.encode(), f"{header_seg}.{payload_seg}".encode(), hashlib.sha256
            ).digest()
        )
        .rstrip(b"=")
        .decode()
    )
    assert hmac.compare_digest(expected, sig_seg)

    header = json.loads(_b64url_decode(header_seg))
    assert header == {"alg": "HS256", "typ": "JWT"}
    payload = json.loads(_b64url_decode(payload_seg))
    assert payload["sub"] == "ops@korenet.cloud"
    assert payload["sovereigntyTier"] == "quantum-sovereign"


def test_mint_hs256_signature_is_secret_bound():
    claims = mint.build_claims(now=3_000_000)
    token = mint.mint_hs256(claims, "secret-A")
    header_seg, payload_seg, sig_seg = token.split(".")
    wrong = (
        base64.urlsafe_b64encode(
            hmac.new(
                b"secret-B", f"{header_seg}.{payload_seg}".encode(), hashlib.sha256
            ).digest()
        )
        .rstrip(b"=")
        .decode()
    )
    assert not hmac.compare_digest(wrong, sig_seg)


def test_mint_hs256_fails_closed_on_empty_secret():
    claims = mint.build_claims()
    with pytest.raises(mint.SigningKeyUnavailable):
        mint.mint_hs256(claims, "")


def test_cli_fails_closed_when_no_key(monkeypatch, capsys):
    for var in mint._ENV_SECRET_VARS:
        monkeypatch.delenv(var, raising=False)
    rc = mint.main([])  # HS256 default, no key source
    assert rc == 2
    err = capsys.readouterr().err
    assert "FAIL-CLOSED" in err
    assert "NEVER hardcoded" in err


def test_source_contains_no_hardcoded_secret_literal():
    text = _SCRIPT.read_text(encoding="utf-8")
    # Guard against the known leaked HS256 key literals ever being pasted in.
    assert "Production-Grade" not in text
    assert "S!exy" not in text
