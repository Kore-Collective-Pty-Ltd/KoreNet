"""Tests for inbound fleet-caller verification (LICK + fleet JWT).

Round-trips the outbound signer (fleet_headers) through the inbound verifier
(verify_inbound) to prove a genuine fleet call verifies, a tampered body fails
LICK, and an unauthenticated end-user call is simply not fleet-verified (never
raises — enforcement is a separate, default-off decision).
"""
from __future__ import annotations

import sys
from pathlib import Path

_APP_ROOT = Path(__file__).resolve().parents[1]
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))

from app.config import Settings  # noqa: E402
from app.lick import fleet_headers, verify_inbound  # noqa: E402


class _CIHeaders(dict):
    """Case-insensitive .get() mimicking Starlette request.headers."""

    def get(self, key, default=""):
        for k, v in self.items():
            if k.lower() == key.lower():
                return v
        return default


def _settings(monkeypatch) -> Settings:
    monkeypatch.setenv("KORENET_JWT_SECRET", "unit-test-jwt-secret")
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", "unit-test-lick-key")
    monkeypatch.setenv("CHAT_GATEWAY_LICK_AGENT", "chat-gateway")
    return Settings()


def test_valid_fleet_call_verifies(monkeypatch) -> None:
    s = _settings(monkeypatch)
    body = b'{"agentId":"benjii-prime","title":"x"}'
    headers = _CIHeaders(fleet_headers(s, "POST", "/api/sessions", body.decode()))
    ident = verify_inbound(s, headers, body)
    assert ident.jwt_valid is True
    assert ident.lick_valid is True
    assert ident.fleet_verified is True
    assert ident.reason == "ok"


def test_tampered_body_fails_lick(monkeypatch) -> None:
    s = _settings(monkeypatch)
    signed_body = b'{"agentId":"benjii-prime"}'
    headers = _CIHeaders(fleet_headers(s, "POST", "/api/sessions", signed_body.decode()))
    ident = verify_inbound(s, headers, b'{"agentId":"attacker"}')  # different body
    assert ident.jwt_valid is True
    assert ident.lick_valid is False
    assert ident.fleet_verified is False
    assert ident.reason == "lick-invalid"


def test_unauthenticated_enduser_not_verified(monkeypatch) -> None:
    s = _settings(monkeypatch)
    ident = verify_inbound(s, _CIHeaders(), b"{}")
    assert ident.fleet_verified is False
    assert ident.jwt_valid is False
    assert ident.reason == "no-token"


def test_expired_jwt_rejected(monkeypatch) -> None:
    s = _settings(monkeypatch)
    # Mint with a negative TTL so exp is in the past.
    monkeypatch.setenv("KORENET_JWT_TTL_SECONDS", "-10")
    s_expired = Settings()
    headers = _CIHeaders(fleet_headers(s_expired, "POST", "/api/sessions", "{}"))
    ident = verify_inbound(s, headers, b"{}")
    assert ident.jwt_valid is False
    assert ident.reason == "expired"
