from __future__ import annotations

import importlib.util
import json
import zipfile
from datetime import date
from pathlib import Path

from PyPDF2 import PdfReader

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "generate_institution_grant_proposal_packs.py"
SPEC = importlib.util.spec_from_file_location("institution_grant_packs", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def pdf_text(path: Path) -> str:
    return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)


def test_bis_pack_contains_registry_values_and_disclaimer(tmp_path: Path) -> None:
    bis = next(
        record for record in MODULE.load_institutions() if record["abbr"] == "BIS"
    )
    pack = MODULE.generate_institution_pack(
        bis,
        tmp_path,
        date(2026, 8, 13),
        MODULE.BASE.file_sha256(MODULE.REGISTRY_PATH),
    )
    institution_dir = tmp_path / "institutions" / "bank-for-international-settlements"
    assert sorted(path.name for path in institution_dir.glob("*.pdf")) == sorted(
        MODULE.DOCUMENTS
    )
    assert pack["proposedGrantUsd"] == "500000000000.00"
    assert pack["calculatedCurrencyEquivalent"] == "455000000000.00"

    combined = "\n".join(
        pdf_text(institution_dir / filename) for filename in MODULE.DOCUMENTS
    )
    assert "Bank for International Settlements" in combined
    assert "USD 500,000,000,000.00" in combined
    assert "CHF 455,000,000,000.00" in combined
    assert "NO FUNDS COMMITTED OR DISBURSED" in combined


def test_institution_manifest_and_archive_are_proposal_only(tmp_path: Path) -> None:
    swift = next(
        record for record in MODULE.load_institutions() if record["abbr"] == "SWIFT"
    )
    pack = MODULE.generate_institution_pack(
        swift,
        tmp_path,
        date(2026, 8, 13),
        MODULE.BASE.file_sha256(MODULE.REGISTRY_PATH),
    )
    institution_dir = tmp_path / "institutions" / "swift"
    manifest = json.loads(
        (institution_dir / "manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["fundsCommitted"] is False
    assert manifest["fundsDisbursed"] is False
    assert manifest["credentialsIssued"] is False
    assert manifest["bankInstructionCreated"] is False
    assert len(manifest["documents"]) == 6

    archive_path = tmp_path / pack["archive"]
    with zipfile.ZipFile(archive_path) as archive:
        assert sorted(archive.namelist()) == sorted(
            [*MODULE.DOCUMENTS, "manifest.json"]
        )
    assert MODULE.BASE.file_sha256(archive_path) == pack["archiveSha256"]


def test_institution_documents_exclude_execution_evidence(tmp_path: Path) -> None:
    institution = MODULE.load_institutions()[0]
    MODULE.generate_institution_pack(
        institution,
        tmp_path,
        date(2026, 8, 13),
        MODULE.BASE.file_sha256(MODULE.REGISTRY_PATH),
    )
    institution_dir = (
        tmp_path / "institutions" / MODULE.BASE.slugify(institution["name"])
    )
    combined = "\n".join(
        pdf_text(institution_dir / filename) for filename in MODULE.DOCUMENTS
    )
    forbidden = (
        "BLACKSCREEN DELIVERED",
        "Broadcast Status LIVE",
        "The vaults are funded",
        "funds available for withdrawal",
        "BEGIN PRIVATE KEY",
    )
    assert not any(value in combined for value in forbidden)
    assert "No vault, account, JWT, mTLS certificate, API key, UETR" in combined


def test_registry_contains_25_complete_institution_records() -> None:
    institutions = MODULE.load_institutions()
    assert len(institutions) == 25
    validated = [MODULE.validate_institution(record) for record in institutions]
    assert len({record["name"] for record in validated}) == 25
