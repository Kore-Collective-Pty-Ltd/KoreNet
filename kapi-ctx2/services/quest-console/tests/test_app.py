import app as quest_app
import pytest
from benjii_eventbus import TOPICS, InMemoryEventBus


@pytest.fixture()
def bus():
    return InMemoryEventBus()


@pytest.fixture()
def client(bus):
    return quest_app.create_app(event_bus=bus).test_client()


def test_spec_endpoint_reports_unverified_and_emits_event(client, bus):
    r = client.get("/api/spec", headers={"X-Correlation-Id": "cor-test-1"})
    assert r.status_code == 200
    body = r.get_json()
    assert body["spec"]["system"]["status"] == "PROPOSED"
    assert body["validation"]["unverifiedCount"] == 11
    assert r.headers["X-Correlation-Id"] == "cor-test-1"
    events = bus.drain(TOPICS["infrastructure_status"])
    assert events and events[-1].correlation_id == "cor-test-1"
    assert events[-1].event_type == "quest.spec.read"


def test_index_served(client):
    r = client.get("/")
    assert r.status_code == 200 and b"Q.U.E.S.T." in r.data


def test_insurance_and_liquidity(client):
    ins = client.get("/api/insurance").get_json()
    assert ins["verificationStatus"] == "UNVERIFIED"
    assert {c["name"] for c in ins["coverage"]} == {
        "transaction_failure",
        "cyber_risk",
        "custodial_breach",
        "regulatory_dispute",
    }
    liq = client.get("/api/liquidity-map").get_json()
    assert liq["depth"]["verificationStatus"] == "UNVERIFIED"
    assert all(r["connection"] == "NOT_CONNECTED" for r in liq["rails"]["traditional"])


def test_convert_requires_rate_source(client, bus):
    r = client.post("/api/convert", json={"amount": "100", "from": "USD", "to": "EUR"})
    assert r.status_code == 422 and r.get_json()["error"] == "NO_RATE_SOURCE"
    assert (
        bus.drain(TOPICS["infrastructure_errors"])[-1].event_type
        == "quest.request.rejected"
    )


def test_convert_manual_rate_is_indicative(client):
    r = client.post(
        "/api/convert",
        json={"amount": "100", "from": "usd", "to": "eur", "manualRate": "0.92"},
    )
    body = r.get_json()
    assert r.status_code == 200
    assert body["result"] == "92.00000000" and body["rateSource"] == "MANUAL_RATE"
    assert "INDICATIVE" in body["label"]


@pytest.mark.parametrize("amount", ["0", "-1", "abc", "1e20", "NaN"])
def test_convert_rejects_bad_amount(client, amount):
    r = client.post(
        "/api/convert",
        json={"amount": amount, "from": "USD", "to": "EUR", "manualRate": "1"},
    )
    assert r.status_code == 422


def test_settlement_slip_is_draft_only(client, bus):
    r = client.post(
        "/api/settlement-slip",
        json={
            "payerName": "A",
            "payeeName": "B",
            "payeeAccount": "123",
            "currency": "zar",
            "amount": "10.50",
            "reference": "INV1",
        },
    )
    s = r.get_json()
    assert r.status_code == 200
    assert s["status"] == "DRAFT_NOT_SUBMITTED"
    assert "NOT A PAYMENT CONFIRMATION" in s["disclaimer"]
    assert s["draftId"].startswith("QDRAFT-") and s["currency"] == "ZAR"
    assert "uetr" not in {k.lower() for k in s}
    assert (
        bus.drain(TOPICS["infrastructure_status"])[-1].event_type
        == "quest.settlement_slip.drafted"
    )


def test_settlement_slip_missing_fields(client):
    r = client.post("/api/settlement-slip", json={"payerName": "A"})
    assert r.status_code == 422 and r.get_json()["error"] == "MISSING_FIELDS"


def test_spec_unavailable_fails_closed(bus, tmp_path):
    c = quest_app.create_app(
        spec_path=tmp_path / "missing.yaml", event_bus=bus
    ).test_client()
    r = c.get("/api/spec")
    assert r.status_code == 503
    assert (
        bus.drain(TOPICS["infrastructure_errors"])[-1].event_type
        == "quest.spec.load_failed"
    )


def test_evidence_endpoint_empty_register(client, bus):
    r = client.get("/api/evidence", headers={"X-Correlation-Id": "cor-ev"})
    body = r.get_json()
    assert r.status_code == 200 and body["ok"] and body["records"] == []
    assert body["requiredApprovals"] == 2
    assert "INTERNAL_LEDGER_ENTRY" not in sum(body["acceptedDocTypes"].values(), [])
    assert bus.drain(TOPICS["infrastructure_status"])[-1].correlation_id == "cor-ev"


def _preview(client, **over):
    payload = {
        "claimKey": "insurance.policy",
        "docType": "POLICY_SCHEDULE",
        "issuer": "Placing Broker Ltd",
        "documentSha256": "a" * 64,
        "documentRef": "dataroom://p",
        "issuedOn": "2026-01-01",
        "submittedBy": "alice",
    }
    payload.update(over)
    return client.post("/api/evidence/preview", json=payload)


def test_evidence_preview_does_not_persist(client, bus):
    r = _preview(client)
    body = r.get_json()
    assert r.status_code == 200 and body["status"] == "PREVIEW_NOT_SAVED"
    assert body["record"]["id"].startswith("EV-") and body["existing"] is None
    assert client.get("/api/evidence").get_json()["records"] == []
    assert client.get("/api/validation").get_json()["unverifiedCount"] == 11


@pytest.mark.parametrize(
    "over, code",
    [
        ({"claimKey": "deployment.NOBODY"}, "UNKNOWN_CLAIM"),
        ({"issuer": "KoreVault"}, "INVALID_EVIDENCE"),
        ({"docType": "INTERNAL_LEDGER_ENTRY"}, "INVALID_EVIDENCE"),
        ({"documentSha256": ""}, "INVALID_EVIDENCE"),
    ],
)
def test_evidence_preview_rejects(client, bus, over, code):
    r = _preview(client, **over)
    assert r.status_code == 422 and r.get_json()["error"] == code
    assert (
        bus.drain(TOPICS["infrastructure_errors"])[-1].event_type
        == "quest.request.rejected"
    )


def test_evidence_register_unavailable_fails_closed(bus, tmp_path):
    c = quest_app.create_app(
        evidence_path=tmp_path / "missing.yaml", event_bus=bus
    ).test_client()
    assert c.get("/api/validation").status_code == 503
    r = c.get("/api/evidence")
    assert r.status_code == 503
    assert r.get_json()["error"] == "EVIDENCE_REGISTER_UNAVAILABLE"
    assert (
        bus.drain(TOPICS["infrastructure_errors"])[-1].event_type
        == "quest.evidence.load_failed"
    )
