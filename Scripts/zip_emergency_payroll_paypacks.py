#!/usr/bin/env python3
"""Zip Full_Pay_Pack_7.7.7.pdf artifacts for an emergency payroll run."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PAYPACK_VERSION = "7.7.7"
FULL_PACK_NAME = f"Full_Pay_Pack_{PAYPACK_VERSION}.pdf"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runbook", nargs="?", default="EPR-RB-20260607211128-BCB3D24B")
    parser.add_argument(
        "--output",
        default="",
        help="Zip output path (default: <runbook-dir>/PayPack-7.7.7-<runbook>.zip)",
    )
    args = parser.parse_args()

    runbook = args.runbook
    pack_dir = REPO / "deployments/sovereign_evidence/emergency_payroll" / runbook
    payments_root = pack_dir / "payments"
    if not payments_root.is_dir():
        print(f"ERROR: missing {payments_root}", file=sys.stderr)
        return 2

    zip_path = Path(args.output) if args.output else pack_dir / f"PayPack-{PAYPACK_VERSION}-{runbook}.zip"
    zip_path.parent.mkdir(parents=True, exist_ok=True)

    index_path = pack_dir / "payments" / "PAYMENTS_INDEX.json"
    folders: list[dict] = []
    if index_path.is_file():
        idx = json.loads(index_path.read_text(encoding="utf-8"))
        folders = idx.get("folders") or []

    entries: list[dict] = []
    missing: list[str] = []

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if folders:
            for row in folders:
                bid = str(row.get("beneficiaryId", ""))
                folder_name = str(row.get("folder", ""))
                pdf_path = payments_root / folder_name / FULL_PACK_NAME
                if not pdf_path.is_file():
                    missing.append(bid or folder_name)
                    continue
                arcname = f"{folder_name}/{FULL_PACK_NAME}"
                zf.write(pdf_path, arcname)
                entries.append(
                    {
                        "beneficiaryId": bid,
                        "beneficiaryName": row.get("beneficiaryName"),
                        "folder": folder_name,
                        "zipPath": arcname,
                        "bytes": pdf_path.stat().st_size,
                        "sha256": _sha256(pdf_path),
                    }
                )
        else:
            for pdf_path in sorted(payments_root.glob(f"*/{FULL_PACK_NAME}")):
                folder_name = pdf_path.parent.name
                arcname = f"{folder_name}/{FULL_PACK_NAME}"
                zf.write(pdf_path, arcname)
                entries.append(
                    {
                        "folder": folder_name,
                        "zipPath": arcname,
                        "bytes": pdf_path.stat().st_size,
                        "sha256": _sha256(pdf_path),
                    }
                )

        manifest = {
            "payPackVersion": PAYPACK_VERSION,
            "runbookId": runbook,
            "generatedAtUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "pdfFileName": FULL_PACK_NAME,
            "packCount": len(entries),
            "missingCount": len(missing),
            "missingBeneficiaryIds": missing,
            "entries": entries,
        }
        manifest_json = json.dumps(manifest, indent=2)
        zf.writestr("PAYPACK_ZIP_INDEX.json", manifest_json)

    (pack_dir / "paypack_zip_manifest.json").write_text(
        json.dumps(
            {
                **manifest,
                "zipPath": str(zip_path),
                "zipBytes": zip_path.stat().st_size,
                "zipSha256": _sha256(zip_path),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        json.dumps(
            {
                "payPackVersion": PAYPACK_VERSION,
                "packCount": len(entries),
                "missingCount": len(missing),
                "zipPath": str(zip_path),
                "zipBytes": zip_path.stat().st_size,
            },
            indent=2,
        )
    )
    if missing:
        print(f"WARNING: missing {len(missing)} Full_Pay_Pack PDFs", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
