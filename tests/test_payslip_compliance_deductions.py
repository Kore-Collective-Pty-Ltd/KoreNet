# -*- coding: utf-8 -*-
"""Payslip gross / statutory deductions / net integrity."""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CRM = REPO / "services" / "crm-portal"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(CRM))

from kore_collective_payslip import build_payslip_context  # noqa: E402
from payroll_sovereign_policy import compute_payslip_statutory_deductions  # noqa: E402


def test_payslip_shows_gross_minus_paye_equals_net():
    profile = {
        "employee": {
            "employee_id": "EMP-PS-1",
            "full_name": "Payslip Test",
            "salary_usd": 1000.0,
            "currency": "ZAR",
            "tax_overrides": {"PAYE": 200},
        },
        "benefits": [],
    }
    funding = {
        "jurisdiction": "ZA",
        "employer_of_record": "KORE COLLECTIVE (PTY) LTD",
        "currency": "ZAR",
    }
    rows, _ = compute_payslip_statutory_deductions(profile, funding_vault=funding)
    ctx = build_payslip_context(
        profile,
        funding={"exists": True, **funding},
        pay_run={"statutory_deductions": rows},
        statutory_deductions=rows,
    )
    assert ctx["net_pay"]
    assert "800" in ctx["net_pay"] or "800.00" in ctx["net_pay"]
