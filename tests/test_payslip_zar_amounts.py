# -*- coding: utf-8 -*-
"""ZAR payroll employees must not inflate amounts via USD FX."""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CRM = REPO / "services" / "crm-portal"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(CRM))

from kore_collective_payslip import build_payslip_context  # noqa: E402
from payroll_sovereign_policy import compute_payslip_statutory_deductions  # noqa: E402


def test_david_ford_scale_gross_not_99m(monkeypatch):
    monkeypatch.delenv("KORENET_PAYROLL_AMOUNTS_ARE_USD", raising=False)
    monkeypatch.setenv("KORENET_PAYROLL_TAX_ON_NET_RATE", "1.00")
    profile = {
        "employee": {
            "employee_id": "EMP-002",
            "full_name": "David Andrew Ford",
            "salary_usd": 5_350_770.0,
            "currency": "ZAR",
        },
        "benefits": [
            {
                "name": "Pension",
                "value_type": "PCT_SALARY",
                "pct_salary": 10,
            }
        ],
    }
    funding = {
        "jurisdiction": "ZA",
        "employer_of_record": "KORE COLLECTIVE (PTY) LTD",
        "currency": "ZAR",
    }
    rows, summary = compute_payslip_statutory_deductions(profile, funding_vault=funding)
    ctx = build_payslip_context(
        profile,
        funding={"exists": True, **funding},
        pay_run={"statutory_deductions": rows, "compliance_summary": summary},
        statutory_deductions=rows,
    )
    gross = float(summary["gross_local"])
    assert gross < 20_000_000
    assert "99,156" not in ctx["gross_total"]
    assert "10,701,540.00" in ctx["gross_total"]
    assert "5,350,770.00" in ctx["net_pay"]
    assert "5,350,770.00" in ctx["total_deductions"]
