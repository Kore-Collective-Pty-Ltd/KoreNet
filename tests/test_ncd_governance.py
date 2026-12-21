"""Tests for the NCD-CUSIP governance patch enforcement.

Check-digit vectors are real, publicly published identifiers for well-known
listed securities, so the arithmetic is pinned against the actual standards
rather than against this module's own output.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from korenet_infrastructure.gates.ncd_governance import (
    ALLOWED_TRANSITIONS,
    DEFAULT_PATCH_PATH,
    PATCH_NAME,
    ImmutableAuditTrail,
    ImmutableAuditTrailError,
    NcdEvent,
    NcdGovernanceEngine,
    NcdInstrument,
    NcdState,
    UniquenessViolation,
    ValidationStage,
    cusip_check_digit,
    isin_check_digit,
    load_patch,
    validate_cusip,
    validate_isin,
)

# Real published identifiers (Apple, IBM, Microsoft, Tesla).
REAL_PAIRS = [
    ("037833100", "US0378331005"),
    ("459200101", "US4592001014"),
    ("594918104", "US5949181045"),
    ("88160R101", "US88160R1014"),
]

GOOD_CUSIP, GOOD_ISIN = REAL_PAIRS[0]


def _engine() -> NcdGovernanceEngine:
    return NcdGovernanceEngine(load_patch())


def _instrument(**overrides) -> NcdInstrument:
    base = {
        "instrument_id": "NCD-TEST-0001",
        "state": NcdState.APPROVED,
        "cusip": GOOD_CUSIP,
        "isin": GOOD_ISIN,
        "approval_status": "Approved",
        "registry_verified": True,
        "audit_record_created": True,
    }
    base.update(overrides)
    return NcdInstrument(**base)


# -- the patch itself -------------------------------------------------------


def test_patch_file_is_present_and_active() -> None:
    patch = load_patch()
    assert patch["patchName"] == PATCH_NAME
    assert patch["active"] is True


def test_engine_refuses_an_inactive_patch(tmp_path: Path) -> None:
    patch = json.loads(DEFAULT_PATCH_PATH.read_text(encoding="utf-8"))
    patch["active"] = False
    target = tmp_path / "patch.json"
    target.write_text(json.dumps(patch), encoding="utf-8")
    with pytest.raises(ValueError, match="not active"):
        load_patch(target)


def test_lifecycle_matches_the_patch() -> None:
    declared = load_patch()["lifecycle"]["allowedTransitions"]
    for state, targets in declared.items():
        coded = ALLOWED_TRANSITIONS[NcdState(state)]
        assert coded == frozenset(NcdState(t) for t in targets), state


# -- identifier arithmetic --------------------------------------------------


@pytest.mark.parametrize("cusip,isin", REAL_PAIRS)
def test_real_identifiers_validate(cusip: str, isin: str) -> None:
    assert validate_cusip(cusip).valid, cusip
    assert validate_isin(isin).valid, isin


@pytest.mark.parametrize("cusip,isin", REAL_PAIRS)
def test_check_digits_are_recomputed_not_echoed(cusip: str, isin: str) -> None:
    assert cusip_check_digit(cusip[:-1]) == int(cusip[-1])
    assert isin_check_digit(isin[:-1]) == int(isin[-1])


def test_wrong_cusip_check_digit_is_rejected() -> None:
    wrong = GOOD_CUSIP[:-1] + str((int(GOOD_CUSIP[-1]) + 1) % 10)
    result = validate_cusip(wrong)
    assert not result.valid
    assert "check digit" in (result.reason or "")


def test_wrong_isin_check_digit_is_rejected() -> None:
    wrong = GOOD_ISIN[:-1] + str((int(GOOD_ISIN[-1]) + 1) % 10)
    assert not validate_isin(wrong).valid


@pytest.mark.parametrize("bad", [None, "", "   ", "0378331", "0378331000", "03783310!"])
def test_malformed_cusip_is_rejected(bad) -> None:
    assert not validate_cusip(bad).valid


@pytest.mark.parametrize(
    "bad", [None, "", "US037833100", "US03783310055", "1S0378331005"]
)
def test_malformed_isin_is_rejected(bad) -> None:
    assert not validate_isin(bad).valid


# -- the issuance gate ------------------------------------------------------


def test_approved_to_issued_is_allowed_when_every_condition_holds() -> None:
    decision = _engine().evaluate(
        _instrument(), NcdState.ISSUED, correlation_id="corr-ok"
    )
    assert decision.allowed
    assert decision.failed_stage is None
    assert [e.event_type for e in decision.events] == [NcdEvent.ISSUED]
    assert decision.events[0].severity == "Info"
    assert decision.audit_required


def test_issue_refused_without_registry_verification() -> None:
    """A valid check digit must never stand in for registration."""
    decision = _engine().evaluate(
        _instrument(registry_verified=False),
        NcdState.ISSUED,
        correlation_id="corr-unregistered",
    )
    assert not decision.allowed
    assert decision.failed_stage is ValidationStage.APPROVAL_VALIDATION
    assert any("registryVerified" in r for r in decision.reasons)
    assert decision.events[0].event_type is NcdEvent.LIFECYCLE_VALIDATION_FAILED
    assert decision.events[0].severity == "Error"


def test_registry_verification_defaults_to_false() -> None:
    bare = NcdInstrument(instrument_id="NCD-X", state=NcdState.APPROVED)
    assert bare.registry_verified is False
    assert bare.audit_record_created is False


def test_issue_refused_without_approval() -> None:
    decision = _engine().evaluate(
        _instrument(approval_status="PendingApproval"),
        NcdState.ISSUED,
        correlation_id="corr-unapproved",
    )
    assert not decision.allowed
    assert decision.failed_stage is ValidationStage.APPROVAL_VALIDATION


def test_issue_refused_without_audit_record() -> None:
    decision = _engine().evaluate(
        _instrument(audit_record_created=False),
        NcdState.ISSUED,
        correlation_id="corr-noaudit",
    )
    assert not decision.allowed
    assert decision.failed_stage is ValidationStage.AUDIT_CREATION


def test_identifier_failure_is_reported_before_approval_failure() -> None:
    """Ordering matters: the audit trail must name the real cause."""
    # Not "000000000" — an all-zero body has check digit 0, so that is a VALID CUSIP.
    bad_cusip = GOOD_CUSIP[:-1] + str((int(GOOD_CUSIP[-1]) + 1) % 10)
    decision = _engine().evaluate(
        _instrument(cusip=bad_cusip, approval_status="Draft", registry_verified=False),
        NcdState.ISSUED,
        correlation_id="corr-order",
    )
    assert decision.failed_stage is ValidationStage.IDENTIFIER_VERIFICATION
    assert decision.events[0].event_type is NcdEvent.IDENTIFIER_VERIFICATION_FAILED


# -- lifecycle --------------------------------------------------------------


def test_skipping_issue_to_reach_active_is_refused() -> None:
    decision = _engine().evaluate(
        _instrument(state=NcdState.APPROVED),
        NcdState.ACTIVE,
        correlation_id="corr-skip",
    )
    assert not decision.allowed
    assert decision.failed_stage is ValidationStage.LIFECYCLE_TRANSITION


def test_redeemed_is_terminal() -> None:
    engine = _engine()
    for target in NcdState:
        decision = engine.evaluate(
            _instrument(state=NcdState.REDEEMED),
            target,
            correlation_id="corr-terminal",
        )
        assert not decision.allowed, target


def test_maturity_required_before_redemption() -> None:
    engine = _engine()
    with pytest.raises(ValueError, match="requires Matured"):
        engine.assert_redemption_permitted(_instrument(state=NcdState.ACTIVE))
    engine.assert_redemption_permitted(_instrument(state=NcdState.MATURED))


def test_issue_required_before_settlement() -> None:
    engine = _engine()
    with pytest.raises(ValueError, match="requires an issued instrument"):
        engine.assert_settlement_permitted(_instrument(state=NcdState.APPROVED))
    engine.assert_settlement_permitted(_instrument(state=NcdState.ACTIVE))


# -- constraints ------------------------------------------------------------


def test_duplicate_identifiers_are_rejected() -> None:
    engine = _engine()
    existing = [_instrument(instrument_id="NCD-EXISTING")]
    with pytest.raises(UniquenessViolation, match="isin"):
        engine.assert_unique(_instrument(instrument_id="NCD-NEW"), existing)
    with pytest.raises(UniquenessViolation, match="instrumentId"):
        engine.assert_unique(
            _instrument(
                instrument_id="NCD-EXISTING",
                isin=REAL_PAIRS[1][1],
                cusip=REAL_PAIRS[1][0],
            ),
            existing,
        )


def test_correlation_id_is_mandatory() -> None:
    with pytest.raises(ValueError, match="correlation_id"):
        _engine().evaluate(_instrument(), NcdState.ISSUED, correlation_id="")


# -- audit trail ------------------------------------------------------------


def test_audit_trail_is_append_only() -> None:
    trail = ImmutableAuditTrail()
    decision = _engine().evaluate(
        _instrument(), NcdState.ISSUED, correlation_id="corr-audit"
    )
    trail.append(decision)
    assert len(trail) == 1
    with pytest.raises(ImmutableAuditTrailError):
        trail[0] = {"tampered": True}
    with pytest.raises(ImmutableAuditTrailError):
        del trail[0]


def test_mutating_a_returned_entry_does_not_rewrite_history() -> None:
    trail = ImmutableAuditTrail()
    trail.append(
        _engine().evaluate(_instrument(), NcdState.ISSUED, correlation_id="corr-copy")
    )
    snapshot = trail.entries[0]
    dict(snapshot)["allowed"] = False
    assert trail.entries[0]["allowed"] is True


def test_refusals_are_auditable_and_carry_the_correlation_id() -> None:
    decision = _engine().evaluate(
        _instrument(registry_verified=False),
        NcdState.ISSUED,
        correlation_id="corr-trace",
    )
    payload = decision.as_dict()
    assert payload["auditRequired"] is True
    assert payload["correlationId"] == "corr-trace"
    assert payload["events"][0]["correlationId"] == "corr-trace"
    assert payload["patch"] == PATCH_NAME
