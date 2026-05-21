# -*- coding: utf-8 -*-
"""Tests for display-only payroll letter FX conversion."""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.sovereign.emergency_payroll_welcome import (  # noqa: E402
    build_welcome_letter_text,
)
from korenet_infrastructure.sovereign.payroll_letter_fx import (  # noqa: E402
    convert_usd_to_local,
    fmt_benefit_amount_display,
    get_usd_to_local_quote,
)


def test_usd_to_zar_conversion_uses_kore_oracle_rate():
    quote = get_usd_to_local_quote("ZAR")
    assert quote is not None
    assert quote.rate > 0
    local, q = convert_usd_to_local(200.0, "ZAR")
    assert q is not None
    assert local == round(200.0 * quote.rate, 2)


def test_usd_employee_no_conversion():
    local, quote = convert_usd_to_local(200.0, "USD")
    assert local == 200.0
    assert quote is None
    assert fmt_benefit_amount_display(200.0, "USD") == "$200.00 USD / month"


def test_zar_benefit_shows_local_not_symbol_swap():
    quote = get_usd_to_local_quote("ZAR")
    assert quote is not None
    display = fmt_benefit_amount_display(200.0, "ZAR", period="month")
    expected_local = round(200.0 * quote.rate, 2)
    assert f"R\u00a0{expected_local:,.2f} ZAR" in display
    assert "USD 200.00" in display
    assert f"{quote.rate:,.4f} ZAR/USD" in display
    assert display != "R\u00a0200.00 ZAR / month"


def test_welcome_letter_includes_fx_disclosure_for_zar():
    profile = {
        "employee": {
            "employee_id": "EMP-TEST",
            "full_name": "Test Employee",
            "currency": "ZAR",
            "position": "Engineer",
            "department": "KoreNet",
        },
        "benefits": [
            {
                "scheme_code": "HOME-OFFICE",
                "name": "Home Office Allowance",
                "category": "ALLOWANCE",
                "value_type": "MONTHLY",
                "effective_value_usd": 200.0,
            }
        ],
        "card_loads": [
            {
                "employee_id": "EMP-TEST",
                "load_ref": "LOAD-1",
                "card_scheme": "KOREONE-BLACK",
                "card_form": "PHYSICAL",
                "card_number": "4916205597693613",
                "card_cvv": "591",
                "card_expiry_mmyy": "1133",
                "amount_usd": 5000000.0,
            },
            {
                "employee_id": "EMP-TEST",
                "load_ref": "LOAD-2",
                "parent_load_ref": "LOAD-1",
                "card_scheme": "KOREONE-BLACK-VIRTUAL",
                "card_form": "VIRTUAL",
                "card_number": "4917882143961923",
                "card_cvv": "964",
                "card_expiry_mmyy": "1133",
                "amount_usd": 5000000.0,
            },
        ],
    }
    text = build_welcome_letter_text(profile, employee_id="EMP-TEST")
    quote = get_usd_to_local_quote("ZAR")
    assert quote is not None
    local = round(200.0 * quote.rate, 2)
    assert f"R\u00a0{local:,.2f} ZAR" in text
    assert "Display only" in text
    assert "Home Office Allowance" in text
