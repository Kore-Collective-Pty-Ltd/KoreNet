"""Behavioural coverage for the fleet-security middleware wired into six
estate units that were flagged missing-secured (estate gap register)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import importlib.util
import sys
import time
import uuid
from pathlib import Path

import pytest

jwt = pytest.importorskip("jwt")
pytest.importorskip("cryptography")
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

# (unit dir, entry module, env prefix, enforce-by-default, protected probe)
UNITS = [
    (
        "charts/korechain-listener",
        "listener_service",
        "KORECHAIN_LISTENER",
        False,
        ("get", "/status"),
    ),
    (
        "charts/korevault-ledger",
        "ledger_service",
        "KOREVAULT_LEDGER",
        False,
        ("get", "/protected-probe"),
    ),
    (
        "charts/reconciliation-cron",
        "reconcile",
        "RECONCILIATION_CRON",
        False,
        ("get", "/protected-probe"),
    ),
    (
        "services/livinci-orchestrator",
        "main",
        "LIVINCI_ORCHESTRATOR",
        False,
        ("get", "/api/v1/models"),
    ),
    (
        "services/sovereignbridge",
        "main",
        "SOVEREIGNBRIDGE",
        True,
        ("get", "/api/v1/bridge/supported-chains"),
    ),
    (
        "services/treasury-assert",
        "main",
        "TREASURY_ASSERT",
        True,
        ("get", "/api/v1/treasury/positions"),
    ),
]
IDS = [u[0].split("/")[-1] for u in UNITS]

_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_PUB_PEM = (
    _KEY.public_key()
    .public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    .decode()
)
_LICK_KEY = "test-lick-key-not-a-secret"


def _token(**overrides) -> str:
    now = int(time.time())
    claims = {
        "iss": "https://auth.korenet.cloud",
        "aud": "korenet-fleet",
        "sub": "fleet-test",
        "iat": now,
        "exp": now + 300,
    }
    claims.update(overrides)
    return jwt.encode(claims, _KEY, algorithm="RS256")


def _load(unit_dir: str, module: str, monkeypatch, env: dict):
    for k in list(env):
        monkeypatch.setenv(k, env[k])
    path = ROOT / unit_dir
    monkeypatch.syspath_prepend(str(path))
    for name in ("security", module):
        sys.modules.pop(name, None)
    spec = importlib.util.spec_from_file_location(
        f"_fleetsec_{uuid.uuid4().hex}", path / f"{module}.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.app


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for prefix in {u[2] for u in UNITS}:
        monkeypatch.delenv(f"{prefix}_AUTH_ENFORCE", raising=False)
        monkeypatch.delenv(f"{prefix}_LICK_KEY", raising=False)
    for k in ("KORENET_JWT_PUBLIC_KEY", "KORE_LICK_HMAC_KEY"):
        monkeypatch.delenv(k, raising=False)
    yield
    sys.modules.pop("security", None)


@pytest.mark.parametrize("unit", UNITS, ids=IDS)
def test_security_installed_and_probes_public(unit, monkeypatch):
    unit_dir, module, prefix, enforce_default, _ = unit
    app = _load(unit_dir, module, monkeypatch, {f"{prefix}_AUTH_ENFORCE": "true"})
    sec = app.state.fleet_security
    assert sec.auth_enforce is True
    assert sec.auth_issuer == "https://auth.korenet.cloud"
    assert sec.auth_audience == "korenet-fleet"
    client = TestClient(app)
    assert client.get("/health").status_code != 401


@pytest.mark.parametrize("unit", UNITS, ids=IDS)
def test_enforce_default(unit, monkeypatch):
    unit_dir, module, _, enforce_default, _ = unit
    app = _load(unit_dir, module, monkeypatch, {})
    assert app.state.fleet_security.auth_enforce is enforce_default


@pytest.mark.parametrize("unit", UNITS, ids=IDS)
def test_enforced_route_fails_closed(unit, monkeypatch):
    unit_dir, module, prefix, _, (method, route) = unit
    env = {f"{prefix}_AUTH_ENFORCE": "true"}
    client = TestClient(_load(unit_dir, module, monkeypatch, env))
    # No token -> 401.
    assert getattr(client, method)(route).json()["error"] == "JWT_MISSING"


@pytest.mark.parametrize("unit", UNITS, ids=IDS)
def test_enforced_without_key_material_is_503(unit, monkeypatch):
    unit_dir, module, prefix, _, (method, route) = unit
    env = {f"{prefix}_AUTH_ENFORCE": "true"}
    client = TestClient(_load(unit_dir, module, monkeypatch, env))
    resp = getattr(client, method)(
        route, headers={"Authorization": f"Bearer {_token()}"}
    )
    assert resp.status_code == 503
    assert resp.json()["error"] == "JWT_KEY_NOT_PROVISIONED"


@pytest.mark.parametrize("unit", UNITS, ids=IDS)
def test_valid_and_invalid_jwt(unit, monkeypatch):
    unit_dir, module, prefix, _, (method, route) = unit
    env = {f"{prefix}_AUTH_ENFORCE": "true", "KORENET_JWT_PUBLIC_KEY": _PUB_PEM}
    client = TestClient(_load(unit_dir, module, monkeypatch, env))
    call = getattr(client, method)
    ok = call(route, headers={"Authorization": f"Bearer {_token()}"})
    assert ok.status_code not in (401, 503)
    for bad in (
        _token(aud="someone-else"),
        _token(iss="https://evil.example"),
        _token(exp=int(time.time()) - 10),
    ):
        resp = call(route, headers={"Authorization": f"Bearer {bad}"})
        assert resp.status_code == 401
        assert resp.json()["error"] == "JWT_INVALID"


def _lick_headers(method: str, path: str, key: str, ts: int | None = None):
    ts = str(ts if ts is not None else int(time.time()))
    nonce = uuid.uuid4().hex
    digest = hmac.new(
        key.encode(), f"{ts}.{nonce}.{method.upper()}.{path}".encode(), hashlib.sha256
    ).digest()
    sig = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return {
        "X-Kore-LICK-Signature": sig,
        "X-Kore-LICK-Timestamp": ts,
        "X-Kore-LICK-Nonce": nonce,
    }


@pytest.mark.parametrize("unit", UNITS, ids=IDS)
def test_presented_invalid_lick_rejected_in_report_only(unit, monkeypatch):
    unit_dir, module, prefix, _, (method, route) = unit
    env = {f"{prefix}_AUTH_ENFORCE": "false", "KORE_LICK_HMAC_KEY": _LICK_KEY}
    client = TestClient(_load(unit_dir, module, monkeypatch, env))
    call = getattr(client, method)
    good = call(route, headers=_lick_headers(method, route, _LICK_KEY))
    assert good.status_code not in (401, 503)
    for headers in (
        _lick_headers(method, route, "wrong-key"),
        _lick_headers(method, route, _LICK_KEY, ts=int(time.time()) - 3600),
    ):
        resp = call(route, headers=headers)
        assert resp.status_code == 401
        assert resp.json()["error"] == "LICK_INVALID"
