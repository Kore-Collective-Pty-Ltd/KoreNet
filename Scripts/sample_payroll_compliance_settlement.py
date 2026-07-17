#!/usr/bin/env python3
"""Sample compliance payroll run: employee net payments + SARS authority payment with PRN."""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.sovereign.payroll_compliance_settlement import (  # noqa: E402
    Emp201Reference,
    EmployeePayrollLine,
    build_payroll_settlement,
    resolve_paying_account,
)


def main() -> int:
    paying = resolve_paying_account(
        {
            "vault_id": "FNB_ZAR_NOMFC_PRIMARY",
            "name": "KORE COLLECTIVE (PTY) LTD",
            "jurisdiction": "ZA",
            "currency": "ZAR",
            "account_number": "62792142095",
            "employer_of_record": "KORE COLLECTIVE (PTY) LTD",
        }
    )
    settlement = build_payroll_settlement(
        [
            EmployeePayrollLine(
                employee_id="EMP-DEMO-001",
                full_name="Demo Employee",
                gross_earnings=Decimal("1000"),
                currency="ZAR",
                destination_account="1234567890",
                tax_overrides={"PAYE": Decimal("200")},
            )
        ],
        paying,
        period="2026-05",
        run_id="PR-DEMO-202605",
        emp201=Emp201Reference(prn="PRN-202605-DEMO-0001", period="2026-05"),
    )
    print(json.dumps(settlement.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
