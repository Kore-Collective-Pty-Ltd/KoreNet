# -*- coding: utf-8 -*-
"""CRM nett-pay payslip generation invariants."""

from __future__ import annotations

import json
from pathlib import Path

from Scripts.generate_crm_nett_payslips import generate_payslip_pack


def _write_record(folder: Path, payload: dict) -> None:
    folder.mkdir(parents=True)
    (folder / "payment_record.json").write_text(json.dumps(payload), encoding="utf-8")


def test_generated_nett_pay_equals_crm_captured_amount(tmp_path):
    payments = tmp_path / "payments"
    _write_record(
        payments / "A_Test_EMP-001",
        {
            "beneficiaryId": "EMP-001",
            "beneficiaryName": "A Test",
            "amount": 123.456,
            "currency": "USD",
            "status": "SETTLED",
            "rail": "SWIFT_MX",
            "eftReference": "UETR-1",
            "bankAck": "ACK-1",
            "runbookId": "EPR-RB-TEST",
            "korechainAnchor": "KORECHAIN-TEST",
            "crmSnapshot": {"email": "a.test@example.invalid"},
        },
    )
    _write_record(
        payments / "B_Test_EMP-002",
        {
            "beneficiaryId": "EMP-002",
            "beneficiaryName": "B Test",
            "amount": "77.10",
            "currency": "ZAR",
            "status": "NOT_DISBURSED",
            "rail": "SAMOS_RTGS",
            "runbookId": "EPR-RB-TEST",
            "korechainAnchor": "KORECHAIN-TEST",
        },
    )

    index = generate_payslip_pack(
        payments_dir=payments,
        output_dir=tmp_path / "out",
        period_label="May 2026",
        generated_at="2026-05-26T18:25:00Z",
    )

    assert index["employeeCount"] == 2
    assert index["textPayslipsWritten"] == 2
    assert index["totalsByCurrency"] == {"USD": "123.46", "ZAR": "77.10"}
    for entry in index["employees"]:
        assert entry["nettPay"] == entry["capturedAmount"]
        text = (tmp_path / "out" / entry["textPayslip"]).read_text(encoding="utf-8")
        assert (
            f"Nett pay (CRM captured): {entry['currency']} {float(entry['nettPay']):,.2f}"
            in text
        )
        assert "Nett pay source: payment_record.amount" in text

    assert (tmp_path / "out" / "CRM_NETT_PAYSLIPS_INDEX.json").is_file()
    assert (tmp_path / "out" / "crm_nett_payslips.zip").is_file()
