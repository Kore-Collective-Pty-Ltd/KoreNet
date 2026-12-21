"""RS256 dual-verify tests for the FastAPI LICK auth middleware (S2b, Python side).

Mirrors the .NET Common.Fabric behavior: RS256 is only accepted after HMAC fails, AND only
when LICK_ACCEPT_RS256=true AND a public key is configured. The RS256 signature is produced
over the SAME `canonical + "\n" + ts` input the HMAC path uses, confirming canonicalization
parity with Common.Fabric.Security.LickHmac.
"""

from __future__ import annotations

import base64
import time

import pytest

from korenet_infrastructure.middleware.auth_middleware import _validate_lick_signature

cryptography = pytest.importorskip("cryptography")
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import padding, rsa  # noqa: E402


def _sign_rs256(private_key, canonical: str, ts: str) -> str:
    message = f"{canonical}\n{ts}".encode("utf-8")
    sig = private_key.sign(message, padding.PKCS1v15(), hashes.SHA256())
    return base64.b64encode(sig).decode("ascii")


def test_rs256_flag_gated_and_hmac_unaffected(monkeypatch):
    # Body is already compact JSON so the verifier's json round-trip reproduces `canonical`.
    body = b'{"a":1,"b":"x"}'
    canonical = '{"a":1,"b":"x"}'
    ts = str(int(time.time()))

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    pem = (
        private_key.public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode("ascii")
    )
    rs256_sig = _sign_rs256(private_key, canonical, ts)

    # A non-matching HMAC key: the HMAC path must fail so the RS256 fallback is exercised.
    hmac_key = b"hmac-key-that-will-not-match-rs256"

    # (1) Flag OFF + key present => RS256 signature NOT accepted (fail-closed default).
    monkeypatch.delenv("LICK_ACCEPT_RS256", raising=False)
    monkeypatch.setenv("LICK_RS256_PUBLIC_KEY_PEM", pem)
    assert _validate_lick_signature(body, rs256_sig, ts, hmac_key) is False

    # (2) Flag ON + key present => RS256 signature accepted.
    monkeypatch.setenv("LICK_ACCEPT_RS256", "true")
    assert _validate_lick_signature(body, rs256_sig, ts, hmac_key) is True

    # (3) hex-encoded RS256 signature also accepted (hex-subset-of-base64 decode ordering).
    hex_sig = base64.b64decode(rs256_sig).hex()
    assert _validate_lick_signature(body, hex_sig, ts, hmac_key) is True

    # (4) Flag ON but no key configured => RS256 path unreachable, still fail-closed.
    monkeypatch.delenv("LICK_RS256_PUBLIC_KEY_PEM", raising=False)
    assert _validate_lick_signature(body, rs256_sig, ts, hmac_key) is False


def test_hmac_still_validates_with_flag_on(monkeypatch):
    import hashlib
    import hmac as _hmac

    body = b'{"amount":100,"currency":"USD"}'
    canonical = '{"amount":100,"currency":"USD"}'
    ts = str(int(time.time()))
    key = b"a-real-hmac-key"
    expected = _hmac.new(
        key, f"{canonical}\n{ts}".encode("utf-8"), hashlib.sha256
    ).hexdigest()

    monkeypatch.setenv("LICK_ACCEPT_RS256", "true")  # RS256 on must not break HMAC
    monkeypatch.delenv("LICK_RS256_PUBLIC_KEY_PEM", raising=False)
    assert _validate_lick_signature(body, expected, ts, key) is True

    # tampered signature is rejected
    tampered = expected[:-1] + ("1" if expected.endswith("0") else "0")
    assert tampered != expected
    assert _validate_lick_signature(body, tampered, ts, key) is False
