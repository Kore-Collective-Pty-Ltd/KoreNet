"""Tests for M365 / Entra inbound identity verification.

Generates a throwaway RSA keypair, publishes it as a JWKS entry (as Microsoft
would), mints RS256 tokens, and proves the gateway accepts a valid M365 bearer
as an inbound identity while rejecting bad audience / tenant / expiry / signature
and never trusting a token when no audience is configured. Never hits the
network — the JWKS cache is pre-populated.
"""
from __future__ import annotations

import base64
import json
import sys
import time
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

_APP_ROOT = Path(__file__).resolve().parents[1]
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))

from app import lick  # noqa: E402
from app.config import Settings  # noqa: E402
from app.lick import verify_inbound  # noqa: E402

_TENANT = "11111111-2222-3333-4444-555555555555"
_AUDIENCE = "api://chat-gateway"
_KID = "unit-test-kid-1"


class _CIHeaders(dict):
    def get(self, key, default=""):
        for k, v in self.items():
            if k.lower() == key.lower():
                return v
        return default


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _int_b64url(value: int) -> str:
    length = (value.bit_length() + 7) // 8
    return _b64url(value.to_bytes(length, "big"))


def _install_key():
    """Create an RSA key, register its public half in the JWKS cache."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pub = key.public_key().public_numbers()
    jwk = {"kty": "RSA", "kid": _KID, "n": _int_b64url(pub.n), "e": _int_b64url(pub.e)}
    uri = lick._jwks_uri(_TENANT)
    lick._JWKS_CACHE[uri] = (time.time(), {_KID: jwk})
    return key


def _mint_token(key, *, aud=_AUDIENCE, tid=_TENANT, exp_delta=300, kid=_KID,
                iss=None) -> str:
    now = int(time.time())
    iss = iss if iss is not None else f"https://login.microsoftonline.com/{tid}/v2.0"
    header = _b64url(json.dumps({"alg": "RS256", "typ": "JWT", "kid": kid}).encode())
    payload = _b64url(json.dumps({
        "aud": aud, "iss": iss, "tid": tid, "oid": "user-oid-abc",
        "preferred_username": "user@korenet.cloud",
        "iat": now, "nbf": now - 5, "exp": now + exp_delta,
    }).encode())
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
    return f"{header}.{payload}.{_b64url(sig)}"


def _settings(monkeypatch, *, audience=_AUDIENCE, tenant=_TENANT, accept=True) -> Settings:
    monkeypatch.setenv("CHAT_GATEWAY_ACCEPT_M365_INBOUND", "true" if accept else "false")
    if audience:
        monkeypatch.setenv("CHAT_GATEWAY_ENTRA_AUDIENCE", audience)
    else:
        monkeypatch.delenv("CHAT_GATEWAY_ENTRA_AUDIENCE", raising=False)
    if tenant:
        monkeypatch.setenv("CHAT_GATEWAY_ENTRA_TENANT_ID", tenant)
    # No fleet keys — this is the end-user M365 path.
    monkeypatch.delenv("KORENET_JWT_SECRET", raising=False)
    monkeypatch.delenv("KORE_LICK_HMAC_KEY", raising=False)
    return Settings()


def test_valid_m365_token_verifies(monkeypatch) -> None:
    key = _install_key()
    s = _settings(monkeypatch)
    headers = _CIHeaders({"authorization": f"Bearer {_mint_token(key)}"})
    ident = verify_inbound(s, headers, b"{}")
    assert ident.verified is True
    assert ident.m365_verified is True
    assert ident.fleet_verified is False
    assert ident.identity_type == "m365"
    assert ident.user_principal == "user@korenet.cloud"
    assert ident.user_oid == "user-oid-abc"
    assert ident.reason == "ok"


def test_wrong_audience_rejected(monkeypatch) -> None:
    key = _install_key()
    s = _settings(monkeypatch)
    token = _mint_token(key, aud="api://someone-else")
    ident = verify_inbound(s, _CIHeaders({"authorization": f"Bearer {token}"}), b"{}")
    assert ident.m365_verified is False
    assert ident.verified is False
    assert ident.reason == "bad-audience"


def test_wrong_tenant_rejected(monkeypatch) -> None:
    key = _install_key()
    s = _settings(monkeypatch)
    token = _mint_token(key, tid="99999999-0000-0000-0000-000000000000")
    ident = verify_inbound(s, _CIHeaders({"authorization": f"Bearer {token}"}), b"{}")
    assert ident.m365_verified is False
    assert ident.reason == "bad-tenant"


def test_expired_m365_token_rejected(monkeypatch) -> None:
    key = _install_key()
    s = _settings(monkeypatch)
    token = _mint_token(key, exp_delta=-30)
    ident = verify_inbound(s, _CIHeaders({"authorization": f"Bearer {token}"}), b"{}")
    assert ident.m365_verified is False
    assert ident.reason == "expired"


def test_bad_signature_rejected(monkeypatch) -> None:
    key = _install_key()
    s = _settings(monkeypatch)
    token = _mint_token(key)
    head, payload, _sig = token.split(".")
    forged = f"{head}.{payload}.{_b64url(b'not-a-real-signature')}"
    ident = verify_inbound(s, _CIHeaders({"authorization": f"Bearer {forged}"}), b"{}")
    assert ident.m365_verified is False
    assert ident.reason == "bad-signature"


def test_no_audience_configured_trusts_nothing(monkeypatch) -> None:
    key = _install_key()
    s = _settings(monkeypatch, audience="")
    token = _mint_token(key)
    ident = verify_inbound(s, _CIHeaders({"authorization": f"Bearer {token}"}), b"{}")
    assert ident.m365_verified is False
    assert ident.verified is False


def test_m365_disabled_trusts_nothing(monkeypatch) -> None:
    key = _install_key()
    s = _settings(monkeypatch, accept=False)
    token = _mint_token(key)
    ident = verify_inbound(s, _CIHeaders({"authorization": f"Bearer {token}"}), b"{}")
    assert ident.m365_verified is False
    assert ident.verified is False
