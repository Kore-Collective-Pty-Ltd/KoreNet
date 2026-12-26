"""Regression coverage for payroll dispatch pre-compliance wiring."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "dispatch_payroll_via_settlement.py"
spec = importlib.util.spec_from_file_location("dispatch_payroll_via_settlement", SCRIPT)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def valid_precompliance() -> dict:
    return {
        "kycDocId": "KYC-BATCH-001",
        "sanctionsScreeningResult": "CLEARED-BATCH-001",
        "sourceOfFundsDocId": "SOF-BATCH-001",
        "treasuryBalanceProofId": "TBP-BATCH-001",
        "boardApprovalDocId": "BA-BATCH-001",
        "correspondentBankConfirmed": True,
    }


def test_validate_precompliance_requires_batch_evidence() -> None:
    with pytest.raises(RuntimeError, match="preExecutionChecks is required"):
        module.validate_precompliance(None)

    incomplete = valid_precompliance()
    del incomplete["boardApprovalDocId"]
    with pytest.raises(RuntimeError, match="boardApprovalDocId"):
        module.validate_precompliance(incomplete)


def test_validate_precompliance_rejects_auto_approval() -> None:
    payload = valid_precompliance()
    payload["autoApproved"] = True
    with pytest.raises(RuntimeError, match="autoApproved"):
        module.validate_precompliance(payload)


def test_settlement_request_carries_precompliance_and_vault() -> None:
    row = {
        "beneficiaryId": "EMP-001",
        "amount": 1000,
        "currency": "ZAR",
        "destinationAccountNumber": "123456789",
        "destinationAccountHolder": "Employee One",
        "destinationBankName": "First National Bank",
    }
    body = module.build_settlement_request(
        row,
        "ZAR",
        "2026-12",
        "corr-1",
        module.validate_precompliance(valid_precompliance()),
        "VAULT-ZAR",
    )

    assert body["purpose"] == "PAYROLL 2026-12 EMP-001"
    assert body["koreId"] == "KORE-PAYROLL-2026-12-EMP-001"
    assert body["sourceVaultId"] == "VAULT-ZAR"
    assert body["preExecutionChecks"]["autoApproved"] is False
    assert body["preExecutionChecks"]["correspondentBankConfirmed"] is True
    assert body["preExecutionChecks"]["boardApprovalDocId"] == "BA-BATCH-001"


def test_extract_settlement_evidence_correlates_escrow_and_presettlement() -> None:
    body = {
        "success": True,
        "escrow": {
            "escrowId": "0xff654b4e",
            "uetr": "695b0940-f7af-426b-8484-e9ebf8780ba4",
            "finalStatus": "INITIATED_AWAITING_BANK_CONFIRMATION",
        },
        "settlement": {
            "settlementId": "0xff654b4e",
            "bankSideSettlement": {
                "presettlementKind": "PRESERTTLEMENT",
                "presettlementChannel": "CORE_BANKING",
                "presettlementPostingId": "POST-001",
                "presettlementReference": "BANK-REF-001",
            },
        },
    }

    evidence = module.extract_settlement_evidence(body)

    assert evidence["escrowId"] == "0xff654b4e"
    assert evidence["settlementId"] == "0xff654b4e"
    assert evidence["escrowUetr"] == "695b0940-f7af-426b-8484-e9ebf8780ba4"
    assert module.has_presettlement_evidence(evidence) is True


def test_missing_presettlement_evidence_fails_closed() -> None:
    evidence = module.extract_settlement_evidence(
        {"success": True, "escrow": {"escrowId": "ESC-1"}, "settlement": {}}
    )

    assert module.has_presettlement_evidence(evidence) is False
