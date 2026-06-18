# -*- coding: utf-8 -*-
"""Tests for payroll M1 token reconciliation."""

from __future__ import annotations

from decimal import Decimal

from korenet_infrastructure.sovereign.payroll_finality_credit import (
    confirm_credit_line_with_bank_reference,
    ensure_payroll_finality_and_credit,
)
from korenet_infrastructure.sovereign.payroll_m1_token_reconciliation import (
    reconcile_employee_m1_tokens,
    reconcile_from_pack_index,
)


def test_confirm_credit_line_with_bank_reference():
    result = ensure_payroll_finality_and_credit(
        beneficiary_id="EMP-826071",
        full_name="Swinny Maudi Mogale",
        gross_amount=Decimal("801240"),
        net_pay=Decimal("600930"),
        currency="ZAR",
        country="ZA",
        run_id="NEP-TEST",
        correlation_id="corr-bank-confirm",
        period="2026-06",
    )
    conf = result["bankConfirmation"]
    assert conf["bankReference"].startswith("BK-REF-")
    assert conf["confirmationId"].startswith("CLCONF-")
    assert "STAMPED AND SEALED" in conf["bankStamp"]
    assert conf["sovereignSeal"]["status"] == "STAMPED_AND_SEALED"


def test_reconcile_employee_m1_tokens_matched():
    base = ensure_payroll_finality_and_credit(
        beneficiary_id="EMP-294392",
        full_name="Tressia Ann Harman",
        gross_amount=Decimal("30000"),
        net_pay=Decimal("23400"),
        currency="USD",
        country="US",
        run_id="NEP-UNIT",
        correlation_id="corr-m1",
        period="2026-06",
    )
    row = reconcile_employee_m1_tokens(
        employee_id="EMP-294392",
        full_name="Tressia Ann Harman",
        gross_amount=Decimal("30000"),
        net_pay=Decimal("23400"),
        currency="USD",
        finality=base["finality"],
        credit_line=base["creditLine"],
        bank_confirmation=base["bankConfirmation"],
    )
    assert row["status"] == "MATCHED"
    assert row["availableM1"] == 23400.0
    assert row["bankReference"].startswith("BK-REF-")


def test_reconcile_from_pack_index():
    pack_index = {
        "runId": "NEP-UNIT",
        "correlationId": "corr-pack",
        "period": "2026-06",
        "packs": [
            {
                "beneficiaryId": "EMP-294392",
                "fullName": "Tressia Ann Harman",
                "amount": 30000,
                "currency": "USD",
            }
        ],
        "finalitySettlement": {
            "results": [
                ensure_payroll_finality_and_credit(
                    beneficiary_id="EMP-294392",
                    full_name="Tressia Ann Harman",
                    gross_amount=Decimal("30000"),
                    net_pay=Decimal("23400"),
                    currency="USD",
                    country="US",
                    run_id="NEP-UNIT",
                    correlation_id="corr-pack",
                    period="2026-06",
                )
            ]
        },
    }
    summary = reconcile_from_pack_index(pack_index)
    assert summary["employeeCount"] == 1
    assert summary["matchedCount"] == 1
