from __future__ import annotations

from pathlib import Path

import yaml


REPO = Path(__file__).resolve().parents[2]
EXECUTOR = REPO / "Tools" / "runbook-executor" / "src" / "index.ts"
SPECS = [
    REPO / "config" / "runbooks" / "rb-standard-fnb-bw-maiden-zar1-proving-001.yaml",
    REPO / "config" / "runbooks" / "rb-rmb-fnb-bw-maiden-zar1-proving-001.yaml",
]


def load_specs() -> list[dict]:
    return [yaml.safe_load(path.read_text(encoding="utf-8")) for path in SPECS]


def test_specs_are_registered_but_evidence_gated() -> None:
    # owner-directive-2026-11-22 converted these proving runbooks to executable
    # live-production posture (RB-CONVERT); execution still fails closed at
    # runtime on missing bank evidence and no confirmation phrase is issued.
    for spec in load_specs():
        registration = spec["registration"]
        assert registration["registered"] is True
        assert registration["executable"] is True
        assert registration["directExecutionSupported"] is False
        assert registration["disabledByDefault"] is False
        assert registration["movesMoney"] is True
        assert spec["contract"]["amendedBy"] == "owner-directive-2026-11-22"
        assert spec["gate"]["confirmationPhraseIssued"] is False
        assert spec["executionPreparation"]["status"] == "EVIDENCE_GATED"


def test_specs_use_separate_verified_source_boundaries() -> None:
    standard, rmb = load_specs()
    assert standard["payment"]["sourceControlledReference"] == "STD-TREASURY-ZAR"
    assert rmb["payment"]["sourceControlledReference"] == "RMB_ZAR_CORRIDOR"
    assert standard["payment"]["sourceVerificationStatus"] == "REQUIRES_CURRENT_BANK_EVIDENCE"
    assert rmb["payment"]["sourceVerificationStatus"] == "REQUIRES_CURRENT_BANK_EVIDENCE"
    assert rmb["payment"]["sourceRoutingStatus"] == "REQUIRES_RMB_CONFIRMATION"


def test_amount_and_beneficiary_are_exact_and_masked() -> None:
    for spec in load_specs():
        payment = spec["payment"]
        assert payment["amount"] == "1.00"
        assert payment["currency"] == "ZAR"
        assert payment["beneficiaryName"] == "BW Maiden"
        assert payment["beneficiaryBank"] == "FNB"
        assert payment["beneficiaryAccountSuffix"] == "6273"
        assert payment["accountNumbersStored"] is False
        assert "63143136273" not in SPECS[0].read_text(encoding="utf-8")
        assert "63143136273" not in SPECS[1].read_text(encoding="utf-8")


def test_executor_catalog_uses_pending_fail_closed_registration() -> None:
    source = EXECUTOR.read_text(encoding="utf-8")
    for spec in load_specs():
        assert spec["runbookId"] in source
        assert spec["proposal"]["sourceDocument"] in source or spec["runbookId"] in source
    pending_block = source[source.index("const PENDING_SPEC_RUNBOOKS") :]
    assert "disabledForExecution: true" in pending_block
    assert "executable: false" in pending_block
    assert "directExecutionSupported: false" in pending_block
    assert "no reviewed executor dispatcher is bound" in pending_block