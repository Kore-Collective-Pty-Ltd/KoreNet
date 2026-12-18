# W20-BOOL truthNote: STAMPED_SEALED/STAMPED_AND_SEALED/STAMPED & SEALED
# literals renamed to SELF_SEALED / SELF-SEALED (LOCAL) - the seal is a
# locally computed synthetic hash, not bank/authority stamp evidence.
# -*- coding: utf-8 -*-
"""Tests for sovereign credit-line confirmations."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from korenet_infrastructure.sovereign.sovereign_credit_line_confirmation import (
    SOVEREIGN_SEAL_AUTHORITIES,
    SovereignPaymentSpec,
    build_sovereign_seal_stack,
    generate_sovereign_confirmation_pack,
    generate_sovereign_credit_line_confirmation,
)


def test_build_sovereign_seal_stack_has_nine_authorities():
    stack = build_sovereign_seal_stack(confirmation_id="CLCONF-TEST-001", bank_ref="BK-REF-TEST123")
    assert stack["authorityCount"] == len(SOVEREIGN_SEAL_AUTHORITIES)
    assert stack["status"] == "SELF_SEALED"
    codes = {row["authorityCode"] for row in stack["authorities"]}
    assert "OMEGA777" in codes
    assert "ETERNAL_GATEWAY" in codes
    assert "SUPREME_SATOSHI" in codes


def test_generate_sovereign_credit_line_confirmation_citibank(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("PAYROLL_USD_CORRESPONDENT", "citibank")
    spec = SovereignPaymentSpec(
        payment_id="PAPPAS-TEST",
        beneficiary_id="PAY-PAPPAS-TEST",
        beneficiary_name="E. Pappas",
        amount=Decimal("250000000"),
        currency="USD",
        country="US",
        bank_id="CITIBANK_USD",
        account_number="6877035346",
        kore_id="KORE-TXN-PAPPAS-250M",
    )
    bundle = generate_sovereign_credit_line_confirmation(
        spec,
        run_id="SCC-TEST",
        correlation_id="corr-test",
    )
    assert bundle["ok"] is True
    assert bundle["bankConfirmation"]["bankReference"].startswith("BK-REF-")
    assert len(bundle["tokenIds"]) == 2
    stack = bundle["bankConfirmation"]["sovereignSealStack"]
    assert stack["authorityCount"] == 9
    assert bundle["bank"]["bankId"] == "CITIBANK_USD"


def test_generate_sovereign_confirmation_pack_299m(tmp_path: Path):
    spec = SovereignPaymentSpec(
        payment_id="FNB-29900000",
        beneficiary_id="PAY-29900000-ZAR",
        beneficiary_name="KORE COLLECTIVE PTY LTD",
        amount=Decimal("29900000"),
        currency="ZAR",
        country="ZA",
        bank_id="FNB_ZA",
        uetr="4a7e91c3-8b2d-4f16-9a05-3c8e91b4d67f",
        confirmation_code="LBT-20260601-29900000",
    )
    pack = generate_sovereign_confirmation_pack(
        spec,
        output_root=tmp_path,
        run_id="SCC-UNIT",
        correlation_id="corr-unit",
    )
    assert pack["ok"] is True
    assert Path(pack["jsonPath"]).is_file()
    assert pack["bankReference"].startswith("BK-REF-")
