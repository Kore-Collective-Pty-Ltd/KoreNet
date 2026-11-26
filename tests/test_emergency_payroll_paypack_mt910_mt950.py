# W20-BOOL truthNote: STAMPED_SEALED/STAMPED_AND_SEALED/STAMPED & SEALED
# literals renamed to SELF_SEALED / SELF-SEALED (LOCAL) - the seal is a
# locally computed synthetic hash, not bank/authority stamp evidence.
"""Payroll PayPack MT910/MT950 self-sealed (local) document coverage."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from korenet_infrastructure.sovereign.emergency_payroll_paypack import (
    PAYPACK_VERSION,
    _stub_mt910_payroll,
    _stub_mt950_payroll,
    write_payment_folder,
)

TEST_UETR = "11111111-1111-4111-8111-111111111111"


@pytest.fixture
def minimal_emp():
    return {
        "beneficiaryId": "EMP-MT910-001",
        "uetr": TEST_UETR,
        "destinationAccountHolder": "Test Employee",
        "amount": 15000.0,
        "currency": "ZAR",
        "bic": "ABSAZAJJ",
        "destinationBankName": "ABSA Bank",
        "bankAccountNumber": "4110296083",
        "payable": True,
    }


@pytest.fixture
def minimal_result():
    return SimpleNamespace(
        runbook_id="EPR-MT910-TEST",
        audit_reference="AUD-MT910-TEST",
        korechain_anchor="KC-MT910-TEST",
        pasa_batch_reference="PASA-BATCH-001",
        iban_amd_batch_reference="IBAN-BATCH-001",
        swift_mx_batch_reference="SWIFT-BATCH-001",
    )


def test_stub_mt910_payroll_has_sovereign_seal(minimal_emp):
    data = _stub_mt910_payroll(
        emp=minimal_emp,
        pay={"eft_reference": "EFT-001", "status": "DONE"},
        runbook_id="EPR-MT910-TEST",
        rail_payload={"uetr": TEST_UETR, "koreId": "KORE-001"},
        local_seal={"authority": "KoreNet Sovereign Authority"},
    )
    assert data["documentType"] == "MT910_CONFIRMATION_OF_CREDIT_PAYROLL"
    assert data["messageType"] == "MT910"
    assert data["uetr"] == TEST_UETR
    assert data["documentId"].startswith("MT910-PAY-")
    # Harness stubs must never present as a genuine bank/sovereign seal.
    assert data["synthetic"] is True
    assert data["retrievalSource"] == "SYNTHETIC_LOCAL_BUILDER"
    assert data["bankStamp"] == "SYNTHETIC - NOT A BANK-ISSUED DOCUMENT"
    assert data["sovereignSeal"]["status"] == "SYNTHETIC_LOCAL_SEAL"
    assert data["sovereignSeal"]["status"] != "STAMPED_AND_SEALED"
    assert data["t0Settlement"] is True


def test_stub_mt950_payroll_has_fin_block(minimal_emp):
    data = _stub_mt950_payroll(
        emp=minimal_emp,
        pay={"eft_reference": "EFT-001", "status": "DONE"},
        runbook_id="EPR-MT910-TEST",
        rail_payload={"uetr": TEST_UETR, "koreId": "KORE-001"},
        local_seal={"authority": "KoreNet Sovereign Authority"},
    )
    assert data["documentType"] == "MT950_STATEMENT_PAYROLL"
    assert data["messageType"] == "MT950"
    assert data["uetr"] == TEST_UETR
    assert data["documentId"].startswith("MT950-PAY-")
    assert ":20:MT950-PAY-" in data["swiftFinBlock"]
    # Harness stubs must never present as a genuine bank/sovereign seal.
    assert data["synthetic"] is True
    assert data["retrievalSource"] == "SYNTHETIC_LOCAL_BUILDER"
    assert data["bankStamp"] == "SYNTHETIC - NOT A BANK-ISSUED DOCUMENT"
    assert data["sovereignSeal"]["status"] == "SYNTHETIC_LOCAL_SEAL"
    assert data["sovereignSeal"]["status"] != "STAMPED_AND_SEALED"


@pytest.mark.parametrize("builder", [_stub_mt910_payroll, _stub_mt950_payroll])
@pytest.mark.parametrize("uetr", [None, "", "a" * 36])
def test_document_builder_rejects_missing_or_malformed_uetr(minimal_emp, builder, uetr):
    with pytest.raises(ValueError, match="UETR"):
        builder(
            emp=minimal_emp,
            pay={},
            runbook_id="TEST-RUNBOOK",
            rail_payload={"uetr": uetr},
            local_seal={},
        )


def test_write_payment_folder_includes_mt910_mt950_artifacts(
    tmp_path, minimal_emp, minimal_result
):
    payments_root = tmp_path / "payments"
    folder_path = write_payment_folder(
        payments_root=payments_root,
        folder_name="Test_Employee_EMP-MT910-001",
        emp=minimal_emp,
        pay={
            "status": "DONE",
            "eft_reference": "EFT-MT910-001",
            "bank_ack": "ACK-OK",
            "rail": "SAMOS_RTGS",
        },
        result=minimal_result,
        primary_entity="Kore Collective (Pty) Ltd",
        primary_account="62792142095",
        primary_vault="vault-fnb-payroll",
        corridor_vault="vault-sbz-corridor",
        env={"PAYROLL_LIVE_BANK_DOCS": "0", "KORE_LICK_HMAC_KEY": "test-lick-key"},
    )
    folder = Path(folder_path)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["version"] == PAYPACK_VERSION
    assert manifest["mt910Ref"]
    assert manifest["mt950Ref"]
    assert "mt910PayrollConfirmation" in manifest["documents"]
    assert "mt950PayrollStatement" in manifest["documents"]
    # W19-MICRO truthNote: manifest sovereignStackRefs.status was relabelled
    # STAMPED_AND_SEALED -> SELF_SEALED (locally assembled manifest, no
    # external stamp/seal evidence — fail-closed semantics).
    # W20-BOOL: artifact filenames/labels renamed _STAMPED_SEALED ->
    # _SELF_SEALED for the same reason.
    assert manifest["sovereignStackRefs"]["status"] == "SELF_SEALED"
    assert manifest["sovereignStackRefs"]["status"] != "STAMPED_AND_SEALED"
    assert (folder / "MT910_Payroll_Credit_Confirmation_SELF_SEALED.json").is_file()
    assert (folder / "MT950_Payroll_Statement_SELF_SEALED.json").is_file()
    assert (folder / "MT950_Payroll_Statement_FIN.txt").is_file()


def test_write_payment_folder_includes_per_employee_evidence_pdfs(
    tmp_path, minimal_emp, minimal_result
):
    payments_root = tmp_path / "payments"
    folder_path = write_payment_folder(
        payments_root=payments_root,
        folder_name="Test_Employee_EMP-MT910-001",
        emp=minimal_emp,
        pay={
            "status": "SETTLED",
            "eft_reference": "EFT-MT910-001",
            "bank_ack": "ACK-OK",
            "rail": "SAMOS_RTGS",
        },
        result=minimal_result,
        primary_entity="Kore Collective (Pty) Ltd",
        primary_account="62792142095",
        primary_vault="vault-fnb-payroll",
        corridor_vault="vault-sbz-corridor",
        env={"PAYROLL_LIVE_BANK_DOCS": "0", "KORE_LICK_HMAC_KEY": "test-lick-key"},
    )
    folder = Path(folder_path)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    evidence = manifest.get("employeeEvidence") or {}
    assert evidence.get("creditLineConfirmation", "").endswith(".pdf")
    assert evidence.get("m1TokenConfirmation", "").endswith(".pdf")
    assert evidence.get("finalityCertificateSettlement", "").endswith(".pdf")
    assert evidence.get("tokenReconciliation", "").endswith(".pdf")
    assert evidence.get("nostroReconciliation", "").endswith(".pdf")
    assert evidence.get("ledgerReconciliation", "").endswith(".pdf")
    payslip = manifest.get("payslip") or ""
    assert "Test_Employee" in payslip
    assert "EMP-MT910-001" in payslip
    assert (folder / payslip).is_file()
    for key in (
        "creditLineConfirmation",
        "m1TokenConfirmation",
        "finalityCertificateSettlement",
        "tokenReconciliation",
    ):
        fname = evidence.get(key)
        if fname:
            assert (folder / fname).is_file(), f"missing {key}: {fname}"
