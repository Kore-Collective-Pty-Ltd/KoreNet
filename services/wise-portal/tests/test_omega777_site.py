"""Omega-777 site shell tests — verifies the rendered surface and the
site-config endpoint match the release-package contract exactly."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import omega777_site as s  # noqa: E402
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
}


def _app():
    app = Flask(__name__)
    s.register_omega777_site(app)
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
    # no unresolved placeholders
    assert "__SITE_CONFIG__" not in html
    assert "{{ version }}" not in html


def test_register_idempotent():
    app = _app()
    s.register_omega777_site(app)  # second call must not raise/duplicate
    assert (
        len([r for r in app.url_map.iter_rules() if r.rule.endswith("/site-config")])
        == 1
    )
