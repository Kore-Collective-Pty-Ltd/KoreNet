"""Currency & transfer control surface tests — omega-777 spec."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import currency_controls as c  # noqa: E402
import pytest  # noqa: E402
from flask import Flask  # noqa: E402


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "_STORE_PATH", str(tmp_path / "controls.json"))
    app = Flask(__name__)
    c.register_currency_controls(app)
    return app


def test_spec_matches_release_package(app):
    body = app.test_client().get("/api/wise/portal/currency/spec").get_json()
    assert body["directions"] == ["SEND", "RECEIVE", "HOLD"]
    for ctl in (
        "enabled",
        "sendEnabled",
        "receiveEnabled",
        "holdEnabled",
        "preferredFundingAccount",
        "royalVaultMapping",
        "escrowMapping",
        "minimumAmount",
        "maximumAmount",
        "automaticQuote",
        "automaticRoute",
        "preferredRail",
        "allowedAlternativeRails",
        "failoverPolicy",
    ):
        assert ctl in body["perCurrencyControls"]
    assert body["routingRules"]["silentFallback"] is False
    assert body["routingRules"]["controlledFailoverOnly"] is True
    assert body["routingRules"]["preserveEconomicInstruction"] is True
    assert body["routingRules"]["requireHealthyCertifiedRail"] is True
    assert body["routingRules"]["default"] == "AUTOMATIC"
    for inp in (
        "currencyPair",
        "amount",
        "beneficiary",
        "destinationCountry",
        "destinationAccount",
        "availableBalance",
        "corridor",
        "eligibleRails",
        "railHealth",
        "railCertification",
        "costAndFx",
        "deliveryConstraints",
        "configuredPriority",
    ):
        assert inp in body["routingDecisionInputs"]
    assert "signed snapshot" in body["catalogues"]["transfer"]["cachePolicy"]


def test_default_controls_get(app):
    r = app.test_client().get("/api/wise/portal/currency/controls/GBP")
    assert r.status_code == 200
    body = r.get_json()
    assert body["currency"] == "GBP"
    assert body["controls"]["enabled"] is True
    assert body["controls"]["failoverPolicy"] == "CONTROLLED"
    assert body["override"] == {}


def test_invalid_currency_code(app):
    assert (
        app.test_client().get("/api/wise/portal/currency/controls/XX").status_code
        == 400
    )


def test_stage_override_and_governance_flag(app):
    client = app.test_client()
    r = client.post(
        "/api/wise/portal/currency/controls/GBP",
        json={"sendEnabled": False, "minimumAmount": 1.0},
    )
    assert r.status_code == 202
    body = r.get_json()
    assert body["staged"]["sendEnabled"] is False
    assert body["routingAffecting"] is False
    assert body["evidence"]["receiptHash"].startswith("sha256:")

    # effective controls reflect the staged override
    eff = client.get("/api/wise/portal/currency/controls/GBP").get_json()
    assert eff["controls"]["sendEnabled"] is False
    assert eff["controls"]["minimumAmount"] == 1.0


def test_routing_affecting_controls_flagged(app):
    r = app.test_client().post(
        "/api/wise/portal/currency/controls/EUR",
        json={"preferredRail": "WISE", "failoverPolicy": "MANUAL_ONLY"},
    )
    assert r.status_code == 202
    body = r.get_json()
    assert body["routingAffecting"] is True
    assert body["governanceRequired"] is True


def test_validation_rejects_unknown_and_bad_values(app):
    client = app.test_client()
    r = client.post(
        "/api/wise/portal/currency/controls/GBP", json={"typoControl": True}
    )
    assert r.status_code == 400
    assert "unknown control" in r.get_json()["errors"][0]

    r = client.post(
        "/api/wise/portal/currency/controls/GBP", json={"sendEnabled": "yes"}
    )
    assert r.status_code == 400

    r = client.post(
        "/api/wise/portal/currency/controls/GBP",
        json={"minimumAmount": 10, "maximumAmount": 5},
    )
    assert r.status_code == 400
    assert "minimumAmount exceeds" in r.get_json()["errors"][0]

    r = client.post(
        "/api/wise/portal/currency/controls/GBP", json={"failoverPolicy": "SILENT"}
    )
    assert r.status_code == 400


def test_routing_spec(app):
    body = app.test_client().get("/api/wise/portal/routing/spec").get_json()
    assert body["rules"]["silentFallback"] is False
    assert len(body["decisionInputs"]) == 13


def test_catalogue_unknown_kind(app):
    assert (
        app.test_client().get("/api/wise/portal/currency/catalogue/bogus").status_code
        == 404
    )


def test_catalogue_unavailable_is_honest(app, monkeypatch):
    # unreachable upstream -> UNAVAILABLE, never fabricated data
    monkeypatch.setenv("KORENET_API_URL", "http://127.0.0.1:1")
    monkeypatch.delenv("KORENET_SERVICE_SECRET", raising=False)
    body = (
        app.test_client().get("/api/wise/portal/currency/catalogue/transfer").get_json()
    )
    assert body["state"] == "UNAVAILABLE"
    assert body["provenance"]["sourceHash"] is None
