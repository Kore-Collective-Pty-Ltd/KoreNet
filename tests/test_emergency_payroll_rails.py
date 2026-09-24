# -*- coding: utf-8 -*-
"""Unit tests for emergency payroll rail selection (ZA local = PASA; sender pays; value today)."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import pytest

TEST_UETR = "11111111-1111-4111-8111-111111111111"

from korenet_infrastructure.sovereign.emergency_payroll_rails import (  # noqa: E402
    RAIL_PASA,
    RAIL_SAMOS_RTGS,
    RAIL_SWIFT_MX,
    build_pasa_payload,
    build_samos_rtgs_payload,
    build_swift_mx_payload,
    is_za_domestic_rail,
    payroll_charge_instruction,
    payroll_execution_dates,
    resolve_payroll_rail,
    split_roster_by_channel,
)


def test_za_local_defaults_to_pasa():
    emp = {
        "beneficiaryId": "EMP-ZA-1",
        "amount": 15000.0,
        "currency": "ZAR",
        "country": "ZA",
        "destinationAccountNumber": "1234567890",
    }
    assert resolve_payroll_rail(emp) == RAIL_PASA
    assert is_za_domestic_rail(RAIL_PASA)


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


def test_payroll_charge_instruction_sender_pays():
    charges = payroll_charge_instruction()
    assert charges["chargeBearer"] == "DEBT"
    assert charges["feeBearer"] == "OUR"
    assert charges["senderPaysFullValue"] is True


def test_payroll_execution_dates_today():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    dates = payroll_execution_dates()
    assert dates["valueDate"] == today
    assert dates["executionDate"] == today
    assert dates["settlementCycle"] == "T+0"


def test_build_pasa_payload_sender_pays_value_today():
    emp = {
        "beneficiaryId": "EMP-ZA-3",
        "uetr": TEST_UETR,
        "amount": 2500.0,
        "currency": "ZAR",
        "destinationAccountNumber": "62000012345",
        "destinationAccountHolder": "Jane Doe",
        "bic": "SBZAZAJJ",
    }
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    payload = build_pasa_payload(
        emp,
        "PASA-BATCH-TEST",
        "EPR-RB-TEST",
        source_account="62792142095",
        source_holder="The 4one7 Movement NPO",
        source_ssi="KORE-FNB-TREASURY-ZAR-001",
        source_bic="FIRNZAJJ",
    )
    assert payload["rail"] == RAIL_PASA
    assert payload["clearingSystem"] == "PASA"
    assert payload["valueDate"] == today
    assert payload["executionDate"] == today
    assert payload["chargeBearer"] == "DEBT"
    assert payload["senderPaysFullValue"] is True
    assert payload["destinationBankBic"] == "SBZAZAJJ"
    assert payload["uetr"] == TEST_UETR


def test_build_samos_rtgs_payload_legacy_sender_pays_today():
    emp = {
        "beneficiaryId": "EMP-ZA-4",
        "amount": 2500.0,
        "currency": "ZAR",
        "destinationAccountNumber": "62000012345",
        "destinationAccountHolder": "Jane Doe",
        "bic": "SBZAZAJJ",
    }
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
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
    assert payload["clearingSystem"] == "SAMOS"
    assert payload["valueDate"] == today
    assert payload["executionDate"] == today
    assert payload["chargeBearer"] == "DEBT"
    assert payload["destinationBankBic"] == "SBZAZAJJ"


def test_build_swift_mx_payload_sender_pays_value_today():
    emp = {
        "beneficiaryId": "EMP-US-2",
        "uetr": TEST_UETR,
        "amount": 5000.0,
        "currency": "USD",
        "country": "US",
        "bic": "CHASUS33",
        "destinationAccountNumber": "987654321",
        "destinationAccountHolder": "John Smith",
    }
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    payload = build_swift_mx_payload(
        emp,
        "SWIFT-BATCH-TEST",
        "EPR-RB-TEST",
        source_holder="The 4one7 Movement NPO",
        source_ssi="KORE-FNB-TREASURY-USD-001",
        source_bic="FIRNZAJJ",
    )
    assert payload["rail"] == RAIL_SWIFT_MX
    assert payload["ChrgBr"] == "DEBT"
    assert payload["valueDate"] == today
    assert payload["executionDate"] == today
    assert payload["senderPaysFullValue"] is True
    assert payload["uetr"] == TEST_UETR


@pytest.mark.parametrize("builder", [build_pasa_payload, build_swift_mx_payload])
def test_payload_rejects_missing_original_uetr(builder):
    source = {
        "source_holder": "Test Source",
        "source_ssi": "TEST-SSI",
        "source_bic": "TESTZAJJ",
    }
    if builder is build_pasa_payload:
        source["source_account"] = "test-source-account"
    with pytest.raises(ValueError, match="UETR"):
        builder({"amount": 1, "currency": "ZAR"}, "TEST-BATCH", "TEST-RUNBOOK", **source)


def test_split_roster_groups_za_under_pasa():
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
    assert resolve_payroll_rail(za[0]) == RAIL_PASA
