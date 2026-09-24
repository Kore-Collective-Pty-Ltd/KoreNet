# -*- coding: utf-8 -*-
"""Payroll amount currency handling (CRM salary_usd vs FX)."""

from __future__ import annotations

import os

from korenet_infrastructure.sovereign.payroll_letter_fx import amount_to_payroll_currency


def test_zar_salary_not_converted_from_usd_by_default(monkeypatch):
    monkeypatch.delenv("KORENET_PAYROLL_AMOUNTS_ARE_USD", raising=False)
    local, quote = amount_to_payroll_currency(5_350_770.0, "ZAR")
    assert local == 5_350_770.0
    assert quote is None


def test_zar_salary_converted_when_amounts_are_usd(monkeypatch):
    monkeypatch.setenv("KORENET_PAYROLL_AMOUNTS_ARE_USD", "true")
    local, quote = amount_to_payroll_currency(1000.0, "ZAR")
    assert local > 1000.0
    assert quote is not None


def test_usd_salary_unchanged(monkeypatch):
    monkeypatch.delenv("KORENET_PAYROLL_AMOUNTS_ARE_USD", raising=False)
    local, quote = amount_to_payroll_currency(5000.0, "USD")
    assert local == 5000.0
    assert quote is None
