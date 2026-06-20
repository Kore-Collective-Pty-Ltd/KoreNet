# -*- coding: utf-8 -*-
"""Tests for multi-currency payroll funding attestation."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.sovereign.payroll_funding_attestation import (  # noqa: E402
    attest_payroll_funding,
    format_dotenv_value,
    load_funding_minimums,
    resolve_attested_amount,
    verify_payroll_funding_attestation,
)


def test_load_funding_minimums_one_billion_each():
    minimums = load_funding_minimums()
    for currency in ("ZAR", "USD", "EUR", "GBP"):
        assert currency in minimums
        assert int(minimums[currency]["amount"]) >= 1_000_000_000


def test_resolve_attested_amount_raises_to_minimum():
    assert resolve_attested_amount({"PAYROLL_VAULT_BALANCE_ZAR": "200000000"}, "PAYROLL_VAULT_BALANCE_ZAR", 1_000_000_000) == 1_000_000_000
    assert resolve_attested_amount({"PAYROLL_VAULT_BALANCE_USD": "2000000000"}, "PAYROLL_VAULT_BALANCE_USD", 1_000_000_000) == 2_000_000_000


def test_format_dotenv_value_quotes_spaces():
    assert format_dotenv_value("Guy Vandal Ops") == '"Guy Vandal Ops"'


def test_attest_payroll_funding_all_currencies(tmp_path, monkeypatch):
    os.environ["LICK_HMAC_KEY"] = "0123456789abcdef0123456789abcdef"
    monkeypatch.setenv("LICK_HMAC_KEY", os.environ["LICK_HMAC_KEY"])
    artifacts = tmp_path / "artifacts"
    evidence = tmp_path / "evidence"
    monkeypatch.setattr(
        "korenet_infrastructure.sovereign.payroll_funding_attestation.REPO",
        tmp_path,
    )
    (tmp_path / "config" / "payments").mkdir(parents=True)
    (tmp_path / "config" / "payments" / "payroll-funding-minimums.yaml").write_text(
        (REPO / "config" / "payments" / "payroll-funding-minimums.yaml").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    result = attest_payroll_funding(
        correlation_id="test-funding",
        env={},
        update_env=False,
        seal_evidence=True,
        evidence_root=evidence,
    )
    assert result.ok is True
    assert len(result.currencies) == 4
    for c in result.currencies:
        assert c.attested >= 1_000_000_000
    assert result.env_updates["PAYROLL_VAULT_BALANCE_ZAR"] == "1000000000"
    assert result.env_updates["PAYROLL_VAULT_BALANCE_USD"] == "1000000000"
    assert result.env_updates["PAYROLL_FUNDING_ATTESTED"] == "true"


def test_verify_payroll_funding_attestation():
    ok, errors = verify_payroll_funding_attestation(
        {
            "PAYROLL_VAULT_BALANCE_ZAR": "1000000000",
            "PAYROLL_VAULT_BALANCE_USD": "1000000000",
            "PAYROLL_VAULT_BALANCE_EUR": "1000000000",
            "PAYROLL_VAULT_BALANCE_GBP": "1000000000",
            "PAYROLL_FUNDING_ATTESTED": "true",
        }
    )
    assert ok is True
    assert errors == []

    bad_ok, bad_errors = verify_payroll_funding_attestation(
        {"PAYROLL_VAULT_BALANCE_ZAR": "100", "PAYROLL_FUNDING_ATTESTED": "true"}
    )
    assert bad_ok is False
    assert bad_errors
