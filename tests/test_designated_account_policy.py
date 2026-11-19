"""Tests for the designated account approval policy engine.

Covers services/shared/designated_account_policy.py against the canonical spec
config/payments/designated-account-approval.v1.json
(KORE-DESIGNATED-ACCOUNT-APPROVAL-V1). Every spec rule block gets an allow case
plus at least one fail-closed denial.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import designated_account_policy as dap  # noqa: E402

FIXED = datetime(2026, 11, 12, 12, 0, 0, tzinfo=timezone.utc)

SPEC_PATH = os.path.join(
    os.path.dirname(__file__),
    "..",
    "config",
    "payments",
    "designated-account-approval.v1.json",
)


def _spec():
    with open(SPEC_PATH, encoding="utf-8-sig") as fh:
        return json.load(fh)


@pytest.fixture()
def policy():
    return dap.DesignatedAccountPolicy(_spec(), clock=lambda: FIXED)


@pytest.fixture()
def account():
    return {
        "designated_account_id": "DA-001",
        "beneficiary_id": "BEN-001",
        "legal_entity_id": "LE-001",
        "status": "APPROVED",
        "account_holder_name": "Kore Collective Pty Ltd",
        "bank_name": "Investec Bank Limited",
        "bank_country": "ZA",
        "account_number_or_iban": "7778979940",
        "bic_swift_or_routing_code": "IVESZAJJ",
        "currency": "ZAR",
        "permitted_payment_rails": ["INTRA_BANK_BOOK_TRANSFER", "SAMOS_RTGS"],
        "compliance_status": "CURRENT",
        "hold": False,
        "change_pending": False,
    }


@pytest.fixture()
def instruction():
    return {
        "beneficiary_id": "BEN-001",
        "designated_account_id": "DA-001",
        "currency": "ZAR",
        "payment_rail": "SAMOS_RTGS",
        "account": {
            "account_holder_name": "Kore Collective Pty Ltd",
            "account_number_or_iban": "7778979940",
            "bic_swift_or_routing_code": "IVESZAJJ",
        },
    }


# ---- canonical spec -------------------------------------------------------


def test_canonical_spec_shape():
    spec = _spec()
    rules = spec["designated_account_approval_rules"]
    assert rules["policy_id"] == "KORE-DESIGNATED-ACCOUNT-APPROVAL-V1"
    assert rules["mode"] == "FAIL_CLOSED"
    for section in (
        "creation_controls",
        "approval_separation",
        "designated_account_binding",
        "payment_authorization_rule",
        "account_change_controls",
        "high_risk_change_rule",
        "approval_expiry",
        "payment_lock",
        "audit",
        "payment_reconciliation",
        "error_routing",
        "hard_invariants",
    ):
        assert section in rules
    assert rules["error_routing"]["silent_failure"] is False


def test_load_policy_from_default_path():
    # load_policy() resolves the repo-canonical spec by default.
    policy = dap.load_policy(clock=lambda: FIXED)
    assert policy.policy_id == "KORE-DESIGNATED-ACCOUNT-APPROVAL-V1"


def test_spec_must_be_fail_closed():
    spec = _spec()
    spec["designated_account_approval_rules"]["mode"] = "WARN"
    with pytest.raises(dap.DesignatedAccountPolicyError, match="FAIL_CLOSED"):
        dap.DesignatedAccountPolicy(spec)


def test_spec_missing_rules_key():
    with pytest.raises(dap.DesignatedAccountPolicyError):
        dap.DesignatedAccountPolicy({})


# ---- creation controls ----------------------------------------------------


def test_creation_all_checks_pass(policy):
    checks = _spec()["designated_account_approval_rules"]["creation_controls"]["checks"]
    d = policy.evaluate_creation({c: True for c in checks}, correlation_id="c1")
    assert d.permitted and d.outcome == "ALLOW"
    assert d.correlation_id == "c1"


def test_creation_missing_check_denies(policy):
    checks = _spec()["designated_account_approval_rules"]["creation_controls"]["checks"]
    given = {c: True for c in checks}
    given["SANCTIONS_PASSED"] = False
    d = policy.evaluate_creation(given)
    assert not d.permitted
    assert "SANCTIONS_PASSED" in d.failed


def test_creation_absent_check_denies(policy):
    # Only KYC present — everything else is absent => failed (fail-closed).
    d = policy.evaluate_creation({"KYC_KYB_PASSED": True})
    assert not d.permitted
    assert "SANCTIONS_PASSED" in d.failed


# ---- approval separation --------------------------------------------------


def _clean_approval():
    return {
        "created_by": "maker-1",
        "payment_operator": "op-9",
        "approvals": {
            "ACCOUNT_OWNER_OR_AUTHORIZED_REPRESENTATIVE_VERIFIED": "owner-1",
            "COMPLIANCE_APPROVED": "compliance-1",
            "TREASURY_APPROVED": "treasury-1",
        },
    }


def test_approval_clean(policy):
    d = policy.evaluate_approval(_clean_approval())
    assert d.permitted and d.outcome == "ALLOW"


def test_approval_missing_required(policy):
    req = _clean_approval()
    del req["approvals"]["TREASURY_APPROVED"]
    d = policy.evaluate_approval(req)
    assert not d.permitted
    assert "MISSING_APPROVAL:TREASURY_APPROVED" in d.failed


def test_approval_creator_cannot_self_approve(policy):
    req = _clean_approval()
    req["approvals"]["COMPLIANCE_APPROVED"] = "maker-1"
    d = policy.evaluate_approval(req)
    assert not d.permitted
    assert "CREATOR_SELF_APPROVED:COMPLIANCE_APPROVED" in d.failed


def test_approval_operator_cannot_self_approve_destination(policy):
    req = _clean_approval()
    req["approvals"]["TREASURY_APPROVED"] = "op-9"
    d = policy.evaluate_approval(req)
    assert not d.permitted
    assert "OPERATOR_SELF_APPROVED_DESTINATION:TREASURY_APPROVED" in d.failed


def test_approval_requires_created_by(policy):
    req = _clean_approval()
    del req["created_by"]
    with pytest.raises(dap.DesignatedAccountPolicyError):
        policy.evaluate_approval(req)


# ---- payment authorization ------------------------------------------------


def test_payment_authorization_allows_valid(policy, account, instruction):
    d = policy.evaluate_payment_authorization(account, instruction, correlation_id="p1")
    assert d.permitted and d.outcome == "ALLOW"
    assert not d.failed


@pytest.mark.parametrize(
    "mutate, failed_condition",
    [
        (
            lambda a, i: a.update(status="PENDING_APPROVAL"),
            "ACCOUNT_STATUS_EQUALS_APPROVED",
        ),
        (lambda a, i: a.update(status="SUSPENDED"), "ACCOUNT_STATUS_EQUALS_APPROVED"),
        (
            lambda a, i: i.update(beneficiary_id="BEN-OTHER"),
            "BENEFICIARY_MATCHES_PAYMENT_INSTRUCTION",
        ),
        (
            lambda a, i: i.update(designated_account_id="DA-OTHER"),
            "DESIGNATED_ACCOUNT_MATCHES_PAYMENT_INSTRUCTION",
        ),
        (
            lambda a, i: i["account"].update(account_number_or_iban="999"),
            "DESIGNATED_ACCOUNT_MATCHES_PAYMENT_INSTRUCTION",
        ),
        (
            lambda a, i: i["account"].update(bank_name="Other Bank"),
            "DESIGNATED_ACCOUNT_MATCHES_PAYMENT_INSTRUCTION",
        ),
        (lambda a, i: i.update(currency="USD"), "CURRENCY_MATCHES_APPROVED_ACCOUNT"),
        (lambda a, i: i.update(payment_rail="SWIFT_GPI"), "PAYMENT_RAIL_IS_PERMITTED"),
        (lambda a, i: a.update(compliance_status="STALE"), "COMPLIANCE_STATUS_CURRENT"),
        (lambda a, i: a.update(hold=True), "NO_ACCOUNT_HOLD"),
        (lambda a, i: a.update(change_pending=True), "NO_ACCOUNT_CHANGE_PENDING"),
    ],
)
def test_payment_authorization_blocks_per_condition(
    policy, account, instruction, mutate, failed_condition
):
    mutate(account, instruction)
    d = policy.evaluate_payment_authorization(account, instruction)
    assert not d.permitted
    assert d.outcome == "BLOCK_PAYMENT"
    assert failed_condition in d.failed


def test_payment_authorization_compliance_hold_overrides(policy, account, instruction):
    # COMPLIANCE_HOLD_OVERRIDES_PAYMENT_APPROVAL even with status CURRENT.
    d = policy.evaluate_payment_authorization(
        account, instruction, {"compliance_hold": True}
    )
    assert not d.permitted
    assert "COMPLIANCE_STATUS_CURRENT" in d.failed


def test_payment_authorization_destination_field_not_checked_against_missing(
    policy, account, instruction
):
    # Bound fields absent from the instruction are not demanded — but the
    # account-number identifier itself always is.
    del instruction["account"]["account_holder_name"]
    d = policy.evaluate_payment_authorization(account, instruction)
    assert d.permitted

    del instruction["account"]["account_number_or_iban"]
    d = policy.evaluate_payment_authorization(account, instruction)
    assert not d.permitted
    assert "DESIGNATED_ACCOUNT_MATCHES_PAYMENT_INSTRUCTION" in d.failed


def test_payment_authorization_any_operator(policy, account, instruction):
    spec = _spec()
    spec["designated_account_approval_rules"]["payment_authorization_rule"][
        "operator"
    ] = "ANY"
    p = dap.DesignatedAccountPolicy(spec, clock=lambda: FIXED)
    account["status"] = "SUSPENDED"  # one condition fails, others pass
    d = p.evaluate_payment_authorization(account, instruction)
    assert d.permitted and d.outcome == "ALLOW"


def test_payment_authorization_unknown_condition_fails_closed(account, instruction):
    spec = _spec()
    spec["designated_account_approval_rules"]["payment_authorization_rule"][
        "conditions"
    ].append("SOME_FUTURE_CONDITION")
    p = dap.DesignatedAccountPolicy(spec, clock=lambda: FIXED)
    d = p.evaluate_payment_authorization(account, instruction)
    assert not d.permitted
    assert "SOME_FUTURE_CONDITION" in d.failed


# ---- account change controls ----------------------------------------------


def test_change_non_reapproval_field_allows(policy):
    d = policy.evaluate_account_change(["EMAIL", "PHONE"])
    assert d.permitted and d.outcome == "ALLOW"


@pytest.mark.parametrize(
    "field",
    [
        "ACCOUNT_HOLDER_NAME",
        "ACCOUNT_NUMBER",
        "IBAN",
        "BIC_SWIFT",
        "BANK",
        "BANK_COUNTRY",
        "CURRENCY",
        "BENEFICIAL_ACCOUNT_HOLDER",
        "WALLET_ADDRESS",
    ],
)
def test_change_reapproval_field_blocks(policy, field):
    d = policy.evaluate_account_change([field])
    assert not d.permitted
    assert d.outcome == "REAPPROVAL_REQUIRED"
    assert field in d.failed
    # Spec on_change actions are returned for the caller to execute.
    assert "SUSPEND_OLD_PAYMENT_DESTINATION" in d.required_actions
    assert "PRESERVE_OLD_ACCOUNT_AUDIT_HISTORY" in d.required_actions


def test_change_automatic_substitution_prohibited(policy):
    d = policy.evaluate_account_change(
        ["ACCOUNT_NUMBER"], {"automatic_substitution": True}
    )
    assert not d.permitted and d.outcome == "PROHIBITED"
    assert "AUTOMATIC_SUBSTITUTION_PROHIBITED" in d.failed


@pytest.mark.parametrize(
    "trigger",
    [
        "NEW_ACCOUNT_SHORTLY_BEFORE_LARGE_PAYMENT",
        "BENEFICIAL_OWNER_CHANGED",
        "BANK_COUNTRY_CHANGED",
        "PAYMENT_REDIRECT_REQUEST",
        "ACCOUNT_DETAILS_CHANGED_AFTER_PAYMENT_APPROVAL",
    ],
)
def test_high_risk_change_blocks_and_escalates(policy, trigger):
    d = policy.evaluate_account_change(["CURRENCY"], {"triggers": [trigger]})
    assert not d.permitted and d.outcome == "BLOCK_PAYMENT"
    assert trigger in d.failed
    assert "REQUIRE_INDEPENDENT_OUT_OF_BAND_VERIFICATION" in d.required_actions
    assert "REQUIRE_TREASURY_REAPPROVAL" in d.required_actions


# ---- payment lock ----------------------------------------------------------


def test_payment_lock_invalidates_approval(policy):
    d = policy.evaluate_post_approval_destination_change(
        payment_approved=True, destination_changed=True
    )
    assert not d.permitted
    assert d.outcome == "INVALIDATE_PAYMENT_APPROVAL"
    assert "REVALIDATE_AND_REAPPROVE_PAYMENT" in d.required_actions


def test_payment_lock_unchanged_allows(policy):
    d = policy.evaluate_post_approval_destination_change(
        payment_approved=True, destination_changed=False
    )
    assert d.permitted


# ---- expiry ----------------------------------------------------------------


def test_expired_account_blocks_new_payments(policy, account):
    account["status"] = "EXPIRED"
    d = policy.evaluate_expiry(account)
    assert not d.permitted and d.outcome == "BLOCK_NEW_PAYMENTS"


def test_expiry_flag_blocks(policy, account):
    account["approval_expired"] = True
    d = policy.evaluate_expiry(account)
    assert not d.permitted


def test_valid_account_expiry_allows(policy, account):
    assert policy.evaluate_expiry(account).permitted


# ---- reconciliation --------------------------------------------------------


def test_reconciliation_match(policy):
    d = policy.evaluate_reconciliation("7778979940", "7778979940")
    assert d.permitted and d.outcome == "MATCH"


def test_reconciliation_mismatch_raises_exception_actions(policy):
    d = policy.evaluate_reconciliation("0000000000", "7778979940")
    assert not d.permitted and d.outcome == "PAYMENT_EXCEPTION"
    for action in (
        "MARK_PAYMENT_EXCEPTION",
        "FREEZE_RELATED_SETTLEMENT",
        "PUBLISH_PAYMENT_ERROR",
        "PUBLISH_SETTLEMENT_ERROR",
    ):
        assert action in d.required_actions


# ---- audit + invariants -----------------------------------------------------


def test_missing_audit_fields(policy):
    record = {"designated_account_id": "DA-1", "correlation_id": "c1"}
    missing = policy.missing_audit_fields(record)
    assert "COMPLIANCE_RESULT" in missing
    assert "ACCOUNT_CHANGE_HISTORY" in missing
    assert "DESIGNATED_ACCOUNT_ID" not in missing
    assert "CORRELATION_ID" not in missing


def test_verify_invariants_fail_closed(policy):
    attest = {name: True for name in policy.hard_invariants}
    assert policy.verify_invariants(attest) == []
    del attest["PAYMENT_OPERATOR_CANNOT_REDIRECT_FUNDS"]
    violated = policy.verify_invariants(attest)
    assert violated == ["PAYMENT_OPERATOR_CANNOT_REDIRECT_FUNDS"]


def test_error_routing_never_silent(policy):
    routing = policy.error_routing
    assert routing["payment_errors"] == "korenet-payment-errors"
    assert policy.silent_failure_permitted is False


# ---- decision fabric ---------------------------------------------------------


def test_decisions_are_koreid_anchored_and_emitted(policy, account, instruction):
    events = []
    p = dap.DesignatedAccountPolicy(
        _spec(), clock=lambda: FIXED, event_sink=lambda s, b: events.append((s, b))
    )
    d = p.evaluate_payment_authorization(account, instruction, correlation_id="cid-1")
    assert d.id.startswith("DAPOL-") or "-" in d.id
    assert d.at == FIXED
    assert events and events[0][0] == "designated-account.payment-authorization"
    assert events[0][1]["correlation_id"] == "cid-1"
