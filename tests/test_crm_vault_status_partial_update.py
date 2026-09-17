"""The vault Lock/Unlock buttons send status alone; that must not blank the row."""

from __future__ import annotations

import importlib.util
from pathlib import Path

# Loaded by explicit path: the repo has several same-named test modules and the
# harness must not be resolved by import shadowing.
_HARNESS_PATH = Path(__file__).resolve().parent / "test_crm_beneficiary_api_runtime.py"
_spec = importlib.util.spec_from_file_location("crm_vault_runtime_harness", _HARNESS_PATH)
assert _spec is not None and _spec.loader is not None
harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(harness)


def _put_vault(monkeypatch, payload):
    module = harness._load_crm_module(monkeypatch)
    conn = harness.FakeConn()
    client, headers = harness._build_client(module, conn)
    response = client.put("/api/vaults/vault-1", json=payload, headers=headers)
    return response, conn


def test_status_only_update_leaves_balance_and_identity_untouched(monkeypatch):
    response, conn = _put_vault(monkeypatch, {"status": "ACTIVE"})

    assert response.status_code == 200
    statement, args = conn.execute_calls[-1]
    assert "status=" in statement
    for preserved in ("balance", "name", "currency", "paired_vault_id", "is_tokenised"):
        assert preserved not in statement, f"status-only unlock would overwrite {preserved}"
    assert args == ("ACTIVE", "vault-1")


def test_full_edit_still_writes_every_supplied_column(monkeypatch):
    response, conn = _put_vault(
        monkeypatch,
        {
            "name": "ZAR Sovereign Vault",
            "currency": "ZAR",
            "balance": 125.5,
            "status": "LOCKED",
            "paired_vault_id": None,
            "is_tokenised": True,
        },
    )

    assert response.status_code == 200
    statement, args = conn.execute_calls[-1]
    for column in ("name", "currency", "balance", "status", "paired_vault_id", "is_tokenised"):
        assert f"{column}=$" in statement
    assert args == ("ZAR Sovereign Vault", "ZAR", 125.5, "LOCKED", None, True, "vault-1")


def test_empty_payload_is_rejected_rather_than_wiping_the_row(monkeypatch):
    response, conn = _put_vault(monkeypatch, {})

    assert response.status_code == 400
    assert conn.execute_calls == []
