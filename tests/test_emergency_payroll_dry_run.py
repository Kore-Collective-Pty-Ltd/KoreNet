"""Tests for the emergency payroll DRY-RUN simulator (submits nothing)."""

from __future__ import annotations

import json
from decimal import Decimal
from types import SimpleNamespace

import pytest

from Scripts.emergency_payroll_dry_run import (
    CONFIRMATION_PHRASE,
    EXECUTION_MODE,
    RAIL_FEDWIRE,
    RAIL_SA_EFT,
    RAIL_SWIFT_MX,
    PaymentOutcome,
    RailPolicyError,
    RunContext,
    SimulatedTreasury,
    _gate,
    classify_rail,
    process_payment,
)


def _ctx(balance: str = "100000000.00", generate_docs: bool = False) -> RunContext:
    treasury = SimulatedTreasury("Morgan Stanley Treasury", "SIM-MS", Decimal(balance))
    return RunContext(
        treasury=treasury,
        tax_rate=Decimal("0.50"),
        output_dir=None,  # only used when generate_docs is True
        period_label="May 2026",
        primary_entity="Kore Collective (Pty) Ltd",
        primary_vault="SIM-VAULT",
        corridor_vault="SIM-CORRIDOR",
        result=SimpleNamespace(
            runbook_id="EPR-T",
            audit_reference="AUD-T",
            korechain_anchor="ANCHOR-T",
            pasa_batch_reference="PASA-T",
            iban_amd_batch_reference="IBAN-T",
            swift_mx_batch_reference="SWIFT-T",
        ),
        generate_docs=generate_docs,
    )


def test_execution_mode_is_simulation():
    assert EXECUTION_MODE == "SIMULATION"


@pytest.mark.parametrize(
    "emp,expected",
    [
        ({"beneficiaryId": "US", "country": "US", "currency": "USD"}, RAIL_FEDWIRE),
        ({"beneficiaryId": "ZA", "country": "ZA", "currency": "ZAR"}, RAIL_SA_EFT),
        ({"beneficiaryId": "GB", "country": "GB", "currency": "GBP"}, RAIL_SWIFT_MX),
        ({"beneficiaryId": "DE", "country": "DE", "currency": "EUR"}, RAIL_SWIFT_MX),
    ],
)
def test_classify_rail_hard_rules(emp, expected):
    assert classify_rail(emp) == expected


def test_pasa_rejected_for_non_rsa():
    with pytest.raises(RailPolicyError):
        classify_rail(
            {"beneficiaryId": "DE", "country": "DE", "currency": "EUR", "rail": "PASA"}
        )


def test_pasa_allowed_for_rsa():
    assert (
        classify_rail(
            {"beneficiaryId": "ZA", "country": "ZA", "currency": "ZAR", "rail": "PASA"}
        )
        == RAIL_SA_EFT
    )


def test_funding_validation_and_tax_line():
    ctx = _ctx()
    emp = {
        "beneficiaryId": "EMP-1",
        "destinationAccountHolder": "Sim Person",
        "country": "US",
        "currency": "USD",
        "nett": 1000.00,
        "bankAccountNumber": "0000001234567",
    }
    out = process_payment(emp, ctx, "RUN-1")
    assert out.status == "SIMULATED_SETTLED"
    assert out.rail == RAIL_FEDWIRE
    assert out.nett == "1000.00"
    assert out.tax == "500.00"  # 50% of NETT
    assert out.funding_required == "1500.00"
    assert out.masked_account.endswith("4567")
    assert "0000001234567" not in out.masked_account  # account is masked
    assert ctx.treasury.balance == Decimal("99998500.00")


def test_funding_declined_no_fallback():
    ctx = _ctx(balance="100.00")
    emp = {"beneficiaryId": "EMP-2", "country": "US", "currency": "USD", "nett": 1000.0}
    out = process_payment(emp, ctx, "RUN-2")
    assert out.status == "FUNDING_DECLINED"
    assert out.bank_reference == ""
    assert ctx.treasury.balance == Decimal("100.00")  # nothing reserved


def test_payment_failure_is_isolated():
    ctx = _ctx()
    bad = {
        "beneficiaryId": "EMP-BAD",
        "country": "DE",
        "currency": "EUR",
        "rail": "PASA",
        "nett": 1.0,
    }
    out = process_payment(bad, ctx, "RUN-3")
    assert out.status == "POLICY_REJECTED"
    assert isinstance(out, PaymentOutcome)
    # treasury untouched for a rejected payment
    assert ctx.treasury.balance == Decimal("100000000.00")


def test_gate_rejects_wrong_phrase():
    assert _gate(SimpleNamespace(confirmation_phrase="wrong")) is False


def test_gate_accepts_exact_phrase():
    assert _gate(SimpleNamespace(confirmation_phrase=CONFIRMATION_PHRASE)) is True


def test_audit_lines_contain_no_full_account_number():
    ctx = _ctx()
    emp = {
        "beneficiaryId": "EMP-4",
        "country": "ZA",
        "currency": "ZAR",
        "nett": 5000.0,
        "bankAccountNumber": "0000004110296",
    }
    out = process_payment(emp, ctx, "RUN-4")
    blob = json.dumps(out.audit_lines)
    assert "0000004110296" not in blob
