"""Pairing enforcement tests — bank-agent-node.

Pins the fail-closed contract: a claimed pairing that isn't this node's is
denied, treasury traffic without treasury scope is denied, unpaired evidence is
stamped trusted=false but still flows as internal observation.
"""

import asyncio
import json
import os
import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

# Same stub strategy as test_bank_agent.py — exercise logic without FastAPI.
_httpx = types.ModuleType("httpx")
_httpx.post = lambda *a, **k: types.SimpleNamespace(status_code=200, text="{}")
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
    def __init__(self, body: bytes, headers=None):
        self._body = body
        self.headers = headers or {}

    async def body(self):
        return self._body


_fastapi.FastAPI = _FastAPI
_fastapi.Header = lambda default=None, **k: default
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

from bank_agent import app as app_module  # noqa: E402
from bank_agent import config, pairing  # noqa: E402

# The temporary FastAPI stubs above are only needed while importing the
# service modules. Remove them from sys.modules immediately afterwards so
# other tests in a combined pytest process resolve the real fastapi package.
sys.modules.pop("fastapi", None)
sys.modules.pop("fastapi.responses", None)

FUTURE = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
PAST = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()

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
    # Canonical pairing vocabulary — matches config/usettl/pairing-manifests/*.json
    # and the guarded op names in bank_agent/app.py (PAYMENT_INSTRUCTION,
    # LEDGER_SYNC). The old snake_case names (payment_receive,
    # ledger_observation) are not grantable operations.
    "allowedOperations": ["PAYMENT_INSTRUCTION", "LEDGER_SYNC", "RECONCILIATION"],
    "allowedMessageTypes": [],
    "allowedLedgerScopes": ["settlement", "reconciliation", "nostro", "vostro"],
    "allowedSettlementScopes": [],
    "allowedCommunicationScopes": ["ops", "send", "receive"],
    "jurisdiction": "ZA",
    "issuedAt": "2025-01-01T00:00:00+00:00",
    "expiresAt": FUTURE,
}


def _manifest(tmp_path, **overrides):
    doc = dict(MANIFEST)
    doc.update(overrides)
    path = tmp_path / "pairing.json"
    path.write_text(json.dumps(doc))
    return str(path)


def _cfg():
    return config.NodeConfig(
        bank_key="FNB",
        bank_slug="fnb",
        bank_bic="",
        bank_name="",
        node_id="agent-fnb",
        ingestor_url="http://ici",
        webhook_secret_present=True,
        sb_connection_present=False,
        sb_topic="t",
        sb_subscription="s",
        universal_settlement_url="",
    )


def _run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    monkeypatch.delenv("KORENET_PAIRING_MANIFEST", raising=False)
    monkeypatch.delenv("ICI_WEBHOOK_SECRET", raising=False)
    app_module._config = _cfg()
    app_module._pairing_guard = None
    yield


def test_unconfigured_guard_is_untrusted_but_observation_flows():
    g = pairing.PairingGuard.from_environment()
    assert g.state == "unconfigured"
    d = g.check("agent-fnb", operation="PAYMENT_INSTRUCTION")
    assert d.allowed is True and d.trusted is False
    assert g.provenance()["trusted"] is False


def test_unpaired_treasury_traffic_denied():
    g = pairing.PairingGuard.from_environment()
    d = g.check("agent-fnb", message_class="TREASURY")
    assert d.allowed is False
    assert "NO_ACTIVE_PAIRING" in d.reason


def test_active_pairing_grants_allowed_operation(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_PAIRING_MANIFEST", _manifest(tmp_path))
    g = pairing.PairingGuard.from_environment()
    assert g.state == "active"
    d = g.check("agent-fnb", operation="PAYMENT_INSTRUCTION")
    assert d.allowed and d.trusted
    p = g.provenance()
    assert p["pairingId"] == "P-FNB-1" and p["delegationId"] == "D-1"
    assert p["manifestVersion"] == "1.0.0"


def test_wrong_node_denied(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_PAIRING_MANIFEST", _manifest(tmp_path))
    g = pairing.PairingGuard.from_environment()
    d = g.check("agent-absa", operation="PAYMENT_INSTRUCTION")
    assert d.allowed is False and "not a party" in d.reason


def test_claimed_pairing_mismatch_denied(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_PAIRING_MANIFEST", _manifest(tmp_path))
    g = pairing.PairingGuard.from_environment()
    d = g.check(
        "agent-fnb", claimed_pairing_id="P-OTHER", operation="PAYMENT_INSTRUCTION"
    )
    assert d.allowed is False


def test_operation_outside_allowed_set_denied(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_PAIRING_MANIFEST", _manifest(tmp_path))
    g = pairing.PairingGuard.from_environment()
    d = g.check("agent-fnb", operation="settlement_request")
    assert d.allowed is False


def test_treasury_class_without_scope_denied(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_PAIRING_MANIFEST", _manifest(tmp_path))
    g = pairing.PairingGuard.from_environment()
    d = g.check("agent-fnb", message_class="PAYMENT")
    assert d.allowed is False and "treasury" in d.reason


def test_expired_pairing_denies_trusted_claims(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_PAIRING_MANIFEST", _manifest(tmp_path, expiresAt=PAST))
    g = pairing.PairingGuard.from_environment()
    assert g.state == "expired"
    d = g.check("agent-fnb", operation="PAYMENT_INSTRUCTION")
    assert d.allowed is True and d.trusted is False


def test_invalid_manifest_fails_closed(tmp_path, monkeypatch):
    path = tmp_path / "pairing.json"
    path.write_text("{not json")
    monkeypatch.setenv("KORENET_PAIRING_MANIFEST", str(path))
    g = pairing.PairingGuard.from_environment()
    assert g.state == "invalid"
    d = g.check("agent-fnb", message_class="TREASURY")
    assert d.allowed is False


def test_receive_event_denies_foreign_pairing_claim(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_PAIRING_MANIFEST", _manifest(tmp_path))
    req = _Request(b'{"x":1}', headers={"X-KoreNet-Pairing-Id": "P-FOREIGN"})
    resp = _run(app_module.receive_event(req, None))
    assert resp.status_code == 403
    assert resp.content["error"] == "PAIRING_DENIED"


def test_receive_event_stamps_provenance(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_PAIRING_MANIFEST", _manifest(tmp_path))
    captured = {}

    def fake_post(url, event, bank_key, node_id):
        captured["event"] = event
        return {"httpStatus": 200, "correlationId": "c", "ingestorResponse": "{}"}

    monkeypatch.setattr(app_module, "post_statement", fake_post)
    req = _Request(
        b'{"canonical":{"amount":"1.00","currency":"ZAR"}}',
        headers={"X-KoreNet-Pairing-Id": "P-FNB-1"},
    )
    resp = _run(app_module.receive_event(req, None))
    assert resp.status_code == 200
    assert captured["event"]["pairing"]["trusted"] is True
    assert captured["event"]["pairing"]["pairingId"] == "P-FNB-1"


def test_status_reports_pairing(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_PAIRING_MANIFEST", _manifest(tmp_path))
    body = app_module.status()
    assert body["pairing"]["state"] == "active"
    assert body["pairing"]["pairingId"] == "P-FNB-1"


def test_revoked_pairing_denies_trusted_claims(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "KORENET_PAIRING_MANIFEST", _manifest(tmp_path, revocationState="Revoked")
    )
    g = pairing.PairingGuard.from_environment()
    assert g.state == "revoked"
    d = g.check(
        "agent-fnb" if "bank-agent" in str(__file__) else "edge-fnb",
        operation="PAYMENT_INSTRUCTION",
    )
    assert d.allowed is True and d.trusted is False
    assert g.provenance()["issuance"] == "INTERNAL_OBSERVATION"
    t = g.check(
        "agent-fnb" if "bank-agent" in str(__file__) else "edge-fnb",
        message_class="PAYMENT",
    )
    assert t.allowed is False
