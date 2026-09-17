"""Vault and financial state changes must leave an audit record."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_HARNESS_PATH = Path(__file__).resolve().parent / "test_crm_beneficiary_api_runtime.py"
_spec = importlib.util.spec_from_file_location("crm_audit_harness", _HARNESS_PATH)
assert _spec is not None and _spec.loader is not None
harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(harness)

CASES = [
    ("/api/vaults/v-1", {"status": "ACTIVE"}, "vault.updated"),
    ("/api/banking/accounts/11111111-1111-4111-8111-111111111111", {"status": "FROZEN"}, "banking.account.updated"),
    ("/api/banking/treasuries/TSY-1", {"status": "SUSPENDED"}, "treasury.updated"),
    ("/api/banking/rails/RAIL-1", {"is_enabled": False}, "rail.updated"),
    ("/api/wallets/22222222-2222-4222-8222-222222222222", {"status": "LOCKED"}, "wallet.updated"),
    ("/api/overdrafts/OD-1", {"status": "SUSPENDED"}, "overdraft.updated"),
]


@pytest.mark.parametrize("route,payload,event", CASES)
def test_state_change_is_audited(monkeypatch, route, payload, event):
    module = harness._load_crm_module(monkeypatch)
    recorded: list[dict] = []
    monkeypatch.setattr(
        module,
        "_crm_audit_log",
        lambda event, actor, data: recorded.append({"event": event, "actor": actor, "data": data}),
    )
    conn = harness.FakeConn()
    client, headers = harness._build_client(module, conn)

    response = client.put(route, json=payload, headers=headers)

    assert response.status_code == 200, response.get_data(as_text=True)
    assert [r["event"] for r in recorded] == [event]
    entry = recorded[0]
    assert entry["actor"], "audit record must name an actor"
    assert entry["data"]["fields"], "audit record must say which columns changed"


@pytest.mark.parametrize("route,payload,event", CASES)
def test_rejected_update_writes_no_audit_record(monkeypatch, route, payload, event):
    """An empty payload changes nothing, so it must not claim an audit event."""
    module = harness._load_crm_module(monkeypatch)
    recorded: list[dict] = []
    monkeypatch.setattr(
        module, "_crm_audit_log", lambda event, actor, data: recorded.append(event)
    )
    conn = harness.FakeConn()
    client, headers = harness._build_client(module, conn)

    response = client.put(route, json={}, headers=headers)

    assert response.status_code >= 400
    assert recorded == []


def test_audit_record_excludes_monetary_values(monkeypatch):
    """Record who changed what, not the amounts."""
    module = harness._load_crm_module(monkeypatch)
    recorded: list[dict] = []
    monkeypatch.setattr(
        module,
        "_crm_audit_log",
        lambda event, actor, data: recorded.append(data),
    )
    conn = harness.FakeConn()
    client, headers = harness._build_client(module, conn)

    client.put(
        "/api/wallets/22222222-2222-4222-8222-222222222222",
        json={"balance": 987654.32, "status": "ACTIVE"},
        headers=headers,
    )

    assert recorded, "no audit record captured"
    assert "987654.32" not in str(recorded[0])
    assert "balance" in recorded[0]["fields"]
