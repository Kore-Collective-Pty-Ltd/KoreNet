"""KoreBank — HTTP integration tests (FastAPI TestClient).

Proves the ledger + propose-only payments hub wire together end-to-end and that
a payment can NEVER progress past PROPOSED via the API (no execution path).

Run:
    cd services/korebank-ledger
    PYTHONPATH="$PWD" pytest test_api.py -v
"""

from __future__ import annotations

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))

os.environ.setdefault(
    "KORELEDGER_DATA_DIR", tempfile.mkdtemp(prefix="koreledger-test-")
)

from unittest.mock import patch

from fastapi.testclient import TestClient  # noqa: E402
from store import EventPublisher, EventStore

with (
    patch("store.EventStore", side_effect=lambda: EventStore(memory=True)),
    patch("store.EventPublisher", side_effect=lambda: EventPublisher(local=True)),
):
    from app import app

client = TestClient(app)


def test_health_ready():
    assert client.get("/healthz").json()["status"] == "ok"
    r = client.get("/readyz").json()
    assert r["executionMode"] == "propose-only"


def test_ledger_double_entry_over_http():
    lid = "ledger-http-1"
    for aid, atype in [("cash", "asset"), ("equity", "equity")]:
        r = client.post(
            "/api/v1/ledgers/accounts",
            json={
                "ledger_id": lid,
                "account_id": aid,
                "account_type": atype,
                "currency": "USD",
            },
        )
        assert r.status_code == 200, r.text
    r = client.post(
        "/api/v1/ledgers/journals",
        json={
            "ledger_id": lid,
            "journal_id": "j1",
            "currency": "USD",
            "narrative": "capital",
            "legs": [
                {"account_id": "cash", "direction": "debit", "amount": "1000.00"},
                {"account_id": "equity", "direction": "credit", "amount": "1000.00"},
            ],
        },
    )
    assert r.status_code == 200, r.text
    bal = client.get(f"/api/v1/ledgers/{lid}/accounts/cash/balance").json()
    assert bal["balance"]["amount"] == "1000.00"

    # unbalanced journal rejected
    r = client.post(
        "/api/v1/ledgers/journals",
        json={
            "ledger_id": lid,
            "currency": "USD",
            "narrative": "bad",
            "legs": [
                {"account_id": "cash", "direction": "debit", "amount": "10.00"},
                {"account_id": "equity", "direction": "credit", "amount": "9.00"},
            ],
        },
    )
    assert r.status_code == 400


def test_payment_propose_only_over_http():
    r = client.post(
        "/api/v1/payments",
        json={
            "amount": "2500.00",
            "currency": "EUR",
            "debtor_iban": "DE89370400440532013000",
            "debtor_agent_bic": "DEUTDEFF",
            "creditor_name": "Bob",
            "creditor_iban": "GB82WEST12345698765432",
            "creditor_agent_bic": "NWBKGB2L",
            "remittance_info": "salary",
        },
    )
    assert r.status_code == 200, r.text
    pid = r.json()["payment"]["aggregateId"]
    assert r.json()["payment"]["state"] == "draft"

    assert (
        client.post(f"/api/v1/payments/{pid}/validate").json()["payment"]["state"]
        == "validated"
    )

    r = client.post(f"/api/v1/payments/{pid}/propose")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["payment"]["state"] == "proposed"
    assert body["executionMode"] == "propose-only"
    assert body["gatedExecution"]["confirmationPhrase"].startswith(
        "CONFIRM RUNBOOK EXECUTION:"
    )

    # pacs.008 is produced (untransmitted) and is valid ISO20022 XML
    xml = client.get(f"/api/v1/payments/{pid}/pacs008").text
    assert "urn:iso:std:iso:20022:tech:xsd:pacs.008" in xml
    assert 'Ccy="EUR"' in xml

    # there is NO execute endpoint — proposing again fails (already terminal)
    assert client.post(f"/api/v1/payments/{pid}/propose").status_code == 400

    # audit trail is the full event stream ending at proposed
    trail = client.get(f"/api/v1/payments/{pid}/audit").json()["events"]
    types = [e["eventType"] for e in trail]
    assert types == [
        "korenet.banking.payment_drafted.v1",
        "korenet.banking.payment_validated.v1",
        "korenet.banking.payment_proposed.v1",
    ]


def test_iso20022_utilities():
    assert (
        client.post(
            "/api/v1/iso20022/validate-iban", json={"iban": "GB82WEST12345698765432"}
        ).json()["valid"]
        is True
    )
    assert (
        client.post("/api/v1/iso20022/validate-bic", json={"bic": "DEUTDEFF"}).json()[
            "valid"
        ]
        is True
    )
    import uuid

    assert uuid.UUID(client.get("/api/v1/iso20022/uetr").json()["uetr"]).version == 4
