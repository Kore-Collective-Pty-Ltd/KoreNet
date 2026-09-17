"""Financial UPDATE handlers must not zero columns the caller never sent.

`balance`, `total_value`, `approved_limit` and friends were bound through
`float(data.get(col, 0))` in a full-row UPDATE, so any partial payload silently
wrote 0. The vault Lock/Unlock buttons did exactly that (496406dd).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

# Loaded by explicit path: several same-named test modules exist in this repo.
_HARNESS_PATH = Path(__file__).resolve().parent / "test_crm_beneficiary_api_runtime.py"
_spec = importlib.util.spec_from_file_location("crm_financial_harness", _HARNESS_PATH)
assert _spec is not None and _spec.loader is not None
harness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(harness)

# route, a partial payload a UI toggle would realistically send, columns that
# must NOT appear in the resulting statement.
CASES = [
    (
        "/api/banking/accounts/11111111-1111-4111-8111-111111111111",
        {"status": "FROZEN"},
        ["balance", "account_number", "iban", "currency"],
    ),
    (
        "/api/banking/treasuries/TSY-1",
        {"status": "SUSPENDED"},
        ["total_value", "available_balance", "currency"],
    ),
    (
        "/api/banking/rails/RAIL-1",
        {"is_enabled": False},
        ["fee_basis_points", "max_transaction_amount", "supported_currencies"],
    ),
    (
        "/api/wallets/22222222-2222-4222-8222-222222222222",
        {"status": "LOCKED"},
        ["balance", "network", "currency"],
    ),
    (
        "/api/overdrafts/OD-1",
        {"status": "SUSPENDED"},
        ["approved_limit", "utilized_amount", "interest_rate"],
    ),
]


def _put(monkeypatch, route, payload):
    module = harness._load_crm_module(monkeypatch)
    conn = harness.FakeConn()
    client, headers = harness._build_client(module, conn)
    response = client.put(route, json=payload, headers=headers)
    return response, conn


@pytest.mark.parametrize("route,payload,must_not_touch", CASES)
def test_partial_update_leaves_untouched_columns_alone(monkeypatch, route, payload, must_not_touch):
    response, conn = _put(monkeypatch, route, payload)

    assert response.status_code == 200, response.get_data(as_text=True)
    statement, _ = conn.execute_calls[-1]
    for column in must_not_touch:
        assert column not in statement, (
            f"{route} with payload {payload} would overwrite {column}"
        )


@pytest.mark.parametrize("route,payload,_unused", CASES)
def test_empty_payload_is_rejected_rather_than_wiping_the_row(monkeypatch, route, payload, _unused):
    response, conn = _put(monkeypatch, route, {})

    assert response.status_code >= 400
    assert conn.execute_calls == []


def test_full_payload_still_writes_every_supplied_column(monkeypatch):
    payload = {
        "wallet_type": "CUSTODIAL",
        "network": "ETH",
        "currency": "USD",
        "balance": 1250.75,
        "status": "ACTIVE",
        "label": "treasury-ops",
    }
    response, conn = _put(
        monkeypatch, "/api/wallets/22222222-2222-4222-8222-222222222222", payload
    )

    assert response.status_code == 200
    statement, args = conn.execute_calls[-1]
    for column in payload:
        assert f"{column}=$" in statement
    assert 1250.75 in args
