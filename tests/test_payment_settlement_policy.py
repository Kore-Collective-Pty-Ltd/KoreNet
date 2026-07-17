"""Tests for KoreNation cash settlement terminology policy."""

from __future__ import annotations

from korenet_infrastructure.services.bank_documentation_generator import (
    BankDocumentContext,
    generate_deposit_slip_txt,
    generate_proof_of_payment_txt,
)
from datetime import datetime, timezone

from korenet_infrastructure.services.payment_settlement_policy import (
    BENEFICIARY_PARTY_LABEL,
    CHARGES_CODE,
    DEFAULT_SETTLEMENT_TYPE,
    FORBIDDEN_CUSTOMER_TERMS,
    SETTLEMENT_MODE,
    SETTLEMENT_NATURE,
    assert_no_credit_wording,
    normalize_charges_code,
    today_value_date,
)


def _fnb_ctx() -> BankDocumentContext:
    return BankDocumentContext(
        transaction_id="LBT-20260601-29900000",
        amount=29900000.0,
        currency="ZAR",
        bank_brand="FNB",
        uetr="0787cb5b-bd68-5964-a0cd-22959beeb41c",
        source_name="KORE COLLECTIVE PTY LTD",
        source_account="62792142095",
        beneficiary_name="ENLOPROX (PTY) LTD",
        beneficiary_account="62791811998",
    )


def test_policy_constants_locked():
    assert SETTLEMENT_NATURE == "CASH"
    assert SETTLEMENT_MODE == "CASH - FULLY COMPENSATED"
    assert "FULLY COMPENSATED" in DEFAULT_SETTLEMENT_TYPE


def test_pop_uses_cash_terminology():
    content = generate_proof_of_payment_txt(_fnb_ctx())
    assert BENEFICIARY_PARTY_LABEL in content
    assert SETTLEMENT_MODE in content
    assert "CREDITOR" not in content
    for term in FORBIDDEN_CUSTOMER_TERMS:
        assert term not in content.lower()


def test_deposit_slip_uses_cash_account_label():
    content = generate_deposit_slip_txt(_fnb_ctx())
    assert "Cash Account Posted" in content
    assert "credited" not in content.lower()


def test_pop_includes_sender_pays_and_today_dates():
    content = generate_proof_of_payment_txt(_fnb_ctx())
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    assert f"Value Date:           {today}" in content
    assert f"Execution Date:       {today}" in content
    assert f"Charges (F71A):       {CHARGES_CODE}" in content
    assert "SENDER pays all charges" in content


def test_charges_always_our():
    assert normalize_charges_code("BEN") == CHARGES_CODE
    assert normalize_charges_code("SHA") == CHARGES_CODE
    assert normalize_charges_code(None) == CHARGES_CODE


def test_assert_no_credit_wording_raises():
    try:
        assert_no_credit_wording("funds credited to account", context="test")
        raised = False
    except ValueError:
        raised = True
    assert raised
