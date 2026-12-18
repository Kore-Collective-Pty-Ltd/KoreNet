"""Endpoint tests for the statement and network-ack routes.

These exist because the ingress previously routed only ``/mt910`` and
``/camt054``: an MT940 sent to this service 404'd at the edge. Every new format
must be reachable, HMAC-enforced, and readable back as evidence.
"""

from __future__ import annotations

import hashlib
import hmac
import os

os.environ.setdefault("ICI_WEBHOOK_SECRET", "test-ici-secret")
os.environ.setdefault("ICI_WEBHOOK_AUTH_ENFORCE", "true")

import ici.app as app_module  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from .test_ack_formats import (  # noqa: E402
    MT012_SAMPLE,
    MT019_SAMPLE,
    MT940_SAMPLE,
    PACS002_SAMPLE,
    UETR,
)

client = TestClient(app_module.app)


def _sign(body: bytes, secret: str = "test-ici-secret") -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def _post(path: str, payload: str):
    body = payload.encode()
    return client.post(path, content=body, headers={"X-Kore-Signature": _sign(body)})


def test_every_new_ingest_route_is_reachable_and_hmac_enforced():
    routes = [
        "/api/v1/inward/mt900",
        "/api/v1/inward/mt199",
        "/api/v1/inward/mt299",
        "/api/v1/inward/mt940",
        "/api/v1/inward/mt942",
        "/api/v1/inward/mt950",
        "/api/v1/inward/mt012",
        "/api/v1/inward/mt019",
        "/api/v1/inward/camt029",
        "/api/v1/inward/camt052",
        "/api/v1/inward/camt053",
        "/api/v1/inward/camt056",
        "/api/v1/inward/pacs002",
        "/api/v1/inward/pain002",
    ]
    for route in routes:
        resp = client.post(route, content=b"PROBE")
        assert resp.status_code == 401, f"{route} returned {resp.status_code}"


def test_mt940_ingest_then_statement_evidence_roundtrip():
    resp = _post("/api/v1/inward/mt940", MT940_SAMPLE)
    assert resp.status_code == 201
    body = resp.json()
    assert body["source"] == "MT940"
    assert body["entryCount"] == 3
    assert body["isNew"] is True

    read = client.get(
        "/api/v1/evidence/statements", params={"account": body["account"]}
    )
    assert read.status_code == 200
    stmt = read.json()["statements"][0]
    entry = stmt["entries"][0]
    assert entry["accountOwnerReference"] == "OUR-REF-000481"
    assert entry["accountServicerReference"] == "WF-INW-99001"
    assert entry["amount"] == "250000.00"


def test_mt940_reposting_is_idempotent():
    _post("/api/v1/inward/mt940", MT940_SAMPLE)
    again = _post("/api/v1/inward/mt940", MT940_SAMPLE)
    assert again.status_code == 201
    assert again.json()["isNew"] is False


def test_mt940_malformed_returns_422_not_500():
    resp = _post("/api/v1/inward/mt940", "{1:F01BANKUS33AXXX}{4:\r\n:99:junk\r\n-}")
    assert resp.status_code == 422


def test_mt019_captured_and_readable_as_negative_ack():
    resp = _post("/api/v1/inward/mt019", MT019_SAMPLE)
    assert resp.status_code == 201
    assert resp.json()["delivered"] is False

    read = client.get(
        "/api/v1/evidence/system-ack", params={"reference": "OUR-REF-000481"}
    )
    assert read.status_code == 200
    assert read.json()["delivered"] is False
    assert read.json()["reasonCode"] == "13"


def test_mt012_captured_as_positive_delivery():
    resp = _post("/api/v1/inward/mt012", MT012_SAMPLE)
    assert resp.status_code == 201
    assert resp.json()["delivered"] is True


def test_pacs002_rejection_lands_in_uetr_evidence():
    resp = _post("/api/v1/inward/pacs002", PACS002_SAMPLE)
    assert resp.status_code == 201
    read = client.get("/api/v1/evidence", params={"uetr": UETR})
    assert read.status_code == 200
    assert read.json()["ackStatus"] == "RJCT/AC04"


def test_pacs002_account_servicer_reference_roundtrip():
    payload = PACS002_SAMPLE.replace(
        "</TxInfAndSts>",
        "<AcctSvcrRef>TEST-FNB-INWARD-REF</AcctSvcrRef></TxInfAndSts>",
    )
    response = _post("/api/v1/inward/pacs002", payload)
    assert response.status_code == 201
    assert response.json()["bankReference"] == "TEST-FNB-INWARD-REF"
    read = client.get("/api/v1/evidence", params={"uetr": UETR})
    assert read.json()["bankReference"] == "TEST-FNB-INWARD-REF"
    assert read.json()["evidenceRef"] == "pacs.002:TEST-FNB-INWARD-REF"


def test_statement_evidence_requires_account():
    assert client.get("/api/v1/evidence/statements").status_code == 400


def test_statement_evidence_unknown_account_is_404_not_empty_success():
    resp = client.get("/api/v1/evidence/statements", params={"account": "NO-SUCH-ACCT"})
    assert resp.status_code == 404
    assert resp.json()["found"] is False


def test_system_ack_evidence_requires_reference():
    assert client.get("/api/v1/evidence/system-ack").status_code == 400


CAMT052_SAMPLE = """<Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.052.001.08">
<BkToCstmrAcctRpt><Rpt><Id>TEST-REPORT-052</Id>
<Acct><Id><Othr><Id>TEST-ACCOUNT-052</Id></Othr></Id></Acct>
<Ntry><Amt Ccy="ZAR">1.00</Amt><CdtDbtInd>CRDT</CdtDbtInd>
<AcctSvcrRef>TEST-BANK-REF</AcctSvcrRef></Ntry>
</Rpt></BkToCstmrAcctRpt></Document>"""


def test_camt052_signed_capture_and_duplicate():
    first = _post("/api/v1/inward/camt052", CAMT052_SAMPLE)
    assert first.status_code == 201
    assert first.json()["source"] == "camt.052"
    assert first.json()["entryCount"] == 1
    assert _post("/api/v1/inward/camt052", CAMT052_SAMPLE).json()["isNew"] is False
    read = client.get("/api/v1/evidence/statements", params={"account": "TEST-ACCOUNT-052"})
    assert read.status_code == 200
    assert read.json()["statements"][0]["entries"][0]["amount"] == "1.00"


def test_camt_report_wrong_route_and_multiple_reports_rejected():
    assert _post("/api/v1/inward/camt053", CAMT052_SAMPLE).status_code == 422
    multiple = CAMT052_SAMPLE.replace("</Rpt>", "</Rpt><Rpt><Id>OTHER</Id></Rpt>")
    assert _post("/api/v1/inward/camt052", multiple).status_code == 422


def test_camt052_tampering_rejected():
    body = CAMT052_SAMPLE.encode()
    response = client.post("/api/v1/inward/camt052", content=body + b" ",
                           headers={"X-Kore-Signature": _sign(body)})
    assert response.status_code == 401
