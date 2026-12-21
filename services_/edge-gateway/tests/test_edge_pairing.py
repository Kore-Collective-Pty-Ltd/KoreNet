"""Pairing enforcement tests — edge-gateway.

The gateway keeps its corridor-proxy role unpaired, but treasury-class
traffic without an active treasury-scoped pairing is denied (§21/§27).
"""

import json
import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

_httpx = types.ModuleType("httpx")


class _AsyncClient:
    def __init__(self, *a, **k):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def get(self, *a, **k):
        return types.SimpleNamespace(status_code=200)

    async def request(self, *a, **k):
        return types.SimpleNamespace(status_code=200, content=b"{}", headers={})


_httpx.AsyncClient = _AsyncClient
sys.modules.setdefault("httpx", _httpx)
_uvicorn = types.ModuleType("uvicorn")
_uvicorn.run = lambda *a, **k: None
sys.modules.setdefault("uvicorn", _uvicorn)
_fastapi = types.ModuleType("fastapi")


class _FastAPI:
    def __init__(self, *a, **k):
        pass

    def get(self, *a, **k):
        return lambda fn: fn

    def post(self, *a, **k):
        return lambda fn: fn

    def on_event(self, *a, **k):
        return lambda fn: fn

    def api_route(self, *a, **k):
        return lambda fn: fn


class _Request:
    def __init__(self, headers=None):
        self.headers = headers or {}
        self.query_params = {}

    async def body(self):
        return b""

    method = "GET"


_fastapi.FastAPI = _FastAPI
_fastapi.Request = _Request
sys.modules.setdefault("fastapi", _fastapi)
_responses = types.ModuleType("fastapi.responses")


class _JSONResponse:
    def __init__(self, status_code=200, content=None):
        self.status_code = status_code
        self.content = content if content is not None else {}


class _Response:
    def __init__(self, content=b"", status_code=200, headers=None):
        self.content = content
        self.status_code = status_code


_responses.JSONResponse = _JSONResponse
_responses.Response = _Response
sys.modules.setdefault("fastapi.responses", _responses)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from edge_gateway import app as app_module  # noqa: E402
from edge_gateway import config, pairing  # noqa: E402

# The temporary FastAPI stubs above are only needed while importing the
# service modules. Remove them from sys.modules immediately afterwards so
# other tests in a combined pytest process resolve the real fastapi package.
sys.modules.pop("fastapi", None)
sys.modules.pop("fastapi.responses", None)

FUTURE = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()

MANIFEST = {
    "manifestVersion": "1.0.0",
    "pairingId": "P-FNB-1",
    "bankNodeId": "agent-fnb",
    "edgeNodeId": "edge-fnb",
    "bankTenantId": "tenant-fnb",
    "koreTenantId": "korenet",
    "trustAnchorId": "KORENATION-TRUST-ANCHOR-1",
    "mandateId": "M-1",
    "delegationId": "D-1",
    "pairingCertificate": "thumb-1",
    "allowedOperations": ["payment_receive"],
    "allowedMessageTypes": [],
    "allowedLedgerScopes": [],
    "allowedSettlementScopes": [],
    "allowedCommunicationScopes": ["ops"],
    "jurisdiction": "ZA",
    "issuedAt": "2025-01-01T00:00:00+00:00",
    "expiresAt": FUTURE,
}


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    monkeypatch.delenv("KORENET_PAIRING_MANIFEST", raising=False)
    app_module._pairing_guard = None
    yield


def _manifest(tmp_path, **overrides):
    doc = dict(MANIFEST)
    doc.update(overrides)
    path = tmp_path / "pairing.json"
    path.write_text(json.dumps(doc))
    return str(path)


def test_treasury_class_denied_without_pairing():
    g = pairing.PairingGuard.from_environment()
    d = g.check("edge-fnb", message_class="SETTLEMENT")
    assert d.allowed is False


def test_ops_class_passes_unpaired():
    g = pairing.PairingGuard.from_environment()
    d = g.check("edge-fnb", message_class="OPS")
    assert d.allowed is True and d.trusted is False


def test_treasury_scope_required(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_PAIRING_MANIFEST", _manifest(tmp_path))
    g = pairing.PairingGuard.from_environment()
    assert g.state == "active"
    d = g.check("edge-fnb", message_class="PAYMENT")
    assert d.allowed is False


def test_treasury_scope_grants(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "KORENET_PAIRING_MANIFEST",
        _manifest(tmp_path, allowedCommunicationScopes=["ops", "treasury"]),
    )
    g = pairing.PairingGuard.from_environment()
    d = g.check("edge-fnb", message_class="PAYMENT")
    assert d.allowed and d.trusted


def test_proxy_denies_treasury_without_pairing():
    import asyncio

    cfg = config.EdgeConfig(
        edge_node_id="edge-fnb", region="za", bank_slug="fnb", bank_key="FNB",
        bank_bic="", bank_name="", upstream_url="https://up.example",
        upstream_ca_bundle=None, proxy_verify_tls=True,
        proxy_timeout_seconds=15, ingestor_url="http://ici",
        webhook_secret_present=False, poll_seconds=300,
        sftp=config._sftp_config("FNB"),
    )
    app_module._config = cfg
    resp = asyncio.new_event_loop().run_until_complete(
        app_module.proxy("treasury/payment", _Request(headers={"X-KoreNet-Message-Class": "PAYMENT"}))
    )
    assert resp.status_code == 403
    assert resp.content["error"] == "PAIRING_DENIED"


def test_status_reports_pairing_state():
    body = app_module.status()
    assert "pairing" in body and "state" in body["pairing"]


def test_revoked_pairing_denies_trusted_claims(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "KORENET_PAIRING_MANIFEST", _manifest(tmp_path, revocationState="Revoked")
    )
    g = pairing.PairingGuard.from_environment()
    assert g.state == "revoked"
    d = g.check("agent-fnb" if "bank-agent" in str(__file__) else "edge-fnb", operation="PAYMENT_INSTRUCTION")
    assert d.allowed is True and d.trusted is False
    assert g.provenance()["issuance"] == "INTERNAL_OBSERVATION"
    t = g.check("agent-fnb" if "bank-agent" in str(__file__) else "edge-fnb", message_class="PAYMENT")
    assert t.allowed is False
