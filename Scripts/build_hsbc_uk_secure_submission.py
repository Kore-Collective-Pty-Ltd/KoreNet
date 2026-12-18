"""Build and verify the HSBC UK Kore/NEM secure-submission bundle."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import zipfile
from pathlib import Path
from typing import Any

_GENERATOR_PATH = Path(__file__).with_name("prepare_hsbc_uk_nem_kore_onboarding.py")
_GENERATOR_SPEC = importlib.util.spec_from_file_location(
    "hsbc_onboarding_generator", _GENERATOR_PATH
)
if _GENERATOR_SPEC is None or _GENERATOR_SPEC.loader is None:
    raise RuntimeError("Unable to load HSBC onboarding generator")
_GENERATOR = importlib.util.module_from_spec(_GENERATOR_SPEC)
_GENERATOR_SPEC.loader.exec_module(_GENERATOR)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def build_bundle(
    entity_source: Path,
    internal_values_path: Path | None,
    output_dir: Path,
    kore_address: str,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    package_path = output_dir / "01-hsbc-uk-kore-nem-onboarding.json"
    template_path = output_dir / "02-hsbc-uk-officer-response-template.json"
    engagement_path = output_dir / "03-kore-engagement-letter.md"
    requirements_path = output_dir / "04-hsbc-uk-rail-requirements.json"
    manifest_path = output_dir / "00-submission-manifest.json"
    zip_path = output_dir / "hsbc-uk-kore-nem-secure-submission.zip"

    internal_values = _GENERATOR._load_internal_values(internal_values_path)
    package = _GENERATOR.build_package(entity_source, kore_address, internal_values)
    template = _GENERATOR.build_response_template(package)
    _write_json(package_path, package)
    _write_json(template_path, template)

    engagement_path.write_text(
        "# Request for HSBC UK Officer Review\n\n"
        f"Package: {package['packageId']}\n\n"
        f"Package SHA-256: {package['sha256']}\n\n"
        f"Correlation ID: {package['correlationId']}\n\n"
        "Please review the attached onboarding application and return the officer "
        "response through an approved secure channel. Account activation and rail "
        "availability remain pending HSBC confirmation. This request does not "
        "authorize payments or request payment initiation.\n",
        encoding="utf-8",
    )
    _write_json(requirements_path, {
        "packageId": package["packageId"],
        "packageSha256": package["sha256"],
        "correlationId": package["correlationId"],
        "status": "PENDING_HSBC_RESPONSE",
        "candidateRails": [
            {"rail": rail, "productionAuthorized": False}
            for rail in ("CHAPS", "SWIFT")
        ],
        "paymentInitiation": {"requestedInCurrentApplication": False},
    })
    payload_files = [package_path, template_path, engagement_path, requirements_path]
    manifest = {
        "classification": "CONFIDENTIAL_BANK_ONBOARDING",
        "purpose": "HSBC UK officer review and secure-channel response",
        "packageId": package["packageId"],
        "packageSha256": package["sha256"],
        "correlationId": package["correlationId"],
        "entities": [
            application["applicant"]["entity_code"]
            for application in package["applications"]
        ],
        "status": package["status"],
        "containsCredentials": False,
        "containsPrivateKeys": False,
        "containsSyntheticEvidence": False,
        "financialStateMutated": False,
        "files": [
            {
                "name": path.name,
                "sha256": _sha256(path),
                "bytes": path.stat().st_size,
            }
            for path in payload_files
        ],
    }
    _write_json(manifest_path, manifest)

    zip_path.unlink(missing_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in (manifest_path, *payload_files):
            archive.write(path, arcname=path.name)

    verification = verify_bundle(zip_path)
    return {
        "status": "BUNDLE_VERIFIED",
        "bundle": str(zip_path),
        "bundleSha256": _sha256(zip_path),
        "packageId": package["packageId"],
        "packageSha256": package["sha256"],
        "correlationId": package["correlationId"],
        "entities": manifest["entities"],
        "verifiedFiles": verification["verifiedFiles"],
    }


def verify_bundle(zip_path: Path) -> dict[str, Any]:
    with zipfile.ZipFile(zip_path, "r") as archive:
        names = archive.namelist()
        expected_names = {
            "00-submission-manifest.json",
            "01-hsbc-uk-kore-nem-onboarding.json",
            "02-hsbc-uk-officer-response-template.json",
            "03-kore-engagement-letter.md",
            "04-hsbc-uk-rail-requirements.json",
        }
        if set(names) != expected_names or len(names) != len(expected_names):
            raise ValueError("HSBC bundle contains an unexpected file set")
        manifest = json.loads(archive.read("00-submission-manifest.json"))
        package = json.loads(archive.read("01-hsbc-uk-kore-nem-onboarding.json"))
        template = json.loads(archive.read("02-hsbc-uk-officer-response-template.json"))
        requirements = json.loads(archive.read("04-hsbc-uk-rail-requirements.json"))
        engagement = archive.read("03-kore-engagement-letter.md").decode("utf-8")
        manifest_names = [item["name"] for item in manifest["files"]]
        payload_names = expected_names - {"00-submission-manifest.json"}
        if set(manifest_names) != payload_names or len(manifest_names) != len(payload_names):
            raise ValueError("Bundle manifest must cover every payload file exactly once")
        for item in manifest["files"]:
            content = archive.read(item["name"])
            if len(content) != item["bytes"]:
                raise ValueError(f"Bundle size mismatch: {item['name']}")
            if hashlib.sha256(content).hexdigest() != item["sha256"]:
                raise ValueError(f"Bundle hash mismatch: {item['name']}")

    unsigned = {key: value for key, value in package.items() if key != "sha256"}
    package_hash = hashlib.sha256(
        json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if package_hash != package["sha256"] or package_hash != manifest["packageSha256"]:
        raise ValueError("Bundle package content hash does not match")
    if template["packageId"] != package["packageId"]:
        raise ValueError("Bundle response template packageId does not match")
    if template["packageSha256"] != package_hash:
        raise ValueError("Bundle response template package hash does not match")
    if template["correlationId"] != package["correlationId"]:
        raise ValueError("Bundle response template correlationId does not match")
    if manifest["containsCredentials"] or manifest["containsPrivateKeys"]:
        raise ValueError("Bundle manifest permits credentials or private keys")
    for key in ("packageId", "correlationId"):
        if requirements.get(key) != package[key] or manifest.get(key) != package[key]:
            raise ValueError(f"Bundle identity mismatch: {key}")
    if requirements.get("packageSha256") != package_hash:
        raise ValueError("Bundle rail requirements package hash does not match")
    if package["packageId"] not in engagement or package_hash not in engagement:
        raise ValueError("Bundle engagement letter is not bound to the package")
    rails = requirements.get("candidateRails")
    if (
        requirements.get("status") != "PENDING_HSBC_RESPONSE"
        or not isinstance(rails, list)
        or any(not isinstance(item, dict) for item in rails)
        or [item.get("rail") for item in rails] != ["CHAPS", "SWIFT"]
        or any(item.get("productionAuthorized") is not False for item in rails)
        or requirements.get("paymentInitiation") != {"requestedInCurrentApplication": False}
    ):
        raise ValueError("Bundle must not pre-confirm HSBC rails or request payment initiation")
    return {"verifiedFiles": len(manifest["files"]), "packageSha256": package_hash}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--entity-source",
        type=Path,
        default=Path("create_citibank_ny_treasury_accounts_nem_kore_maiden.py"),
    )
    parser.add_argument("--internal-reconciliation-input", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--kore-address",
        default="169 Trichardt Street, Parkrand, Boksburg, Gauteng, South Africa",
    )
    args = parser.parse_args()
    print(
        json.dumps(
            build_bundle(
                args.entity_source,
                args.internal_reconciliation_input,
                args.output_dir,
                args.kore_address,
            )
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
