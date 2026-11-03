"""Tests for the KORENET-UNIFIED-PRODUCTION-001 configuration evaluator.

Covers korenet_infrastructure/api/unified_production.py against the persisted
configuration at config/unified-production/korenet-unified-production-001.json:
event-contract validation, KCM1 M1-M4 routing, the straight-through money
movement release rule (RELEASE / HOLD / FREEZE / QUERY_AND_RECONCILE), error
orchestration routing + sanitization, OMEGA capability verification posture,
the CONDITIONAL production release gate, card controls (PAN masking, CVV
result-only, attestation outcomes), runbook indexes, and test safety.

The evaluator is observe-only — these tests assert it only *decides* and never
executes: a RELEASE verdict or a gate PASS is advisory; real movement remains
human/PNR-armed, and configuration presence never implies authorization.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from korenet_infrastructure.api.unified_production import (  # noqa: E402
    FREEZE,
    HOLD,
    QUERY_AND_RECONCILE,
    RELEASE,
    UnifiedProductionConfig,
    UnifiedProductionError,
    default_config_path,
    load_configuration,
)

CID = "UNIFIED-PROD-TEST-0001"


@pytest.fixture(scope="module")
def cfg() -> UnifiedProductionConfig:
    return UnifiedProductionConfig(load_configuration(default_config_path()))


def _valid_event(**overrides):
    event = {
        "schemaVersion": "1.1",
        "site": "KCM1",
        "source": "M1",
        "eventId": "evt-0001",
        "correlationId": CID,
        "entityId": "ent-0001",
        "eventType": "PAYMENT_STATUS",
        "status": "PENDING",
        "timestamp": "2026-10-30T00:00:00Z",
        "idempotencyKey": "idem-0001",
        "payload": {},
    }
    event.update(overrides)
    return event


def _all_requirements(cfg: UnifiedProductionConfig):
    return {name: True for name in cfg.money_movement_requirements()}


def _all_gate_requirements(cfg: UnifiedProductionConfig):
    return set(cfg.release_gate_requirements())


def _valid_error(**overrides):
    err = {
        "schemaVersion": "1.1",
        "errorId": "err-0001",
        "eventId": "evt-0001",
        "correlationId": CID,
        "source": "M1",
        "category": "PAYMENT",
        "severity": "HIGH",
        "timestamp": "2026-10-30T00:00:00Z",
        "errorCode": "X1",
        "safeMessage": "payment rejected",
        "retryable": False,
    }
    err.update(overrides)
    return err


# ---- configuration loading ------------------------------------------------


def test_persisted_configuration_loads(cfg):
    assert cfg is not None
    assert cfg.production_authorized() is False  # config never implies authz


def test_missing_file_raises():
    with pytest.raises(UnifiedProductionError):
        load_configuration("nonexistent/path.json")


def test_wrong_schema_version_rejected():
    base = load_configuration(default_config_path())
    bad = dict(base, schemaVersion="9.9")
    with pytest.raises(UnifiedProductionError):
        UnifiedProductionConfig(bad)


def test_wrong_configuration_id_rejected():
    base = load_configuration(default_config_path())
    bad = dict(base, configurationId="SOMETHING-ELSE")
    with pytest.raises(UnifiedProductionError):
        UnifiedProductionConfig(bad)


def test_missing_required_section_rejected():
    base = load_configuration(default_config_path())
    bad = dict(base)
    del bad["moneyMovement"]
    with pytest.raises(UnifiedProductionError):
        UnifiedProductionConfig(bad)


# ---- eventContract ---------------------------------------------------------


def test_valid_event_passes(cfg):
    v = cfg.validate_event(_valid_event())
    assert v.valid
    assert v.violations == ()


@pytest.mark.parametrize("source", ["M1", "M2", "M3", "M4"])
def test_all_allowed_sources_pass(cfg, source):
    assert cfg.validate_event(_valid_event(source=source)).valid


@pytest.mark.parametrize(
    "field,code",
    [
        ("source", "MISSING_SOURCE"),
        ("eventId", "MISSING_EVENT_ID"),
        ("correlationId", "MISSING_CORRELATION_ID"),
        ("idempotencyKey", "MISSING_IDEMPOTENCY_KEY"),
        ("payload", "MISSING_FIELD:payload"),
    ],
)
def test_missing_required_fields_flagged(cfg, field, code):
    event = _valid_event()
    del event[field]
    v = cfg.validate_event(event)
    assert not v.valid
    assert code in v.violations


def test_unknown_source_rejected(cfg):
    v = cfg.validate_event(_valid_event(source="M9"))
    assert not v.valid
    assert "UNKNOWN_SOURCE" in v.violations


def test_invalid_status_rejected(cfg):
    v = cfg.validate_event(_valid_event(status="BORKED"))
    assert not v.valid
    assert "INVALID_STATUS" in v.violations


@pytest.mark.parametrize("status", ["PENDING", "APPROVED", "SETTLED", "FAILED"])
def test_all_allowed_statuses_pass(cfg, status):
    assert cfg.validate_event(_valid_event(status=status)).valid


def test_non_object_event_rejected(cfg):
    assert cfg.validate_event("not-a-dict").violations == ("NOT_AN_OBJECT",)


# ---- KCM1 routing ------------------------------------------------------------


@pytest.mark.parametrize("source", ["M1", "M2", "M3", "M4"])
@pytest.mark.parametrize(
    "status,segment",
    [
        ("PENDING", "pending"),
        ("APPROVED", "approved"),
        ("SETTLED", "settled"),
        ("FAILED", "failed"),
    ],
)
def test_kcm1_route_matrix(cfg, source, status, segment):
    route = cfg.kcm1_route(source, status)
    assert route == f"/kcm1/{source.lower()}/{segment}"


def test_kcm1_heading_routes(cfg):
    for source in ("M1", "M2", "M3", "M4"):
        assert cfg.kcm1_heading_route(source) == f"/kcm1/{source.lower()}"


def test_kcm1_unknown_source_failclosed(cfg):
    with pytest.raises(UnifiedProductionError):
        cfg.kcm1_route("M5", "PENDING")


def test_kcm1_unknown_status_failclosed(cfg):
    with pytest.raises(UnifiedProductionError):
        cfg.kcm1_route("M1", "BORKED")


def test_kcm1_sections(cfg):
    assert cfg.kcm1_sections() == (
        "Status",
        "Events",
        "Pending",
        "Approved",
        "Settled",
        "Failed",
    )


# ---- moneyMovement -------------------------------------------------------------


def test_valid_transaction_releases(cfg):
    v = cfg.evaluate_money_movement(
        requirement_results=_all_requirements(cfg), correlation_id=CID
    )
    assert v.decision == RELEASE
    assert v.audit_event == "auditRelease"
    d = v.as_dict()
    assert d["correlationId"] == CID
    assert "PNR-armed" in d["note"]


def test_missing_requirement_holds_failclosed(cfg):
    results = _all_requirements(cfg)
    del results["FRAUD_SCREENING_PASS"]
    v = cfg.evaluate_money_movement(requirement_results=results)
    assert v.decision == HOLD
    assert "REQUIREMENT_NOT_MET:FRAUD_SCREENING_PASS" in v.reasons


def test_failed_requirement_holds(cfg):
    results = _all_requirements(cfg)
    results["COMPLIANCE_PASS"] = False
    v = cfg.evaluate_money_movement(requirement_results=results)
    assert v.decision == HOLD
    assert v.audit_event == "auditHold"


@pytest.mark.parametrize(
    "exc",
    [
        "SANCTIONS_MATCH",
        "COMPLIANCE_FAILURE",
        "FRAUD_BLOCK",
        "DUPLICATE_TRANSACTION",
        "INVALID_ATTESTATION",
        "INSUFFICIENT_FUNDS",
        "SYSTEM_INTEGRITY_FAILURE",
    ],
)
def test_exception_conditions_hold_only_the_transaction(cfg, exc):
    v = cfg.evaluate_money_movement(
        requirement_results=_all_requirements(cfg), exceptions=[exc]
    )
    assert v.decision == HOLD
    assert exc in v.reasons


def test_unrecognized_exception_holds_failclosed(cfg):
    v = cfg.evaluate_money_movement(
        requirement_results=_all_requirements(cfg),
        exceptions=["SOME_NEW_FAILURE_MODE"],
    )
    assert v.decision == HOLD
    assert "UNRECOGNIZED_EXCEPTION:SOME_NEW_FAILURE_MODE" in v.reasons


@pytest.mark.parametrize(
    "exc",
    [
        "CONFIRMED_ACCOUNT_COMPROMISE",
        "CONFIRMED_CARD_COMPROMISE",
        "SECURITY_INCIDENT_REQUIRING_CONTAINMENT",
    ],
)
def test_confirmed_compromise_freezes(cfg, exc):
    v = cfg.evaluate_money_movement(
        requirement_results=_all_requirements(cfg), exceptions=[exc]
    )
    assert v.decision == FREEZE
    assert v.audit_event == "auditFreeze"


def test_freeze_takes_precedence_over_hold(cfg):
    v = cfg.evaluate_money_movement(
        requirement_results=_all_requirements(cfg),
        exceptions=["SANCTIONS_MATCH", "CONFIRMED_CARD_COMPROMISE"],
    )
    assert v.decision == FREEZE


def test_unknown_status_queries_and_reconciles_never_releases(cfg):
    v = cfg.evaluate_money_movement(
        requirement_results=_all_requirements(cfg), status_known=False
    )
    assert v.decision == QUERY_AND_RECONCILE
    assert v.audit_event == "auditReconciliation"


def test_duplicate_transaction_holds(cfg):
    v = cfg.evaluate_money_movement(
        requirement_results=_all_requirements(cfg),
        exceptions=["DUPLICATE_TRANSACTION"],
    )
    assert v.decision == HOLD


# ---- errorOrchestration --------------------------------------------------------


@pytest.mark.parametrize(
    "category,topic",
    [
        ("PAYMENT", "korenet-payment-errors"),
        ("SETTLEMENT", "korenet-settlement-errors"),
        ("COMPLIANCE", "korenet-compliance-errors"),
        ("INFRASTRUCTURE", "korenet-infrastructure-errors"),
        ("VAULT", "korenet-vault-errors"),
    ],
)
def test_error_categories_route(cfg, category, topic):
    r = cfg.error_route(category)
    assert r["topic"] == topic
    assert r["provider"] == "Azure Service Bus"
    assert r["teamsProvider"] == "Microsoft Graph API"
    assert r["teamsChannel"]


def test_unknown_error_category_failclosed(cfg):
    with pytest.raises(UnifiedProductionError):
        cfg.error_route("KITCHEN_SINK")


def test_valid_error_event_passes(cfg):
    assert cfg.validate_error_event(_valid_error()).valid


def test_error_event_missing_field_flagged(cfg):
    err = _valid_error()
    del err["safeMessage"]
    v = cfg.validate_error_event(err)
    assert not v.valid
    assert "MISSING_ERROR_FIELD:safeMessage" in v.violations


def test_error_event_prohibited_field_rejected(cfg):
    v = cfg.validate_error_event(_valid_error(fullPAN="4000123456781234"))
    assert not v.valid
    assert "PROHIBITED_FIELD:fullPAN" in v.violations


def test_error_event_nested_prohibited_field_rejected(cfg):
    v = cfg.validate_error_event(
        _valid_error(context={"details": {"cvv": "123"}})
    )
    assert not v.valid
    assert "PROHIBITED_FIELD:context.details.cvv" in v.violations


def test_sanitize_error_strips_prohibited_at_any_depth(cfg):
    err = _valid_error(
        cvv="123",
        context={"privateKey": "SECRET", "note": "ok"},
        fullPAN="4000123456781234",
    )
    clean = cfg.sanitize_error(err)
    assert "cvv" not in clean
    assert "fullPAN" not in clean
    assert clean["context"] == {"note": "ok"}
    assert "privateKey" not in clean["context"]
    # original is untouched
    assert err["context"]["privateKey"] == "SECRET"


# ---- omegaTierOrchestration ------------------------------------------------------


def test_omega_status_mapped_never_verified(cfg):
    s = cfg.omega_status()
    assert s.declared == 20
    assert s.mapped == 20
    assert s.verified == 0
    assert s.active == 0
    assert s.activation_ready is False  # 20/20 verified required


def test_orchestration_sequence_expands_alternates(cfg):
    seq = cfg.orchestration_sequence()
    assert len(seq) == 17
    assert ("OMEGA-07", "OMEGA-08") in seq
    assert ("OMEGA-01",) == seq[0]


def test_orchestration_references_resolve(cfg):
    assert cfg.orchestration_integrity() == ()


# ---- productionReleaseGate ---------------------------------------------------------


def test_release_gate_all_satisfied_passes(cfg):
    v = cfg.evaluate_release_gate(
        satisfied=_all_gate_requirements(cfg), correlation_id=CID
    )
    assert v.status == "PASS"
    assert v.missing == ()
    assert len(v.satisfied) == 29


def test_release_gate_missing_requirements_not_met(cfg):
    required = _all_gate_requirements(cfg)
    required.discard("FOUR_EYES_APPROVAL")
    required.discard("PRODUCTION_CHANGE_APPROVAL")
    v = cfg.evaluate_release_gate(satisfied=required)
    assert v.status == "NOT_MET"
    assert set(v.missing) == {"FOUR_EYES_APPROVAL", "PRODUCTION_CHANGE_APPROVAL"}


def test_release_gate_empty_satisfaction_not_met(cfg):
    v = cfg.evaluate_release_gate(satisfied=[])
    assert v.status == "NOT_MET"
    assert len(v.missing) == 29


# ---- cardControls --------------------------------------------------------------------


def test_pan_masks_to_last_four(cfg):
    assert cfg.mask_pan("1234") == "**** **** **** 1234"


@pytest.mark.parametrize("bad", ["4000123456781234", "12345", "abcd", "", None, 12345])
def test_pan_never_rendered_in_full(cfg, bad):
    with pytest.raises(UnifiedProductionError):
        cfg.mask_pan(bad)


def test_cvv_result_only(cfg):
    assert cfg.cvv_result_allowed("VERIFIED")
    assert cfg.cvv_result_allowed("FAILED")
    assert cfg.cvv_result_allowed("STEP_UP_REQUIRED")
    assert not cfg.cvv_result_allowed("123")
    assert not cfg.cvv_result_allowed("RAW_VALUE")


def test_card_action_requirements(cfg):
    unfreeze = cfg.card_action_requirements("unfreeze")
    assert unfreeze["requireStepUpAuthentication"] is True
    assert unfreeze["requireRBAC"] is True
    assert unfreeze["requireAudit"] is True
    assert cfg.card_action_requirements("replace")["requireApproval"] is True
    assert cfg.card_action_requirements("reissue")["requireApproval"] is True
    assert cfg.card_action_requirements("freeze")["exceptionOnly"] is True
    assert cfg.card_action_requirements("verify")["returnResultOnly"] is True


def test_unknown_card_action_failclosed(cfg):
    with pytest.raises(UnifiedProductionError):
        cfg.card_action_requirements("launch_missiles")


@pytest.mark.parametrize(
    "status,outcome",
    [
        ("VERIFIED", "ACCEPT"),
        ("PENDING", "PENDING"),
        ("EXPIRED", "REJECT_EXPIRED"),
        ("REVOKED", "REJECT_REVOKED"),
        ("FAILED", "REJECT_FAILED"),
        ("MADE_UP", "REJECT_UNKNOWN_STATUS"),
        (None, "REJECT_UNKNOWN_STATUS"),
    ],
)
def test_attestation_outcomes(cfg, status, outcome):
    assert cfg.attestation_outcome(status) == outcome


def test_authorization_defaults_to_deny(cfg):
    assert cfg.authorization_default() == "DENY"


def test_institutional_bin_checks(cfg):
    checks = set(cfg.institutional_bin_checks())
    assert {
        "requireRegistryMatch",
        "requireIssuerMatch",
        "requireInstitutionMatch",
        "requireProgramMatch",
    } <= checks


# ---- audit ----------------------------------------------------------------------------


def test_audit_field_policy(cfg):
    policy = cfg.audit_field_policy()
    assert policy["clientNumber"] is True
    assert policy["correlationId"] is True
    assert policy["idempotencyKey"] is True
    assert policy["tokenizedCardReference"] is True
    # the two things that must never be recorded
    assert policy["fullPAN"] is False
    assert policy["cVV"] is False


# ---- runbooks ---------------------------------------------------------------------------


def test_runbook_index_complete(cfg):
    idx = cfg.runbook_index()
    assert len(idx) == 17
    assert idx["RB-KCM1-001"] == "KCM1 M1-M4 Event Routing"
    assert idx["RB-MONEY-001"] == "Straight Through Money Movement"
    assert cfg.runbook_exists("RB-OMEGA-001")
    assert not cfg.runbook_exists("RB-NOPE-999")


def test_institutional_validation_steps(cfg):
    steps = cfg.institutional_validation_steps()
    assert len(steps) == 11
    assert "BIN_REGISTRY_MATCH" in steps
    assert "ATTESTATION_NOT_REVOKED" in steps


def test_security_incident_and_rollback_triggers(cfg):
    assert cfg.is_security_incident("CVV_EXPOSURE")
    assert cfg.is_security_incident("UNMASKED_PAN_EXPOSURE")
    assert not cfg.is_security_incident("SLOW_PAGE_LOAD")
    assert cfg.is_rollback_trigger("MQSTA_ORCHESTRATION_FAILURE")
    assert cfg.is_rollback_trigger("PAN_MASKING_FAILURE")
    assert not cfg.is_rollback_trigger("TRIVIAL_COSMETIC_BUG")
    assert "RUN_NEGATIVE_SECURITY_TESTS" in cfg.rollback_actions()


# ---- testSafety ----------------------------------------------------------------------------


def test_test_flag_required(cfg):
    cfg.assert_test_safety({"test": True})  # no raise
    with pytest.raises(UnifiedProductionError):
        cfg.assert_test_safety({})
    with pytest.raises(UnifiedProductionError):
        cfg.assert_test_safety({"test": False})
    with pytest.raises(UnifiedProductionError):
        cfg.assert_test_safety("not-a-payload")


def test_is_test_payload(cfg):
    assert cfg.is_test_payload({"test": True})
    assert not cfg.is_test_payload({"test": "true"})
    assert not cfg.is_test_payload({})
