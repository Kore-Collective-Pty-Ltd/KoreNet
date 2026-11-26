from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
import json
import re
import sys
import zipfile
from pathlib import Path

import pytest
from pypdf import PdfReader

REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = REPO_ROOT / "Scripts" / "generate_sa_bank_handoff_packs.py"
SPEC = importlib.util.spec_from_file_location(
    "generate_sa_bank_handoff_packs", MODULE_PATH
)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


REQUIRED_FILES = {
    "README.md",
    "RAILS.json",
    "CREDENTIAL_REQUIREMENTS.json",
    "ACCOUNT_OPENING_REQUIREMENTS.json",
    "KOREONE_CARD_CAPABILITY.json",
    "SECURE_CREDENTIAL_HANDOFF.md",
    "SANDBOX_READINESS.md",
    "PORTAL_OBSERVATIONS.json",
    "KORENET_ACCESS_REQUIREMENTS.json",
    "CREDENTIAL_INGESTION_PLAN.json",
    "LAUNCH_DATA_COLLECTION.json",
    "SOURCES.md",
    "MANIFEST.json",
}
EXPECTED_RAILS = {"REAL_TIME", "EFT", "RTGS", "SWIFT"}
JWT_PATTERN = re.compile(rb"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")
BANK_SLUGS = [
    "access-bank-south-africa",
    "absa",
    "capitec",
    "capitec-business",
    "fnb",
    "investec",
    "nedbank",
    "rmb",
    "standard-bank",
    "tyme-bank",
]


def _read_pack(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


@pytest.mark.parametrize("bank_slug", BANK_SLUGS)
def test_pack_is_redacted_source_linked_and_integrity_checked(
    tmp_path: Path, bank_slug: str
) -> None:
    output = MODULE.build_pack(MODULE.BANKS[bank_slug], tmp_path)
    files = _read_pack(output)

    expected_files = REQUIRED_FILES | {
        "PAYROLL_SERVICE_REQUEST.json",
        f"payroll/{bank_slug}-synthetic-nonvalue-payroll-uat.csv",
        "payroll/FORMAT_CONFIRMATION_REQUIRED.md",
        f"pdf/{bank_slug}-engagement-letter.pdf",
        f"pdf/{bank_slug}-onboarding-pack.pdf",
        f"pdf/{bank_slug}-credential-collection-and-ingestion.pdf",
        f"pdf/{bank_slug}-launch-data-collection.pdf",
    }
    if bank_slug == "access-bank-south-africa":
        expected_files.add("source/ENGAGEMENT_LETTER_ACCESS_BANK_SA_2026-08-11.md")
    if bank_slug in {"capitec-business", "rmb"}:
        expected_files.add("source/sa_bank_registry.py")
    assert set(files) == expected_files
    assert not any(
        Path(name).suffix.lower() in {".key", ".pem", ".pfx"} for name in files
    )
    assert not any(
        b"-----BEGIN PRIVATE KEY-----" in content for content in files.values()
    )
    assert not any(
        b"-----BEGIN RSA PRIVATE KEY-----" in content for content in files.values()
    )
    assert not any(JWT_PATTERN.search(content) for content in files.values())

    credentials = json.loads(files["CREDENTIAL_REQUIREMENTS.json"])
    assert credentials["credential_values_in_pack"] is False
    assert credentials["status"] == "AWAITING_BANK_SECURE_HANDOFF"
    assert credentials["fields"]
    assert {field["value"] for field in credentials["fields"]} == {"NOT_PROVIDED"}

    accounts = json.loads(files["ACCOUNT_OPENING_REQUIREMENTS.json"])
    assert accounts["status"] == "REQUEST_FOR_BANK_CONFIRMATION"
    assert accounts["account_opening_authorized"] is False
    assert accounts["minimum_initial_request"] == [
        "PRIMARY_ZAR_CORPORATE_TRANSACTIONAL",
        "ZAR_PAYROLL_AND_BULK_DISBURSEMENT",
        "ZAR_COLLECTIONS_AND_RECONCILIATION",
    ]
    assert {account["priority"] for account in accounts["accounts"]} == {
        "REQUIRED",
        "REQUIRED_IF_SEPARATE_BANK_CONTROL",
        "CONDITIONAL",
        "CONDITIONAL_LEGAL_AND_BANK_APPROVAL",
    }
    assert set(accounts["bank_response_fields"].values()) == {"NOT_PROVIDED"}
    assert "KOREONE_CARD_PROGRAM_FUNDING_AND_SETTLEMENT" in {
        account["account_type"] for account in accounts["accounts"]
    }

    card = json.loads(files["KOREONE_CARD_CAPABILITY.json"])
    assert card["status"] == "AWAITING_BANK_CONFIRMATION"
    assert card["bank_card_program_approved"] is False
    assert card["bin_or_iin_allocated"] is False
    assert card["scheme_certified"] is False
    assert card["production_authorized"] is False
    assert card["payment_instruction"] is False
    assert card["required_account_type"] == (
        "KOREONE_CARD_PROGRAM_FUNDING_AND_SETTLEMENT"
    )
    assert {item["bank_response"] for item in card["capabilities"]} == {
        "NOT_PROVIDED"
    }
    assert card["koreone_boundary"]["clear_pan_on_chip"] is False
    assert card["koreone_boundary"]["raw_pii_on_chip"] is False

    rails = json.loads(files["RAILS.json"])
    if bank_slug in {"access-bank-south-africa", "capitec-business", "rmb"}:
        assert rails["status"] == "REQUESTED_CAPABILITIES_NOT_BANK_CONFIRMED"
        assert rails["rails"] == []
        assert rails["requested_capabilities"]
    else:
        assert rails["status"] == "CONFIGURED_TARGET_NOT_LIVE_EVIDENCE"
        assert {rail["rail"] for rail in rails["rails"]} == EXPECTED_RAILS
        assert {rail["live_verification"] for rail in rails["rails"]} == {
            "PENDING_BANK_SANDBOX_VALIDATION"
        }

    portal = json.loads(files["PORTAL_OBSERVATIONS.json"])
    assert portal["pack_delivery_dependency"] is False
    assert portal["sandbox_status"] in {
        "PENDING_BANK_CONFIGURATION",
        "PENDING_BANK_CHANNEL_NOMINATION",
    }

    access = json.loads(files["KORENET_ACCESS_REQUIREMENTS.json"])
    assert access["jwt"]["status"] == "NOT_ISSUED"
    assert access["jwt"]["value_in_pack"] is False
    assert access["lick"]["status"] == "NOT_ISSUED"
    assert access["lick"]["value_in_pack"] is False
    assert access["production_authority_granted"] is False

    ingestion = json.loads(files["CREDENTIAL_INGESTION_PLAN.json"])
    assert ingestion["status"] == "COLLECTION_ONLY_NOT_EXECUTED"
    assert ingestion["contains_secret_material"] is False
    assert ingestion["stages"]

    launch = json.loads(files["LAUNCH_DATA_COLLECTION.json"])
    assert launch["status"] == "AWAITING_BANK_AND_OPERATOR_INPUT"
    assert launch["launch_authorized"] is False
    assert launch["payment_instruction"] is False
    assert {item["value"] for item in launch["values"]} == {"NOT_PROVIDED"}

    for name in (
        f"pdf/{bank_slug}-engagement-letter.pdf",
        f"pdf/{bank_slug}-onboarding-pack.pdf",
        f"pdf/{bank_slug}-credential-collection-and-ingestion.pdf",
        f"pdf/{bank_slug}-launch-data-collection.pdf",
    ):
        assert files[name].startswith(b"%PDF-")
        assert len(files[name]) > 1_000

    for name in (
        f"pdf/{bank_slug}-engagement-letter.pdf",
        f"pdf/{bank_slug}-onboarding-pack.pdf",
    ):
        pdf_text = " ".join(
            page.extract_text() or ""
            for page in PdfReader(io.BytesIO(files[name])).pages
        )
        assert "PRIMARY_ZAR_CORPORATE_TRANSACTIONAL" in pdf_text
        assert "ZAR_PAYROLL_AND_BULK_DISBURSEMENT" in pdf_text
        assert "ZAR_COLLECTIONS_AND_RECONCILIATION" in pdf_text
        assert "KOREONE_CARD_PROGRAM_FUNDING_AND_SETTLEMENT" in pdf_text
        assert "KOREONE_CARD_CAPABILITY" in pdf_text
        assert "bin_iin_sponsorship" in pdf_text
        assert "three_d_secure" in pdf_text
        assert "CONDITIONAL_LEGAL_AND_BANK_APPROVAL" in pdf_text

    payroll = json.loads(files["PAYROLL_SERVICE_REQUEST.json"])
    assert payroll["payment_instruction"] is False
    assert payroll["production_execution_authorized"] is False
    assert payroll["contains_employee_or_beneficiary_data"] is False
    assert payroll["contains_amount_or_value_date"] is False
    assert payroll["synthetic_data_only"] is True
    assert payroll["native_bank_format"] is False
    assert payroll["input_format_status"] == (
        "INTERNAL_CSV_SCHEDULE_AWAITING_BANK_CONVERSION"
    )

    payroll_rows = list(
        csv.DictReader(
            io.StringIO(
                files[f"payroll/{bank_slug}-synthetic-nonvalue-payroll-uat.csv"].decode(
                    "ascii"
                )
            )
        )
    )
    assert len(payroll_rows) == 2
    assert {row["Amount"] for row in payroll_rows} == {"0.00"}
    assert all(row["AccountNumber"].startswith("SANDBOX-") for row in payroll_rows)
    assert all(row["BranchCode"] == "SANDBOX" for row in payroll_rows)
    assert all(row["BeneficiaryName"].startswith("SYNTHETIC ") for row in payroll_rows)
    assert (
        b"not a certified native bank, ACB or"
        in files["payroll/FORMAT_CONFIRMATION_REQUIRED.md"]
    )

    if bank_slug == "access-bank-south-africa":
        engagement = files["source/ENGAGEMENT_LETTER_ACCESS_BANK_SA_2026-08-11.md"]
        assert b"Payroll services and supervised implementation run" in engagement
        assert b"is not itself a payroll instruction" in engagement

    manifest = json.loads(files["MANIFEST.json"])
    assert manifest["contains_secret_material"] is False
    assert {entry["path"] for entry in manifest["files"]} == expected_files - {
        "MANIFEST.json"
    }
    for entry in manifest["files"]:
        content = files[entry["path"]]
        assert entry["size"] == len(content)
        assert entry["sha256"] == hashlib.sha256(content).hexdigest()

    sidecar = output.with_suffix(output.suffix + ".sha256").read_text(encoding="ascii")
    assert (
        sidecar == f"{hashlib.sha256(output.read_bytes()).hexdigest()}  {output.name}\n"
    )


@pytest.mark.parametrize("bank_slug", BANK_SLUGS)
def test_pack_build_is_deterministic(tmp_path: Path, bank_slug: str) -> None:
    first_dir = tmp_path / "first"
    second_dir = tmp_path / "second"

    first = MODULE.build_pack(MODULE.BANKS[bank_slug], first_dir)
    second = MODULE.build_pack(MODULE.BANKS[bank_slug], second_dir)

    assert first.read_bytes() == second.read_bytes()


def test_unknown_bank_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unsupported bank"):
        MODULE._selected_banks(["unknown-bank"])


def test_dashboard_snapshot_is_evidence_backed(tmp_path: Path) -> None:
    pack_paths = [MODULE.build_pack(MODULE.BANKS[slug], tmp_path) for slug in BANK_SLUGS]
    snapshot = MODULE._dashboard_snapshot(pack_paths)

    assert snapshot["statusVocabulary"] == ["PASS", "FAIL", "MISSING", "UNKNOWN"]
    assert snapshot["summary"]["totalBundles"] == len(BANK_SLUGS)
    assert snapshot["summary"]["integrityPassed"] == len(BANK_SLUGS)
    assert snapshot["summary"]["documentSetsPassed"] == len(BANK_SLUGS)
    assert snapshot["summary"]["onboardingComplete"] == 0
    assert snapshot["summary"]["statusCounts"] == {
        "PASS": len(BANK_SLUGS) * 2,
        "FAIL": 0,
        "MISSING": len(BANK_SLUGS) * 5,
        "UNKNOWN": 0,
    }
    assert {bundle["overallStatus"] for bundle in snapshot["bundles"]} == {"MISSING"}
    assert all(bundle["pdfCount"] == 4 for bundle in snapshot["bundles"])
    assert all(bundle["containsSecretMaterial"] is False for bundle in snapshot["bundles"])
