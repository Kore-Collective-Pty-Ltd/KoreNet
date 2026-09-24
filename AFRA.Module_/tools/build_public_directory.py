from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_PATH = REPOSITORY_ROOT / "AFRA.Module" / "wwwroot" / "data" / "directory.json"
SNAPSHOT_DATE = "2026-08-14"
DOCUMENT_EXTENSIONS = {".docx", ".json", ".md", ".pdf", ".txt"}
SKIPPED_PARTS = {
    ".git",
    ".venv",
    "__pycache__",
    "bin",
    "deliverables",
    "node_modules",
    "obj",
}
EXCLUDED_NAME_MARKERS = {"finding", "generator", "instruction", "locator", "template"}


def _read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as source:
        value = json.load(source)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return value


def _source_path(path: Path) -> str:
    return path.relative_to(REPOSITORY_ROOT).as_posix()


def _display_name(stem: str) -> str:
    without_timestamp = re.sub(r"_20\d{6}(?:_\d{6})?(?:_APPROVED)?$", "", stem)
    without_identifier = re.sub(r"_[A-Z]{2,}(?:-[A-Z0-9]+){2,}$", "", without_timestamp)
    return re.sub(r"\s+", " ", without_identifier.replace("_", " ")).strip()


def _record_date(stem: str) -> str | None:
    match = re.search(r"(20\d{6})", stem)
    if not match:
        return None
    compact = match.group(1)
    return f"{compact[:4]}-{compact[4:6]}-{compact[6:]}"


def _latest_license_summary() -> Path:
    summaries = list(REPOSITORY_ROOT.glob("banking_licenses_*/ISSUANCE_SUMMARY_*.json"))
    if not summaries:
        raise FileNotFoundError("No banking license issuance summary was found")
    return max(summaries, key=lambda path: _read_json(path).get("issuance_timestamp", ""))


def _license_records() -> list[dict[str, Any]]:
    summary_path = _latest_license_summary()
    summary = _read_json(summary_path)
    issued_at = summary.get("issuance_timestamp")
    records: list[dict[str, Any]] = []

    for license_record in summary.get("licenses_issued", []):
        if not isinstance(license_record, dict):
            continue
        records.append(
            {
                "id": license_record.get("license_id"),
                "category": "licenses",
                "title": f"{license_record.get('entity', 'Unknown entity')} license record",
                "entity": license_record.get("entity"),
                "recordType": "Banking and regulatory license",
                "recordedStatus": license_record.get("status", "NOT_RECORDED"),
                "verification": "EXTERNAL_VERIFICATION_NOT_ESTABLISHED",
                "verificationLabel": "Repository record; external issuer verification not established",
                "recordedAt": issued_at,
                "sourceLabel": "Latest repository issuance summary",
                "sourcePath": _source_path(summary_path),
                "identifiers": [
                    value
                    for value in (
                        license_record.get("license_id"),
                        license_record.get("sarb_reference"),
                    )
                    if value
                ],
            }
        )

    for entity in ("African Financial Regulatory Authority (AFRA)", "African Central Bank (ACB)"):
        records.append(
            {
                "id": f"korenation-authorization-{entity.split()[-1].strip('()').lower()}",
                "category": "licenses",
                "title": f"KoreNation authorization - {entity}",
                "entity": entity,
                "recordType": "Internal sovereign authorization",
                "recordedStatus": "RECORDED",
                "verification": "INTERNAL_MANDATE_RECORD",
                "verificationLabel": "KoreNation mandate record; not presented as external statutory licensure",
                "recordedAt": f"{SNAPSHOT_DATE}T00:00:00Z",
                "sourceLabel": "AFRA website project mandate",
                "sourcePath": None,
                "identifiers": [],
            }
        )

    return records


def _is_vault_certificate(path: Path) -> bool:
    if path.suffix.lower() not in DOCUMENT_EXTENSIONS:
        return False
    if any(part.lower() in SKIPPED_PARTS for part in path.parts):
        return False
    lowered = path.stem.lower()
    if not ("vault" in lowered and ("certificate" in lowered or "cert" in lowered)):
        return False
    return not any(marker in lowered for marker in EXCLUDED_NAME_MARKERS)


def _vault_records() -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for path in sorted(REPOSITORY_ROOT.rglob("*"), key=lambda item: item.as_posix().lower()):
        if not path.is_file() or not _is_vault_certificate(path):
            continue
        source_path = _source_path(path)
        records.append(
            {
                "id": f"vault-artifact:{source_path}",
                "category": "vaults",
                "title": _display_name(path.stem),
                "entity": _display_name(path.stem).split(" Vault ", 1)[0],
                "recordType": "Vault certification artifact",
                "recordedStatus": "ARTIFACT_INDEXED",
                "verification": "ARTIFACT_PRESENCE_ONLY",
                "verificationLabel": "Artifact indexed; issuer and certificate-chain verification not established",
                "recordedAt": _record_date(path.stem),
                "sourceLabel": "Repository vault certificate artifact",
                "sourcePath": source_path,
                "identifiers": [path.stem],
            }
        )
    return records


def _instrument_records() -> list[dict[str, Any]]:
    registry_path = REPOSITORY_ROOT / "data" / "custody" / "instrument_backing_registry.json"
    registry = _read_json(registry_path)
    records: list[dict[str, Any]] = []
    links = registry.get("links", {})
    if not isinstance(links, dict):
        raise ValueError("Instrument registry links must be a JSON object")

    for instrument_id, instrument in links.items():
        if not isinstance(instrument, dict):
            continue
        records.append(
            {
                "id": instrument_id,
                "category": "instruments",
                "title": instrument.get("instrument_name", instrument_id),
                "entity": instrument.get("custodian"),
                "recordType": "Instrument backing-link record",
                "recordedStatus": instrument.get("coverage_status", "NOT_RECORDED"),
                "verification": "INTERNAL_BACKING_LINK_ONLY",
                "verificationLabel": "Internal backing link; external instrument and custody certification not established",
                "recordedAt": instrument.get("linked_at"),
                "sourceLabel": "Canonical custody instrument-backing registry",
                "sourcePath": _source_path(registry_path),
                "identifiers": [
                    value
                    for value in (instrument_id, instrument.get("isin"))
                    if value
                ],
                "details": {
                    "currency": instrument.get("currency"),
                    "custodian": instrument.get("custodian"),
                    "backingBank": instrument.get("backing_bank"),
                },
            }
        )
    return records


def build_directory() -> dict[str, Any]:
    records = _license_records() + _vault_records() + _instrument_records()
    records.sort(key=lambda record: (record["category"], record["title"].casefold(), record["id"]))
    counts = {
        category: sum(record["category"] == category for record in records)
        for category in ("licenses", "vaults", "instruments")
    }
    return {
        "schemaVersion": "1.0.0",
        "snapshotDate": SNAPSHOT_DATE,
        "canonicalHost": "https://afra.korenet.cloud",
        "disclosure": (
            "Directory inclusion confirms only the repository record described by each entry. "
            "It does not independently establish statutory licensure, issuer authority, asset value, "
            "custody, certificate-chain validity, or external-registry acceptance."
        ),
        "counts": {**counts, "total": len(records)},
        "records": records,
    }


def main() -> None:
    directory = build_directory()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8", newline="\n") as destination:
        json.dump(directory, destination, indent=2, ensure_ascii=True)
        destination.write("\n")
    print(json.dumps(directory["counts"], sort_keys=True))


if __name__ == "__main__":
    main()