from __future__ import annotations

import importlib.util
import json
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path

from PyPDF2 import PdfReader

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "generate_country_grant_proposal_packs.py"
SPEC = importlib.util.spec_from_file_location("country_grant_packs", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def pdf_text(path: Path) -> str:
    return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)


def test_bangladesh_pack_contains_current_detailed_proposal_values(
    tmp_path: Path,
) -> None:
    registry = MODULE.load_registry()
    bangladesh = next(nation for nation in registry if nation["iso2"] == "BD")
    registry_hash = MODULE.file_sha256(MODULE.REGISTRY_PATH)
    expected_usd = Decimal(str(bangladesh["grant_usd"]))
    expected_local = expected_usd * Decimal(str(bangladesh["fx_rate"]))
    assert expected_local == Decimal(str(bangladesh["grant_local"]))

    pack = MODULE.generate_country_pack(
        bangladesh,
        tmp_path,
        date(2026, 8, 13),
        registry_hash,
    )

    country_dir = tmp_path / "countries" / "bangladesh"
    assert sorted(path.name for path in country_dir.glob("*.pdf")) == sorted(
        MODULE.DOCUMENTS
    )
    assert pack["proposedGrantUsd"] == f"{expected_usd:.2f}"
    assert pack["calculatedLocalEquivalent"] == f"{expected_local:.2f}"

    combined = "\n".join(
        pdf_text(country_dir / filename) for filename in MODULE.DOCUMENTS
    )
    assert "Bangladesh" in combined
    assert "Bangladesh Bank" in combined
    assert f"USD {expected_usd:,.2f}" in combined
    assert f"{bangladesh['currency']} {expected_local:,.2f}" in combined
    assert MODULE.PROPOSAL_STATUS in combined
    assert "NO FUNDS COMMITTED OR DISBURSED" in combined


def test_pack_manifest_and_archive_are_non_execution_evidence(tmp_path: Path) -> None:
    bangladesh = next(
        nation for nation in MODULE.load_registry() if nation["iso2"] == "BD"
    )
    pack = MODULE.generate_country_pack(
        bangladesh,
        tmp_path,
        date(2026, 8, 13),
        MODULE.file_sha256(MODULE.REGISTRY_PATH),
    )
    manifest = json.loads(
        (tmp_path / "countries" / "bangladesh" / "manifest.json").read_text(
            encoding="utf-8"
        )
    )

    assert manifest["fundsCommitted"] is False
    assert manifest["fundsDisbursed"] is False
    assert manifest["credentialsIssued"] is False
    assert manifest["bankInstructionCreated"] is False
    assert len(manifest["documents"]) == 6
    assert all(entry["sizeBytes"] > 0 for entry in manifest["documents"])

    archive_path = tmp_path / pack["archive"]
    with zipfile.ZipFile(archive_path) as archive:
        assert sorted(archive.namelist()) == sorted(
            [*MODULE.DOCUMENTS, "manifest.json"]
        )
    assert MODULE.file_sha256(archive_path) == pack["archiveSha256"]


def test_documents_exclude_live_financial_and_credential_artifacts(
    tmp_path: Path,
) -> None:
    bangladesh = next(
        nation for nation in MODULE.load_registry() if nation["iso2"] == "BD"
    )
    MODULE.generate_country_pack(
        bangladesh,
        tmp_path,
        date(2026, 8, 13),
        MODULE.file_sha256(MODULE.REGISTRY_PATH),
    )
    country_dir = tmp_path / "countries" / "bangladesh"
    combined = "\n".join(
        pdf_text(country_dir / filename) for filename in MODULE.DOCUMENTS
    )

    forbidden_claims = (
        "BLACKSCREEN DELIVERED",
        "Broadcast Status LIVE",
        "The vaults are funded",
        "funds available for withdrawal",
        "BEGIN PRIVATE KEY",
    )
    assert not any(claim in combined for claim in forbidden_claims)
    assert (
        "No vault, treasury account, JWT, mTLS certificate, API key, UETR" in combined
    )


def test_generation_order_starts_with_bangladesh() -> None:
    nations = [MODULE.validate_nation(nation) for nation in MODULE.load_registry()]
    nations.sort(key=lambda nation: (nation["iso2"] != "BD", nation["name"]))
    assert nations[0]["name"] == "Bangladesh"
