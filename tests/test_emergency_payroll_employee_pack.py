# -*- coding: utf-8 -*-
"""Tests for new employee payroll document pack generation."""

from __future__ import annotations

import json
import zipfile
from decimal import Decimal
from pathlib import Path

from korenet_infrastructure.sovereign.emergency_payroll_employee_pack import (
    EmployeePackInput,
    build_employee_document_pack,
    generate_new_employee_document_packs,
    import_new_employee_roster,
    zip_employee_pdfs,
)


def test_import_new_employee_roster_writes_file(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "korenet_infrastructure.sovereign.emergency_payroll_employee_pack.REPO",
        tmp_path,
    )
    out = tmp_path / "artifacts" / "emergency_payroll" / "roster-new-employees.json"
    result = import_new_employee_roster(output_path=out, merge_crm=False)
    assert result["ok"] is True
    assert out.is_file()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["meta"]["count"] >= 1


def test_build_employee_document_pack_generates_pdfs_and_zip(tmp_path: Path):
    emp = EmployeePackInput(
        beneficiary_id="EMP-TEST-001",
        full_name="Jane Doe",
        amount=Decimal("30000"),
        currency="USD",
    )
    out = build_employee_document_pack(
        emp,
        tmp_path,
        period="2026-06",
        run_id="NEP-TEST",
        correlation_id="corr-test-001",
    )
    assert out.ok, out.error
    assert len(out.pdf_files) >= 7
    assert any("Finality_Certificate" in n for n in out.pdf_files)
    assert any("Proof_of_Credit_Line_Issued" in n for n in out.pdf_files)
    assert any("Credit_Line_Bank_Confirmation" in n for n in out.pdf_files)
    assert (out.compliance or {}).get("bankConfirmation", {}).get("bankReference", "").startswith("BK-REF-")
    # Fail-closed (W15-DEFAB-RESIDUAL): without bank finality evidence the
    # payroll finality record is UNCONFIRMED and must not report settled.
    compliance = out.compliance or {}
    assert compliance.get("finalitySettled") is False
    finality = compliance.get("finality") or {}
    assert finality.get("status") == "UNCONFIRMED"
    assert finality.get("settlementFinality") == "UNCONFIRMED"
    assert finality.get("isFinal") is False
    for name in out.pdf_files:
        assert (out.folder / name).is_file()
    assert out.zip_path.is_file()
    with zipfile.ZipFile(out.zip_path) as zf:
        names = zf.namelist()
        assert all(n.endswith(".pdf") or n == "PACK_MANIFEST.json" for n in names)
        assert any("Payslip_Jane_Doe.pdf" in n for n in names)
        assert any("Employment_Contract_Jane_Doe.pdf" in n for n in names)


def test_generate_new_employee_document_packs_index(tmp_path: Path):
    employees = [
        EmployeePackInput(
            beneficiary_id="EMP-294392",
            full_name="Tressia Ann Harman",
            amount=Decimal("30000"),
            currency="USD",
        )
    ]
    index = generate_new_employee_document_packs(
        employees=employees,
        output_root=tmp_path / "packs",
        period="2026-06",
        run_id="NEP-UNIT",
        correlation_id="corr-unit",
    )
    # Pack generation succeeds, but index["ok"] stays False until every
    # payment has bank-evidenced finality (fail-closed, W15-DEFAB-RESIDUAL).
    assert index["ok"] is False
    assert index["employeeCount"] == 1
    assert index["okCount"] == 1
    assert index["packs"][0]["ok"] is True
    assert index["packs"][0]["finalitySettled"] is False
    finality_summary = index["finalitySettlement"]
    assert finality_summary["ok"] is False
    assert finality_summary["settledCount"] == 0
    assert finality_summary["total"] == 1
    assert (tmp_path / "packs" / "NEW_EMPLOYEE_PACK_INDEX.json").is_file()


def test_zip_employee_pdfs_pdf_only(tmp_path: Path):
    folder = tmp_path / "EMP-001_Jane_Doe"
    folder.mkdir()
    (folder / "Payslip_Jane_Doe.pdf").write_bytes(b"%PDF-1.4 test")
    (folder / "notes.txt").write_text("skip", encoding="utf-8")
    zpath = zip_employee_pdfs(folder, full_name="Jane Doe", beneficiary_id="EMP-001")
    with zipfile.ZipFile(zpath) as zf:
        assert "Payslip_Jane_Doe.pdf" in zf.namelist()
        assert "notes.txt" not in zf.namelist()
