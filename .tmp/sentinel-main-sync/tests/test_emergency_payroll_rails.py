# -*- coding: utf-8 -*-
"""Unit tests for emergency payroll rail selection (ZA local = RTGS over SAMOS T+0)."""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import types

_infra = types.ModuleType("korenet_infrastructure")
_infra.__path__ = [str(REPO / "korenet_infrastructure")]
_sovereign = types.ModuleType("korenet_infrastructure.sovereign")
_sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
sys.modules.setdefault("korenet_infrastructure", _infra)
sys.modules["korenet_infrastructure.sovereign"] = _sovereign

from korenet_infrastructure.sovereign.emergency_payroll_rails import (  # noqa: E402
    RAIL_SAMOS_RTGS,
    RAIL_SWIFT_MX,
    build_samos_rtgs_payload,
    is_za_domestic_rail,
    resolve_payroll_rail,
    split_roster_by_channel,
)


def test_za_local_defaults_to_samos_rtgs():
    emp = {
        "beneficiaryId": "EMP-ZA-1",
        "amount": 15000.0,
        "currency": "ZAR",
        "country": "ZA",
        "destinationAccountNumber": "1234567890",
    }
    assert resolve_payroll_rail(emp) == RAIL_SAMOS_RTGS
    assert is_za_domestic_rail(RAIL_SAMOS_RTGS)


def test_international_usd_uses_swift_mx():
    emp = {
        "beneficiaryId": "EMP-US-1",
        "amount": 5000.0,
        "currency": "USD",
        "country": "US",
        "bic": "CHASUS33",
        "destinationAccountNumber": "987654321",
    }
    assert resolve_payroll_rail(emp) == RAIL_SWIFT_MX


def test_rtgs_hint_maps_to_samos_rtgs():
    emp = {
        "beneficiaryId": "EMP-ZA-2",
        "amount": 1.0,
        "currency": "ZAR",
        "country": "ZA",
        "rail": "RTGS",
        "destinationAccountNumber": "111",
    }
    assert resolve_payroll_rail(emp) == RAIL_SAMOS_RTGS


def test_build_samos_rtgs_payload_metadata():
    emp = {
        "beneficiaryId": "EMP-ZA-3",
        "amount": 2500.0,
        "currency": "ZAR",
        "destinationAccountNumber": "62000012345",
        "destinationAccountHolder": "Jane Doe",
        "bic": "SBZAZAJJ",
    }
    payload = build_samos_rtgs_payload(
        emp,
        "RTGS-SAMOS-BATCH-TEST",
        "EPR-RB-TEST",
        source_account="62792142095",
        source_holder="The 4one7 Movement NPO",
        source_ssi="KORE-FNB-TREASURY-ZAR-001",
        source_bic="FIRNZAJJ",
    )
    assert payload["rail"] == RAIL_SAMOS_RTGS
    assert payload["transferType"] == "RTGS"
    assert payload["clearingSystem"] == "SAMOS"
    assert payload["network"] == "SAMOS"
    assert payload["settlementCycle"] == "T+0"
    assert payload["settlementMethod"] == "RTGS"
    assert payload["currency"] == "ZAR"
    assert payload["valueDate"] == "T+0"
    assert payload["destinationBankBic"] == "SBZAZAJJ"


def test_split_roster_groups_za_under_samos_rtgs():
    roster = {
        "employees": [
            {
                "beneficiaryId": "EMP-ZA",
                "amount": 100.0,
                "currency": "ZAR",
                "country": "ZA",
                "destinationAccountNumber": "1",
            },
            {
                "beneficiaryId": "EMP-US",
                "amount": 200.0,
                "currency": "USD",
                "country": "US",
                "bic": "CHASUS33",
                "destinationAccountNumber": "2",
            },
        ]
    }
    za, intl, iban_amd = split_roster_by_channel(roster)
    assert len(za) == 1
    assert len(intl) == 1
    assert len(iban_amd) == 0
    assert resolve_payroll_rail(za[0]) == RAIL_SAMOS_RTGS
