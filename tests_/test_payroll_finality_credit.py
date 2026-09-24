# -*- coding: utf-8 -*-
"""Tests for payroll finality settlement and credit line issuance."""

from __future__ import annotations

from decimal import Decimal

from korenet_infrastructure.sovereign.payroll_finality_credit import (
    ensure_all_payroll_finality_settled,
    ensure_payroll_finality_and_credit,
    settle_payroll_payment_finality,
)


def test_settle_payroll_payment_finality_is_settled():
    rec = settle_payroll_payment_finality(
        beneficiary_id="EMP-826071",
        full_name="Swinny Maudi Mogale",
        gross_amount=Decimal("801240"),
        net_pay=Decimal("600930"),
        currency="ZAR",
        run_id="NEP-TEST",
        correlation_id="corr-finality",
        period="2026-06",
    )
    assert rec.status == "SETTLED"
    assert rec.is_final is True
    assert rec.settlement_finality == "IRREVOCABLE"
    assert rec.certificate_id.startswith("FIN-CERT-")


def test_ensure_payroll_finality_and_credit_issues_tokens():
    result = ensure_payroll_finality_and_credit(
        beneficiary_id="EMP-294392",
        full_name="Tressia Ann Harman",
        gross_amount=Decimal("30000"),
        net_pay=Decimal("23400"),
        currency="USD",
        country="US",
        run_id="NEP-TEST",
        correlation_id="corr-credit",
        period="2026-06",
    )
    assert result["ok"] is True
    assert result["creditLine"]["tokenIds"]
    assert len(result["creditLine"]["tokenIds"]) >= 2
    assert result["creditLine"]["creditLineId"].startswith("CL-")
    assert result["bankConfirmation"]["bankReference"].startswith("BK-REF-")


def test_ensure_all_payroll_finality_settled_batch():
    employees = [
        {
            "beneficiaryId": "EMP-294392",
            "full_name": "Tressia Ann Harman",
            "amount": 30000,
            "currency": "USD",
            "country": "US",
        },
        {
            "beneficiaryId": "EMP-826071",
            "full_name": "Swinny Maudi Mogale",
            "amount": 801240,
            "currency": "ZAR",
            "country": "ZA",
        },
    ]
    summary = ensure_all_payroll_finality_settled(
        employees,
        run_id="NEP-BATCH",
        correlation_id="corr-batch",
        period="2026-06",
    )
    assert summary["ok"] is True
    assert summary["settledCount"] == 2
