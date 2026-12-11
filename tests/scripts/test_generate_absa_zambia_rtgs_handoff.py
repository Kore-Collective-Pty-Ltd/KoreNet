from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import sys
import zipfile
from pathlib import Path

from pypdf import PdfReader

REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = REPO_ROOT / "Scripts" / "generate_absa_zambia_rtgs_handoff.py"
SPEC = importlib.util.spec_from_file_location(
    "generate_absa_zambia_rtgs_handoff", MODULE_PATH
)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


def _read_pack(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def test_pack_is_draft_fail_closed_and_integrity_checked(tmp_path: Path) -> None:
    output = MODULE.build_pack(tmp_path)
    files = _read_pack(output)

    assert set(files) == {
        "01-draft-rtgs-banker-handoff.pdf",
        "02-absa-banker-execution-checklist.pdf",
        "03-absa-rtgs-ack-template.pdf",
        "04-required-information-and-preconditions.pdf",
        "MANIFEST.json",
    }
    manifest = json.loads(files["MANIFEST.json"])
    assert manifest["status"] == "DRAFT_NOT_AUTHORIZED_FOR_EXECUTION"
    assert manifest["contains_credentials"] is False
    assert manifest["payment_transmitted"] is False
    assert manifest["execution_authorized"] is False
    assert manifest["settlement_confirmed"] is False
    assert manifest["transaction"]["currency"] == "ZMW"
    assert manifest["transaction"]["gross_amount"] == "200,000,000.00"
    assert manifest["transaction"]["rail"] == "SADC_RTGS"
    assert manifest["transaction"]["receiving_leg"] == (
        "ABSA_ZAMBIA_WITH_ZIPSS_IF_REQUIRED_BY_BANK"
    )
    assert manifest["transaction"]["beneficiary_acceptance"] == (
        "OPERATOR_REPORTED_ACCEPTED_ZMW_200000000_ON_2026-08-20"
    )
    assert manifest["transaction"]["route_sponsorship"] == (
        "OPERATOR_REPORTED_ABSA_ZAMBIA_SPONSOR; AUTHENTICATED_BANK_CONFIRMATION_PENDING"
    )
    assert manifest["transaction"]["charge_option"] == "BEN"
    assert manifest["transaction"]["expected_net_credit"] == (
        "UNKNOWN_PENDING_BANK_FEE_QUOTE"
    )
    assert manifest["transaction"]["originating_system"] == (
        "KoreNet private RTGS connector"
    )
    assert "ABSA BANK ZAMBIA" in manifest["transaction"]["settlement_operator"]
    assert "PENDING" in manifest["transaction"]["settlement_account"]
    assert "Copper concentrate purchase" in manifest["transaction"]["purpose"]
    assert "NOT PROVIDED" in manifest["transaction"]["value_date"]
    assert "NOT ASSIGNED" in manifest["transaction"]["uetr"]
    assert len(manifest["missing_preconditions"]) == 9

    for entry in manifest["files"]:
        content = files[entry["path"]]
        assert entry["size"] == len(content)
        assert entry["sha256"] == hashlib.sha256(content).hexdigest()

    sidecar = output.with_suffix(".zip.sha256").read_text(encoding="ascii")
    assert sidecar == f"{hashlib.sha256(output.read_bytes()).hexdigest()}  {output.name}\n"


def test_pdfs_state_boundaries_and_ack_fields(tmp_path: Path) -> None:
    files = _read_pack(MODULE.build_pack(tmp_path))
    pdf_text = {}
    for name, content in files.items():
        if not name.endswith(".pdf"):
            continue
        assert content.startswith(b"%PDF-")
        assert len(content) > 2_000
        pdf_text[name] = " ".join(
            page.extract_text() or ""
            for page in PdfReader(io.BytesIO(content)).pages
        )
        assert "DRAFT - NOT AUTHORIZED FOR EXECUTION" in pdf_text[name]

    handoff = pdf_text["01-draft-rtgs-banker-handoff.pdf"]
    assert "ZMW 200,000,000.00" in handoff
    assert "TEODORO LIMITED" in handoff
    assert "2028934" in handoff
    assert "BARCZMLX" in handoff
    assert "BEN" in handoff
    assert "UNKNOWN - ABSA FEE QUOTE REQUIRED" in handoff
    assert "KoreNet private RTGS connector" in handoff
    assert "Settlement operator/participant" in handoff
    assert "SADC-RTGS" in handoff
    assert "ABSA BANK ZAMBIA" in handoff

    runbook = pdf_text["02-absa-banker-execution-checklist.pdf"]
    assert "STOP if ABSA sponsorship is not authenticated" in runbook
    assert "This PDF is supporting evidence" in runbook
    assert "executable rail message" in runbook
    assert "dual-control" in runbook

    ack = pdf_text["03-absa-rtgs-ack-template.pdf"]
    # payment-truth wave-14 vocabulary: no unevidenced acceptance/settlement
    for status in (
        "RECEIVED",
        "VALIDATED",
        "UNVERIFIED",
        "TRANSMITTED",
        "UNCONFIRMED",
        "NOT CREDITED",
        "REJECTED",
    ):
        assert status in ack
    assert "Total charges" in ack
    assert "Net beneficiary credit" in ack
    assert "SADC-RTGS rail reference" in ack
    assert "UETR" in ack


def test_pack_build_is_deterministic(tmp_path: Path) -> None:
    first = MODULE.build_pack(tmp_path / "first")
    second = MODULE.build_pack(tmp_path / "second")
    assert first.read_bytes() == second.read_bytes()