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
    # W18-UPSTREAM-FAB: no rail/ledger/bank evidence is consulted, so the
    # record fails closed UNCONFIRMED / is_final=False until upstream
    # evidence exists. The certificate id is still minted for the record.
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
    assert rec.status == "UNCONFIRMED"
    assert rec.is_final is False
    assert rec.settlement_finality == "UNCONFIRMED"
    assert rec.core_status == "UNCONFIRMED"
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
    # W18-UPSTREAM-FAB: credit line + tokens are still self-issued, but the
    # aggregate ok flag fails closed because finality is UNCONFIRMED.
    assert result["ok"] is False
    assert result["finality"]["isFinal"] is False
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
    # W18-UPSTREAM-FAB: every record is UNCONFIRMED, so the batch fails
    # closed — ok=False and settledCount=0 while total still counts rows.
    assert summary["ok"] is False
    assert summary["settledCount"] == 0
    assert summary["total"] == 2
