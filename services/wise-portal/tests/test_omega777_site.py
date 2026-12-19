"""Omega-777 site shell tests — verifies the rendered surface and the
site-config endpoint match the release-package contract exactly."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import omega777_site as s  # noqa: E402
import currency_controls as cc  # noqa: E402
from flask import Flask  # noqa: E402

EXPECTED_SIMPLE = ["SEND", "TRACK", "FIX", "MORE"]
EXPECTED_ADMIN = {
    "send": [
        "New Transfer",
        "Beneficiaries",
        "Quote / FX",
        "Review & Send",
        "Track / Receipts",
    ],
    "sendControls": [
        "Auto Validate",
        "Beneficiary Validate",
        "Live Quote",
        "Auto Route",
        "Reserve Funds",
        "Escrow When Required",
        "Auto Reconcile",
        "Evidence Capture LOCKED",
    ],
    "paymentRails": [
        "Wise",
        "ISO 20022",
        "SWIFT / CBPR+",
        "ACH",
        "Fedwire",
        "EFT",
        "RTGS",
        "USETTLE",
        "DLT Bridge",
        "Book Transfer",
    ],
    "currencies": ["All", "Transfer", "Balance", "Send", "Receive", "Hold"],
    "funding": [
        "Balances / Accounts",
        "Funding Sources",
        "Royal Vaults",
        "Escrow",
        "Reservations",
    ],
    "repair": [
        "Diagnose",
        "Repair Cases",
        "Webhook Recovery",
        "Safe Retry",
        "State Resync",
        "Route Recovery",
        "Reservation Recovery",
        "Ledger Check",
        "Reconciliation",
        "Exceptions",
        "Quarantine",
    ],
    "monitor": [
        "Live Transfers",
        "Wise",
        "Orchestrator",
        "Vault",
        "Escrow",
        "USETTLE",
        "EventBus",
        "KoreLedger",
        "Reconciliation",
        "Alerts",
    ],
    "certification": [
        "WISE-T01-T13",
        "CAP-001-CAP-077",
        "Evidence",
        "Retests",
        "Build / Version",
    ],
    "omega777": [
        "Tier Command",
        "Capability Catalogue",
        "Capability Drilldown",
        "Apex Elite Control",
        "Evidence & Blockers",
    ],
}


def _app():
    app = Flask(__name__)
    s.register_omega777_site(app)
    cc.register_currency_controls(app)
    return app


def test_site_config_matches_release_package():
    cfg = s.site_config()
    assert cfg["simpleMode"] == EXPECTED_SIMPLE
    assert cfg["adminMode"] == EXPECTED_ADMIN
    assert cfg["responsive"]["desktop"].startswith("persistent")
    assert "collapsible" in cfg["responsive"]["tablet"]
    assert "drawer" in cfg["responsive"]["mobile"]
    assert cfg["releaseId"] == "wise-omega-777-prod"
    assert cfg["version"] == "7.7.7"


def test_repair_engine_taxonomy():
    re_ = s.REPAIR_ENGINE
    assert re_["classes"] == {
        "AR-1": "AUTO_SAFE",
        "AR-2": "AUTO_CONDITIONAL",
        "AR-3": "HUMAN_REQUIRED",
        "AR-4": "PROHIBITED",
    }
    assert re_["lifecycle"] == [
        "DETECT",
        "DIAGNOSE",
        "CLASSIFY",
        "REPAIR",
        "VERIFY",
        "RETEST",
        "EVIDENCE",
        "PASS_ELIGIBLE",
    ]
    assert re_["repairDoesNotEqualPass"] is True
    for banned in (
        "fabricate finality",
        "force reconciliation to zero",
        "manufacture ledger entries",
        "disable audit/idempotency",
        "change amount or currency automatically",
        "bypass authorization or screening",
    ):
        assert banned in re_["prohibited"]


def test_locked_integrity():
    li = s.LOCKED_PRODUCTION_INTEGRITY
    for k in (
        "evidenceCapture",
        "idempotencyProtection",
        "duplicatePaymentProtection",
        "externalFinalityVerification",
        "ledgerVerification",
        "zeroVarianceReconciliation",
        "auditTrail",
    ):
        assert li[k] is True
    assert li["manualOverrideAllowed"] is False
    assert "reconciliationVariance == 0.00" in li["finalityRule"]


def test_site_config_endpoint():
    client = _app().test_client()
    r = client.get("/api/wise/portal/site-config")
    assert r.status_code == 200
    body = r.get_json()
    assert body["simpleMode"] == EXPECTED_SIMPLE
    assert "correlationId" in body


def test_repair_spec_endpoint():
    client = _app().test_client()
    r = client.get("/api/wise/portal/repair/spec")
    assert r.status_code == 200
    body = r.get_json()
    assert body["repairEngine"]["classes"]["AR-4"] == "PROHIBITED"
    assert "never executes repairs" in body["executionPath"]


def test_render_shell_contains_contract():
    html = s.render_shell()
    assert "KORENET WISE" in html
    cfg = json.loads(html.split("const CFG = ")[1].split(";")[0])
    assert cfg["simpleMode"] == EXPECTED_SIMPLE
    assert cfg["adminMode"] == EXPECTED_ADMIN
    assert "omega-777" in html
    assert "/api/wise/portal/transfer/preflight" in html
    assert "/api/wise/portal/repair/classify" in html
    assert "/api/apex-elite/tracking/uetr/" in html
    assert "/api/apex-elite/bank-rails" in html
    assert "/api/apex-elite/reconciliation" in html
    assert "/api/apex-elite/audit-trail" in html
    # no unresolved placeholders
    assert "__SITE_CONFIG__" not in html
    assert "{{ version }}" not in html


def test_omega777_capabilities_endpoint_returns_certification_evidence():
    client = _app().test_client()
    r = client.get("/api/wise/portal/omega777/capabilities")
    assert r.status_code == 200
    body = r.get_json()
    assert body["artifact"]["state"] == "LOADED"
    assert body["count"] == body["summary"]["repositoryCatalogue"]
    assert body["count"] >= 91
    assert body["computedSummary"]["omega777Tier"]["total"] == body["count"]
    assert body["blockers"]
    names = {row["name"]: row for row in body["namedCapabilities"]}
    for name in (
        "OmegaInfinity",
        "OmegaOmega",
        "OmegaUltra",
        "OmegaPrime",
        "OmegaFull",
        "OmegaFinal",
        "OmegaCelestial",
        "OmegaTranscendental",
        "Omega777",
        "OmegaSovereign",
        "OmegaAssurance",
        "OmegaEternal",
        "OmegaSupreme",
        "OmegaQuantum",
    ):
        assert names[name]["present"] is True
        assert names[name]["capabilityIds"]
    assert not [row["name"] for row in body["namedCapabilities"] if not row["present"]]

    tiers = client.get("/api/wise/portal/omega777/tiers")
    assert tiers.status_code == 200
    tier_body = tiers.get_json()
    assert tier_body["blockers"]
    assert tier_body["integration"]
    assert tier_body["computedSummary"]["omega777Tier"]["total"] >= 91


def test_omega777_capabilities_filter_is_real():
    client = _app().test_client()
    r = client.get("/api/wise/portal/omega777/capabilities?q=OmegaSupreme")
    assert r.status_code == 200
    body = r.get_json()
    assert body["count"] == 1
    assert body["capabilities"][0]["name"] == "OmegaSupreme"
    r = client.get("/api/wise/portal/omega777/capabilities?liveState=NotDeployed")
    assert r.status_code == 200
    assert r.get_json()["count"] == body["summary"]["byLiveState"]["NotDeployed"]


def test_omega777_capability_detail_drills_into_evidence():
    client = _app().test_client()
    r = client.get("/api/wise/portal/omega777/capabilities/OMEGA-A31")
    assert r.status_code == 200
    body = r.get_json()
    assert body["capability"]["name"] == "OmegaSupreme"
    assert body["capability"]["certification"] == "NOT_CERTIFIED"
    assert body["evidenceBoundary"]
    assert any("deployed" in b["requirement"] for b in body["blockers"])
    assert "artifact" in body and body["artifact"]["sha256"].startswith("sha256:")


def test_omega777_unknown_capability_is_explicit_404():
    client = _app().test_client()
    r = client.get("/api/wise/portal/omega777/capabilities/OMEGA-NOPE")
    assert r.status_code == 404
    assert "not present" in r.get_json()["error"]


def test_omega777_evidence_reload_returns_receipt():
    client = _app().test_client()
    r = client.post("/api/wise/portal/omega777/evidence/reload", json={})
    assert r.status_code == 200
    body = r.get_json()
    assert body["reloaded"] is True
    assert body["artifact"]["state"] == "LOADED"
    assert body["evidence"]["receiptHash"].startswith("sha256:")
    assert body["evidence"]["action"] == "reload-omega777-certification-artifact"


def test_transfer_preflight_validates_without_execution():
    client = _app().test_client()
    r = client.post(
        "/api/wise/portal/transfer/preflight",
        json={
            "currency": "ZAR",
            "amount": 125.50,
            "rail": "Wise",
            "beneficiaryReference": "beneficiary-test-001",
        },
    )
    assert r.status_code == 200
    body = r.get_json()
    assert body["inputValid"] is True
    assert body["controlValid"] is True
    assert body["executionEligible"] is False
    assert body["railVerification"] == "UNVERIFIED"
    assert body["evidence"]["receiptHash"].startswith("sha256:")

    bad = client.post(
        "/api/wise/portal/transfer/preflight",
        json={"currency": "ZAR", "amount": -1, "rail": "Wise", "beneficiaryReference": "x"},
    )
    assert bad.status_code == 400
    assert bad.get_json()["inputValid"] is False


def test_currency_controls_stage_validation_and_preflight_effect(monkeypatch, tmp_path):
    monkeypatch.setattr(cc, "_STORE_PATH", str(tmp_path / "controls.json"))
    client = _app().test_client()

    empty = client.post("/api/wise/portal/currency/controls/ZZZ", json={})
    assert empty.status_code == 400
    assert "at least one control" in empty.get_json()["errors"][0]

    invalid = client.post(
        "/api/wise/portal/currency/controls/ZZZ",
        json={"minimumAmount": 100, "maximumAmount": 10},
    )
    assert invalid.status_code == 400
    assert "minimumAmount exceeds maximumAmount" in invalid.get_json()["errors"]

    staged = client.post(
        "/api/wise/portal/currency/controls/ZZZ",
        json={"enabled": False, "preferredRail": "Wise", "failoverPolicy": "CONTROLLED"},
    )
    assert staged.status_code == 202
    body = staged.get_json()
    assert body["routingAffecting"] is True
    assert body["governanceRequired"] is True
    assert body["evidence"]["receiptHash"].startswith("sha256:")

    effective = client.get("/api/wise/portal/currency/controls/ZZZ")
    assert effective.status_code == 200
    controls = effective.get_json()["controls"]
    assert controls["enabled"] is False
    assert controls["preferredRail"] == "Wise"
    assert "_stagedAt" not in controls
    assert "_correlationId" not in effective.get_json()["override"]

    preflight = client.post(
        "/api/wise/portal/transfer/preflight",
        json={"currency": "ZZZ", "amount": 10, "rail": "Wise", "beneficiaryReference": "x"},
    )
    assert preflight.status_code == 200
    result = preflight.get_json()
    assert result["controlValid"] is False
    assert "currency disabled" in result["controlViolations"]
    assert result["overrideApplied"] is True
    assert result["executionEligible"] is False


def test_repair_classification_is_real_and_non_executing():
    client = _app().test_client()
    auto = client.post(
        "/api/wise/portal/repair/classify",
        json={"action": "replay idempotent EventBus event"},
    )
    assert auto.status_code == 200
    body = auto.get_json()
    assert body["classification"] == "AR-1"
    assert body["classificationLabel"] == "AUTO_SAFE"
    assert body["executionAllowed"] is False
    assert body["evidence"]["receiptHash"].startswith("sha256:")

    prohibited = client.post(
        "/api/wise/portal/repair/classify",
        json={"action": "please fabricate finality for this transfer"},
    )
    assert prohibited.status_code == 200
    assert prohibited.get_json()["classification"] == "AR-4"
    assert prohibited.get_json()["requiredNextState"] == "HUMAN_REVIEW"

    invalid = client.post("/api/wise/portal/repair/classify", json={"action": ""})
    assert invalid.status_code == 400
    assert invalid.get_json()["valid"] is False


def test_routing_spec_and_catalogue_error_paths_are_explicit():
    client = _app().test_client()
    spec = client.get("/api/wise/portal/routing/spec")
    assert spec.status_code == 200
    assert spec.get_json()["rules"]["silentFallback"] is False

    missing = client.get("/api/wise/portal/currency/catalogue/not-a-kind")
    assert missing.status_code == 404
    assert "kind must be" in missing.get_json()["error"]


def test_register_idempotent():
    app = _app()
    s.register_omega777_site(app)  # second call must not raise/duplicate
    assert (
        len([r for r in app.url_map.iter_rules() if r.rule.endswith("/site-config")])
        == 1
    )
