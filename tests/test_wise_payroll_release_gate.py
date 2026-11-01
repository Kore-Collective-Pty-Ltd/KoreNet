"""Offline tests for the Wise payroll release gate (WISE-T01..T12).

These exercise the gate's evaluation of each WISE-Txx concern against the
committed config and a fully-populated synthetic config. No Wise API, network
or payment path is touched.
"""

from __future__ import annotations

import copy
import os
import socket
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import wise_payroll_release_gate as gate  # noqa: E402
from benjii_eventbus import InMemoryEventBus  # noqa: E402

ERROR_TOPICS = (
    "korenet-payment-errors",
    "korenet-compliance-errors",
    "korenet-vault-errors",
    "korenet-settlement-errors",
    "korenet-infrastructure-errors",
)


@pytest.fixture(scope="module")
def committed():
    return gate.load_config()


@pytest.fixture
def go_cfg(committed):
    """The committed config with every placeholder filled and every control passed."""
    cfg = copy.deepcopy(committed)
    w = cfg["wiseBankIntegration"]
    w["accountMapping"].update(
        wiseBusinessAccountId="wise-biz-test-001",
        fundingAccountRef="tok-funding-test-001",
    )
    w["payrollVaultGroup"]["groupId"] = "vg-test-001"
    for name in gate.VAULT_ROLES:
        w["payrollVaultGroup"][name].update(
            vaultId=f"vault-test-{name}", verified=True, status="ACTIVE"
        )
    w["payrollBatch"].update(
        batchId="batch-test-001",
        eventId="evt-test-001",
        correlationId="cor-test-001",
        idempotencyKey="idem-test-001",
        amounts={
            "batchTotal": "1000.00",
            "beneficiaryTotal": "1000.00",
            "approvedPayrollTotal": "1000.00",
            "reservedPayrollTotal": "1200.00",
        },
    )
    for key in w["preflightControls"]:
        w["preflightControls"][key] = True
    for key in w["authorization"]:
        if key != "authorizationRecordId":
            w["authorization"][key] = True
    w["authorization"]["authorizationRecordId"] = "auth-test-001"
    for t in w["tests"]:
        t["status"] = "PASS"
    return cfg


def _w(cfg):
    return cfg["wiseBankIntegration"]


def _failed(cfg, requirement):
    result = gate.evaluate(cfg)
    assert result.decision == gate.NO_GO
    return result.requirements[requirement]


def test_committed_config_is_no_go(committed):
    result = gate.evaluate(committed)
    assert result.decision == gate.NO_GO
    assert result.integrity_violations == []
    assert result.config_errors == []
    assert set(result.failed_requirements) == set(
        _w(committed)["releaseGate"]["requirements"]
    )
    assert _w(committed)["releaseGate"]["status"] == "NO_GO"


def test_fully_populated_config_is_go(go_cfg):
    result = gate.evaluate(go_cfg)
    assert result.to_dict()["failedRequirements"] == []
    assert result.integrity_violations == []
    assert result.decision == gate.GO
    assert result.correlation_id == "cor-test-001"


def test_wise_t01_account_mapping(go_cfg):
    _w(go_cfg)["accountMapping"][
        "wiseBusinessAccountId"
    ] = "<actual-wise-business-account-id>"
    assert any(
        "wiseBusinessAccountId" in r for r in _failed(go_cfg, "WISE_ACCOUNT_VERIFIED")
    )


def test_wise_t02_currency_mapping(go_cfg):
    _w(go_cfg)["payrollVaultGroup"]["cards"]["currency"] = "EUR"
    assert any(
        "cards.currency" in r for r in _failed(go_cfg, "WISE_CURRENCY_MAPPING_PASS")
    )


def test_wise_t03_payroll_vault_mapping(go_cfg):
    vaults = _w(go_cfg)["payrollVaultGroup"]
    vaults["insurance"]["vaultId"] = vaults["payroll"]["vaultId"]
    vaults["escrow"]["verified"] = False
    reasons = _failed(go_cfg, "ALL_PAYROLL_VAULT_IDS_VERIFIED")
    assert any("duplicates" in r for r in reasons)
    assert any("escrow.verified" in r for r in reasons)


def test_wise_t03_vaults_must_be_active(go_cfg):
    del _w(go_cfg)["payrollVaultGroup"]["payroll"]["status"]
    assert _failed(go_cfg, "PAYROLL_VAULTS_ACTIVE")


def test_wise_t04_beneficiary_validation(go_cfg):
    amounts = _w(go_cfg)["payrollBatch"]["amounts"]
    amounts["beneficiaryTotal"] = amounts["batchTotal"] = "999.99"
    assert any(
        "BENEFICIARY_TOTAL_EQUALS_APPROVED_PAYROLL_TOTAL" in r
        for r in _failed(go_cfg, "BENEFICIARIES_PASS")
    )


def test_wise_t05_compliance_and_sanctions(go_cfg):
    _w(go_cfg)["preflightControls"]["sanctionsPassed"] = False
    bus = InMemoryEventBus()
    result = gate.evaluate_and_publish(go_cfg, bus)
    assert result.failed_requirements == ["SANCTIONS_PASS"]
    [event] = bus.drain("korenet-compliance-errors")
    assert event.payload["teamsChannel"] == "Compliance Errors"
    assert event.payload["failedRequirements"] == ["SANCTIONS_PASS"]


def test_wise_t06_funding_reservation(go_cfg):
    _w(go_cfg)["payrollBatch"]["amounts"]["reservedPayrollTotal"] = "999.99"
    assert any(
        "RESERVED_PAYROLL_TOTAL_GTE_APPROVED_PAYROLL_TOTAL" in r
        for r in _failed(go_cfg, "PAYROLL_RESERVATION_PASS")
    )


def test_wise_t07_idempotency(go_cfg):
    _w(go_cfg)["payrollBatch"]["idempotencyKey"] = "<idempotency-key>"
    assert any("idempotencyKey" in r for r in _failed(go_cfg, "IDEMPOTENCY_PASS"))


def test_wise_t08_payment_submission_is_never_performed(go_cfg, monkeypatch):
    def _no_network(*_a, **_k):
        raise AssertionError("release gate attempted a network call")

    monkeypatch.setattr(socket, "create_connection", _no_network)
    monkeypatch.setattr(socket.socket, "connect", _no_network)
    bus = InMemoryEventBus()
    assert gate.evaluate_and_publish(go_cfg, bus).decision == gate.GO
    assert not [
        n
        for n in dir(gate)
        if any(
            w in n.lower() for w in ("submit", "transfer", "pay_out", "release_payment")
        )
    ]
    _w(go_cfg)["authorization"]["finalReleaseApproved"] = False
    assert _failed(go_cfg, "FINAL_RELEASE_APPROVAL")


@pytest.mark.parametrize(
    "path,value",
    [("onUnknownStatus", "RETRY"), ("blindRetryAllowed", True)],
)
def test_wise_t09_status_query_never_blind_retries(go_cfg, path, value):
    _w(go_cfg)["moneyMovement"][path] = value
    result = gate.evaluate(go_cfg)
    assert result.decision == gate.NO_GO
    assert any(path in v for v in result.integrity_violations)


def test_wise_t10_reconciliation(go_cfg):
    _w(go_cfg)["payrollBatch"]["amounts"]["batchTotal"] = "1000.01"
    assert any(
        "BATCH_TOTAL_EQUALS_BENEFICIARY_TOTAL" in r
        for r in _failed(go_cfg, "RECONCILIATION_PASS")
    )


def test_wise_t10_unknown_reconciliation_rule_fails_closed(go_cfg):
    _w(go_cfg)["reconciliation"]["rules"].append("TRUST_ME")
    assert any("TRUST_ME" in r for r in _failed(go_cfg, "RECONCILIATION_PASS"))


def test_wise_t11_duplicate_rejection(go_cfg):
    _w(go_cfg)["preflightControls"]["duplicateCheckPassed"] = False
    assert _failed(go_cfg, "IDEMPOTENCY_PASS")
    _w(go_cfg)["preflightControls"]["duplicateCheckPassed"] = True
    _w(go_cfg)["moneyMovement"]["onDuplicate"] = "RELEASE"
    result = gate.evaluate(go_cfg)
    assert result.decision == gate.NO_GO
    assert any("onDuplicate" in v for v in result.integrity_violations)


def test_wise_t12_failure_and_error_routing(committed):
    cfg = copy.deepcopy(committed)
    _w(cfg)["payrollBatch"]["clientSecret"] = "must-not-leak"
    bus = InMemoryEventBus()
    result = gate.evaluate_and_publish(cfg, bus, correlation_id="cor-t12")
    [status] = bus.drain("korenet-infrastructure-status")
    assert status.payload["decision"] == gate.NO_GO
    errors = [e for topic in ERROR_TOPICS for e in bus.drain(topic)]
    assert {e.payload["category"] for e in errors} == {
        "PAYMENT",
        "COMPLIANCE",
        "VAULT",
        "SETTLEMENT",
        "INFRASTRUCTURE",
    }
    teams = _w(cfg)["errorOrchestration"]["teams"]
    for event in [status, *errors]:
        assert event.correlation_id == "cor-t12" == result.correlation_id
        assert event.source == gate.SOURCE
        assert "clientSecret" not in str(event.payload)
    for event in errors:
        assert event.payload["teamsChannel"] == teams[event.payload["category"]]
    reported = sorted(n for e in errors for n in e.payload["failedRequirements"])
    assert reported == sorted(result.failed_requirements)


def test_unknown_requirement_and_declared_go_fail_closed(go_cfg):
    _w(go_cfg)["releaseGate"]["requirements"].append("VIBES_PASS")
    _w(go_cfg)["releaseGate"]["status"] = "GO"
    result = gate.evaluate(go_cfg)
    assert result.decision == gate.NO_GO
    assert result.requirements["VIBES_PASS"]
    assert any("declared GO" in v for v in result.integrity_violations)


def test_dropping_a_requirement_fails_closed(go_cfg):
    _w(go_cfg)["releaseGate"]["requirements"].remove("SANCTIONS_PASS")
    result = gate.evaluate(go_cfg)
    assert result.decision == gate.NO_GO
    assert any("SANCTIONS_PASS" in v for v in result.integrity_violations)


@pytest.mark.parametrize(
    "cfg", [{}, {"wiseBankIntegration": {}}, {"wiseBankIntegration": "x"}]
)
def test_malformed_config_is_no_go_with_error_event(cfg):
    bus = InMemoryEventBus()
    result = gate.evaluate_and_publish(cfg, bus)
    assert result.decision == gate.NO_GO
    assert result.config_errors
    [event] = bus.drain("korenet-infrastructure-errors")
    assert event.payload["configErrors"] == result.config_errors


def test_cli_exit_codes(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("SERVICE_BUS_NAMESPACE_FQDN", raising=False)
    monkeypatch.setenv("RUNTIME_ENV", "dev")
    assert gate.main([]) == 1
    assert gate.main([str(tmp_path / "missing.json")]) == 2
    capsys.readouterr()
