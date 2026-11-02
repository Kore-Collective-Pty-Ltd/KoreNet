"""Offline tests for the shared payroll release gate across providers.

Covers the Revolut gate (REVOLUT-T01..T12) and the fail-closed hardening that
applies to every provider. No provider API, network or payment path is touched.
"""

from __future__ import annotations

import copy
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import payroll_release_gate as core  # noqa: E402
import revolut_payroll_release_gate as revolut  # noqa: E402
from benjii_eventbus import InMemoryEventBus  # noqa: E402

PROFILES = [core.WISE, core.REVOLUT]


def _go_cfg(profile):
    cfg = core.load_config(profile=profile)
    s = cfg[profile.section]
    s["accountMapping"].update(
        {profile.account_id_field: "biz-test-001", "fundingAccountRef": "tok-001"}
    )
    s["payrollVaultGroup"]["groupId"] = "vg-test-001"
    for name in core.VAULT_ROLES:
        s["payrollVaultGroup"][name].update(
            vaultId=f"vault-test-{name}", verified=True, status="ACTIVE"
        )
    s["payrollBatch"].update(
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
    for key in s["preflightControls"]:
        s["preflightControls"][key] = True
    for key in s["authorization"]:
        s["authorization"][key] = True
    s["authorization"]["authorizationRecordId"] = "auth-test-001"
    for t in s["tests"]:
        t["status"] = "PASS"
    return cfg


@pytest.fixture(params=PROFILES, ids=lambda p: p.code)
def profile(request):
    return request.param


@pytest.fixture
def go_cfg(profile):
    return _go_cfg(profile)


def _eval(cfg, profile):
    return core.evaluate(cfg, profile=profile)


def test_committed_revolut_config_is_no_go():
    cfg = revolut.load_config()
    result = revolut.evaluate(cfg)
    assert result.decision == revolut.NO_GO == "REVOLUT_PAYROLL_NO_GO"
    assert result.integrity_violations == []
    assert result.config_errors == []
    section = cfg["revolutBankIntegration"]
    assert set(result.failed_requirements) == set(
        section["releaseGate"]["requirements"]
    )
    assert section["releaseGate"]["status"] == "NO_GO"
    assert [t["id"] for t in section["tests"]] == list(revolut.EXPECTED_TEST_IDS)
    assert all(t["status"] == "PENDING" for t in section["tests"])


def test_fully_populated_config_is_go(go_cfg, profile):
    result = _eval(go_cfg, profile)
    assert result.failed_requirements == []
    assert result.integrity_violations == []
    assert result.decision == profile.go


def test_revolut_t01_account_mapping():
    cfg = _go_cfg(core.REVOLUT)
    cfg["revolutBankIntegration"]["accountMapping"][
        "revolutBusinessAccountId"
    ] = "<actual-revolut-business-account-id>"
    result = revolut.evaluate(cfg)
    assert result.decision == revolut.NO_GO
    assert result.failed_requirements == ["REVOLUT_ACCOUNT_VERIFIED"]


def test_revolut_route_block_and_reference_control():
    cfg = _go_cfg(core.REVOLUT)
    s = cfg["revolutBankIntegration"]
    s["moneyMovement"]["onSystemIntegrityFailure"] = "BLOCK_WISE_ROUTE"
    s["reconciliation"]["requireRevolutTransactionId"] = False
    violations = revolut.evaluate(cfg).integrity_violations
    assert any("onSystemIntegrityFailure" in v for v in violations)
    assert any("requireRevolutTransactionId" in v for v in violations)


def test_wise_section_does_not_satisfy_revolut_gate():
    cfg = _go_cfg(core.WISE)
    result = revolut.evaluate(cfg)
    assert result.decision == revolut.NO_GO
    assert result.config_errors == ["revolutBankIntegration section is missing"]


def test_revolut_events_use_revolut_source(go_cfg, profile):
    go_cfg[profile.section]["preflightControls"]["sanctionsPassed"] = False
    bus = InMemoryEventBus()
    core.evaluate_and_publish(go_cfg, bus, correlation_id="cor-x", profile=profile)
    [status] = bus.drain("korenet-infrastructure-status")
    [error] = bus.drain("korenet-compliance-errors")
    for event in (status, error):
        assert event.source == profile.source
        assert event.correlation_id == "cor-x"
    assert error.event_type == f"{profile.code.lower()}.payroll.release_gate.no_go"


@pytest.mark.parametrize(
    "key",
    [
        "requireLedgerPosting",
        "requireFinalPaymentStatus",
        "requireEventId",
        "requireCorrelationId",
        "requirePayrollVaultReconciliation",
        "requirePayrollBatchReconciliation",
    ],
)
def test_disabled_reconciliation_control_is_no_go(go_cfg, profile, key):
    go_cfg[profile.section]["reconciliation"][key] = False
    result = _eval(go_cfg, profile)
    assert result.decision == profile.no_go
    assert any(key in v for v in result.integrity_violations)


def test_dropping_post_settlement_rule_is_no_go(go_cfg, profile):
    rules = go_cfg[profile.section]["reconciliation"]["rules"]
    rules.remove(profile.transfer_reference_rule)
    assert any(
        profile.transfer_reference_rule in r
        for r in _eval(go_cfg, profile).requirements["RECONCILIATION_PASS"]
    )


@pytest.mark.parametrize(
    "key,value", [("enabled", False), ("onValidatedPayment", "HOLD")]
)
def test_disabled_payment_release_is_no_go(go_cfg, profile, key, value):
    go_cfg[profile.section]["moneyMovement"][key] = value
    result = _eval(go_cfg, profile)
    assert result.decision == profile.no_go
    assert any(f"moneyMovement.{key}" in v for v in result.integrity_violations)


def test_duplicate_test_results_are_no_go(go_cfg, profile):
    tests = go_cfg[profile.section]["tests"]
    first = profile.expected_test_ids[0]
    tests.insert(0, {"id": first, "status": "FAIL"})
    reasons = _eval(go_cfg, profile).requirements[profile.tests_requirement]
    assert reasons == [f"{first} has 2 recorded results; exactly one is allowed"]


@pytest.mark.parametrize(
    "section",
    ["preflightControls", "authorization", "payrollBatch", "payrollVaultGroup"],
)
def test_malformed_section_is_no_go_not_a_crash(go_cfg, profile, section):
    go_cfg[profile.section][section] = "not-an-object"
    result = _eval(go_cfg, profile)
    assert result.decision == profile.no_go
    assert any(section in e for e in result.config_errors)


def test_malformed_vault_and_amounts_are_no_go(go_cfg, profile):
    s = go_cfg[profile.section]
    s["payrollVaultGroup"]["cards"] = "x"
    s["payrollBatch"]["amounts"] = ["x"]
    s["tests"] = 7
    result = _eval(go_cfg, profile)
    assert result.decision == profile.no_go
    assert "PAYROLL_VAULTS_ACTIVE" in result.failed_requirements
    assert profile.tests_requirement in result.failed_requirements


def test_malformed_error_orchestration_still_publishes(go_cfg, profile):
    go_cfg[profile.section]["errorOrchestration"] = {
        "teams": "x",
        "prohibitedErrorData": 5,
    }
    bus = InMemoryEventBus()
    result = core.evaluate_and_publish(go_cfg, bus, profile=profile)
    assert result.decision == profile.no_go
    assert bus.drain("korenet-infrastructure-status")
    assert bus.drain("korenet-infrastructure-errors")


def test_configured_prohibited_keys_extend_defaults(profile):
    cfg = copy.deepcopy(core.load_config(profile=profile))
    s = cfg[profile.section]
    s["errorOrchestration"]["prohibitedErrorData"] = ["internalNote"]
    s["payrollBatch"]["accessToken"] = "tok-must-not-leak"
    s["payrollBatch"]["internalNote"] = "note-must-not-leak"
    bus = InMemoryEventBus()
    core.evaluate_and_publish(cfg, bus, profile=profile)
    _, prohibited = core._routing(cfg, profile)
    assert {"accessToken", "privateKey", "internalNote"} <= prohibited
    for topic in ("korenet-infrastructure-status", "korenet-payment-errors"):
        for event in bus.drain(topic):
            assert "must-not-leak" not in str(event.payload)


def test_sensitive_values_are_not_echoed_into_reasons(go_cfg, profile):
    secret = "sk_live_9f8e7d6c5b4a39281706f5e4d3c2b1a0ffeeddcc"  # FAKE: synthetic, never a real key
    s = go_cfg[profile.section]
    s["payrollVaultGroup"]["cards"]["currency"] = secret
    s["payrollVaultGroup"]["escrow"]["role"] = secret
    s["payrollVaultGroup"]["payroll"]["status"] = secret
    s["moneyMovement"]["onDuplicate"] = secret
    s["tests"][0]["status"] = secret
    bus = InMemoryEventBus()
    result = core.evaluate_and_publish(go_cfg, bus, profile=profile)
    assert result.decision == profile.no_go
    assert secret not in str(result.to_dict())
    for topic in core.ERROR_TOPIC_BY_CATEGORY.values():
        for event in bus.drain(topic):
            assert secret not in str(event.payload)


def test_revolut_cli_exit_codes(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("SERVICE_BUS_NAMESPACE_FQDN", raising=False)
    monkeypatch.setenv("RUNTIME_ENV", "dev")
    assert revolut.main([]) == 1
    assert revolut.main([str(tmp_path / "missing.json")]) == 2
    capsys.readouterr()
