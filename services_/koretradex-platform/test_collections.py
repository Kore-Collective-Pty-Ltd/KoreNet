"""KoreTradeX — read-only collection endpoints (list) integration tests.

Verifies GET /api/v1/{letters-of-credit,invoices,counterparties} return the
current snapshot of every aggregate of that kind, classified by genesis event
type, with strict cross-type isolation. Read-only: these endpoints never mutate
state or propose/execute value movement.

Run:
    cd services/koretradex-platform
    PYTHONPATH="$PWD" pytest test_collections.py -v
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
os.environ["KORENET_JWT_SECRET"] = "koretradex-unit-test-secret"

import jwt  # noqa: E402
from app import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(app)
now = datetime.now(timezone.utc)
client.headers.update(
    {
        "Authorization": "Bearer "
        + jwt.encode(
            {
                "sub": "collection-operator",
                "roles": ["trading_operator"],
                "iss": "korenet-admin-portal",
                "aud": "korenet-admin",
                "iat": now,
                "exp": now + timedelta(minutes=10),
            },
            os.environ["KORENET_JWT_SECRET"],
            algorithm="HS256",
        )
    }
)


def _make_lc() -> str:
    r = client.post(
        "/api/v1/letters-of-credit",
        json={
            "applicant": "Importer Co",
            "beneficiary": "Exporter Ltd",
            "issuing_bank": "KoreBank",
            "amount": {"amount": "5000.00", "currency": "USD"},
            "expiry_date": "2026-12-31",
            "latest_shipment_date": "2026-12-10",
            "required_documents": ["Commercial Invoice"],
        },
    )
    assert r.status_code == 200, r.text
    return r.json()["letterOfCredit"]["aggregateId"]


def _make_invoice() -> str:
    r = client.post(
        "/api/v1/invoices",
        json={
            "seller": "Seller Ltd",
            "debtor": "Debtor Co",
            "face_amount": {"amount": "7500.00", "currency": "EUR"},
            "issue_date": "2026-01-01",
            "due_date": "2026-06-30",
        },
    )
    assert r.status_code == 200, r.text
    return r.json()["invoice"]["aggregateId"]


def _make_counterparty() -> str:
    r = client.post(
        "/api/v1/counterparties",
        json={"name": "Acme Trading", "country": "ZA", "kore_id": "KORE-CP-TEST"},
    )
    assert r.status_code == 200, r.text
    return r.json()["counterparty"]["aggregateId"]


def test_collections_list_each_kind_with_isolation():
    lc_id = _make_lc()
    inv_id = _make_invoice()
    cp_id = _make_counterparty()

    lcs = client.get("/api/v1/letters-of-credit")
    assert lcs.status_code == 200, lcs.text
    lc_body = lcs.json()
    lc_ids = {i["aggregateId"] for i in lc_body["items"]}
    assert lc_body["count"] == len(lc_body["items"])
    assert lc_id in lc_ids
    assert inv_id not in lc_ids and cp_id not in lc_ids  # cross-type isolation

    invs = client.get("/api/v1/invoices")
    assert invs.status_code == 200, invs.text
    inv_body = invs.json()
    inv_ids = {i["aggregateId"] for i in inv_body["items"]}
    assert inv_body["count"] == len(inv_body["items"])
    assert inv_id in inv_ids
    assert lc_id not in inv_ids and cp_id not in inv_ids

    cps = client.get("/api/v1/counterparties")
    assert cps.status_code == 200, cps.text
    cp_body = cps.json()
    cp_ids = {i["aggregateId"] for i in cp_body["items"]}
    assert cp_body["count"] == len(cp_body["items"])
    assert cp_id in cp_ids
    assert lc_id not in cp_ids and inv_id not in cp_ids


def test_collections_are_read_only_snapshots():
    """Listing must not create/mutate aggregates: count is stable across repeat GETs."""
    _make_lc()
    first = client.get("/api/v1/letters-of-credit").json()["count"]
    for _ in range(3):
        client.get("/api/v1/letters-of-credit")
    second = client.get("/api/v1/letters-of-credit").json()["count"]
    assert first == second
