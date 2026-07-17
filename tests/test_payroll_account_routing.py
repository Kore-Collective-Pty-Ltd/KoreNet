# -*- coding: utf-8 -*-
"""Payroll currency/account routing for USD employees."""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CRM_PORTAL = REPO / "services" / "crm-portal"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(CRM_PORTAL))

import types

_infra = types.ModuleType("korenet_infrastructure")
_infra.__path__ = [str(REPO / "korenet_infrastructure")]
_sovereign = types.ModuleType("korenet_infrastructure.sovereign")
_sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
sys.modules.setdefault("korenet_infrastructure", _infra)
sys.modules["korenet_infrastructure.sovereign"] = _sovereign

from korenet_infrastructure.sovereign.emergency_payroll_crm import (  # noqa: E402
    crm_payroll_row_to_roster_line,
)
from korenet_infrastructure.sovereign.emergency_payroll_rails import (  # noqa: E402
    build_swift_mx_payload,
    resolve_payroll_destination_account,
)


def test_smith_philip_usd_account_not_ssi_ref():
    row = {
        "employee_id": "EMP-494692",
        "full_name": "Smith Phillippus Lodewyk Jacobus",
        "salary_usd": 52300.0,
        "currency": "USD",
        "account_number": "9030028229428",
        "swift_bic": "SBICUGKX",
        "bank_name": "Stanbic Bank Uganda Limited",
    }
    line = crm_payroll_row_to_roster_line(row)
    assert line["currency"] == "USD"
    assert line["destinationAccountNumber"] == "9030028229428"
    assert resolve_payroll_destination_account(line) == "9030028229428"


def test_swift_mx_payload_uses_employee_account_not_ssi():
    emp = {
        "beneficiaryId": "EMP-494692",
        "amount": 52300.0,
        "currency": "USD",
        "destinationAccountNumber": "9030028229428",
        "destinationAccountHolder": "Smith Phillippus Lodewyk Jacobus",
        "bic": "SBICUGKX",
        "ssiRef": "KORE-EMP-EMP-494692",
    }
    payload = build_swift_mx_payload(
        emp,
        "BATCH-1",
        "EPR-RB-TEST",
        source_holder="The 4one7 Movement NPO",
        source_ssi="FNB_ZAR_NOMFC_PRIMARY",
        source_bic="FIRNZAJJ",
        source_account_number="62792142095",
    )
    assert payload["beneficiaryAccount"] == "9030028229428"
    assert payload["beneficiaryAccount"] != emp["ssiRef"]
    assert payload["senderAccountNumber"] == "62792142095"


def test_select_payroll_currency_account_prefers_usd_over_ugx():
    from payroll_sovereign_policy import select_payroll_currency_account

    emp = {
        "employee_id": "EMP-494692",
        "currency": "USD",
        "account_number": "9030011111111",
    }
    linked = [
        {"account_number": "9030011111111", "currency": "UGX", "is_primary": True},
        {"account_number": "9030028229428", "currency": "USD", "is_primary": False},
    ]
    assert select_payroll_currency_account(emp, linked) == "9030028229428"


def test_payslip_usd_source_is_treasury_not_beneficiary():
    from kore_collective_payslip import (
        KORE_PAYROLL_USD_SOURCE_ACCOUNT,
        build_payslip_context,
    )

    profile = {
        "employee": {
            "employee_id": "EMP-494692",
            "full_name": "Smith Phillippus Lodewyk Jacobus",
            "currency": "USD",
            "account_number": "9030028229428",
            "salary_usd": 52300.0,
        },
        "benefits": [],
    }
    ctx = build_payslip_context(profile)
    assert ctx["from_account"] == "62792142095"
    assert ctx["to_account"] == "9030028229428"
    assert KORE_PAYROLL_USD_SOURCE_ACCOUNT == "62792142095"


def test_ssi_ref_is_not_destination_account():
    emp = {
        "beneficiaryId": "EMP-X",
        "currency": "USD",
        "destinationAccountNumber": "KORE-EMP-EMP-X",
        "ssiRef": "KORE-EMP-EMP-X",
    }
    assert resolve_payroll_destination_account(emp) == ""
