# -*- coding: utf-8 -*-
"""Tests for payroll M1 token reconciliation."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from korenet_infrastructure.sovereign.payroll_finality_credit import (
    ensure_payroll_finality_and_credit,
    morgan_stanley_accounts_activated,
    resolve_bank_profile,
)
from korenet_infrastructure.sovereign.payroll_m1_token_reconciliation import (
    reconcile_employee_m1_tokens,
    reconcile_from_pack_index,
    reconcile_full_payroll_fleet,
)


def test_morgan_stanley_profile_when_activated(monkeypatch):
    monkeypatch.setenv("MS_ACCOUNTS_ACTIVATED", "true")
    assert morgan_stanley_accounts_activated() is True
    profile = resolve_bank_profile(currency="USD")
    assert profile["bankId"] == "MORGAN_STANLEY_USD"
    assert profile["swift"] == "MSNYUS33"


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


def test_reconcile_full_payroll_fleet(tmp_path: Path, monkeypatch):
    last_run = tmp_path / "last-run.json"
    last_run.write_text(
        json.dumps(
            {
                "6_runbook_id": "EPR-TEST",
                "4_employee_payment_summary": [
                    {
                        "beneficiary_id": "EMP-001",
                        "amount": 1000.0,
                        "currency": "USD",
                        "status": "SETTLED",
                        "rail": "SWIFT_MX",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    registry = tmp_path / "registry.json"
    registry.write_text(
        json.dumps(
            {
                "lastImport": {
                    "batchId": "IMP-TEST",
                    "employees": [
                        {
                            "beneficiaryId": "EMP-NEW-1",
                            "destinationAccountHolder": "New Hire",
                            "amount": 5000.0,
                            "currency": "ZAR",
                            "country": "ZA",
                        }
                    ],
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("MS_ACCOUNTS_ACTIVATED", "true")
    summary = reconcile_full_payroll_fleet(
        correlation_id="corr-fleet",
        period="2026-06",
        last_run_path=last_run,
        registry_path=registry,
    )
    assert summary["employeeCount"] == 2
    assert summary["baselineSettledCount"] == 1
    assert summary["newlyImportedCount"] == 1
    assert summary["morganStanleyAccountsActivated"] is True
    usd_rows = [r for r in summary["rows"] if r["currency"] == "USD"]
    assert usd_rows[0]["creditLineId"]
