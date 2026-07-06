#!/usr/bin/env python3
"""
KoreNet SharePoint Migration Script
Uploads all existing local documents to SharePoint (docs.korenet.cloud).
Run once to migrate legacy artifacts from local filesystem to the sovereign store.
"""
from __future__ import annotations

import os
import sys
import json
from pathlib import Path
from datetime import datetime, timezone
from typing import Iterator

# Force UTF-8 output on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]

# Add repo root to path
sys.path.insert(0, str(Path(__file__).parent))

from korenet_infrastructure.services.sharepoint_document_service import (
    SharePointDocumentService,
    _FOLDER_MAP,
)

REPO_ROOT = Path(__file__).parent

# ── Routing rules: (glob_pattern, doc_type, subfolder_override) ──────────────
MIGRATION_RULES: list[tuple[str, str, str | None]] = [
    # Pay packs and payment artifacts
    ("**/PAY_PACK_V777_*.pdf",              "pay_pack",      None),
    ("**/FINAL_PACK_V777_*.pdf",            "final_pack",    None),
    ("**/PayPack_v7*.pdf",                  "pay_pack",      None),
    ("**/pay_pack_*.pdf",                   "pay_pack",      None),
    ("**/*pay*pack*.pdf",                   "pay_pack",      None),
    ("**/*deposit*slip*.pdf",               "deposit_slip",  None),
    ("**/*swift*.txt",                      "swift",         None),
    ("**/*MT103*.txt",                      "swift",         None),
    ("**/*MT950*.txt",                      "swift",         None),

    # Vault documents
    ("**/vault_*.pdf",                      "vault",         None),
    ("**/vault_*.json",                     "vault",         None),
    ("**/*vault*proof*.pdf",               "pof",           None),
    ("**/*custody*manifest*.pdf",          "custody",       None),
    ("**/*lick*anchor*.json",              "lick",          None),

    # KIP reports
    ("**/KIP_*.pdf",                        "kip",           None),
    ("**/kip_report_*.pdf",                 "kip",           None),

    # Settlement
    ("**/*settlement*summary*.json",        "settlement",    None),
    ("**/*reconciliation*.json",            "reconciliation",None),
    ("**/*sitrep*.json",                    "sitrep",        None),

    # NCD
    ("**/ncd_*.pdf",                        "ncd",           None),
    ("**/*certificate*.pdf",               "ncd",           None),

    # Operations / build artifacts
    ("**/_acr_build_*.txt",                "build",         None),
    ("**/SCOPE_OF_WORK*.md",               "deployment",    None),
    ("**/docs/*.md",                        "deployment",    None),

    # Proof-packs (bank_docs_output) — bank-facing evidence documents (.txt + .pdf)
    ("**/*PROOF_OF_PAYMENT*.txt",          "pay_pack",      "01 - Payment Packs/Proof of Payment"),
    ("**/*PROOF_OF_PAYMENT*.pdf",          "pay_pack",      "01 - Payment Packs/Proof of Payment"),
    ("**/*BLACKSCREEN*.txt",               "pay_pack",      "01 - Payment Packs/Black Screens"),
    ("**/*BLACKSCREEN*.pdf",               "pay_pack",      "01 - Payment Packs/Black Screens"),
    ("**/*WIRE_CONFIRMATION*.txt",         "swift",         None),
    ("**/*WIRE_CONFIRMATION*.pdf",         "swift",         None),
    ("**/*MT103_CONFIRMATION*.txt",        "swift",         None),
    ("**/*MT103_CONFIRMATION*.pdf",        "swift",         None),
    ("**/*DEPOSIT_SLIP*.txt",              "deposit_slip",  None),
    ("**/*DEPOSIT_SLIP*.pdf",              "deposit_slip",  None),
    ("**/*COMPLIANCE_CERTIFICATE*.txt",    "compliance",    None),
    ("**/*COMPLIANCE_CERTIFICATE*.pdf",    "compliance",    None),
    ("**/*RELEASE_NOTES*.txt",             "pay_pack",      "01 - Payment Packs/Release Notes"),

    # Proposals & grants (governance / legal)
    ("**/*proposal*.md",                   "contract",      "06 - Legal & Compliance/Proposals"),
    ("**/*proposal*.pdf",                  "contract",      "06 - Legal & Compliance/Proposals"),
    ("**/docs/legal/**/*.md",              "compliance",    "06 - Legal & Compliance/Grants & Authorizations"),
    ("**/*operator-authorization*.yaml",   "compliance",    "06 - Legal & Compliance/Grants & Authorizations"),
    ("**/*operator-authorization*.md",     "compliance",    "06 - Legal & Compliance/Grants & Authorizations"),
    ("**/config/sovereign/*grant*.yaml",   "compliance",    "06 - Legal & Compliance/Grants & Authorizations"),
    ("**/config/sovereign/*authorization*.yaml", "compliance", "06 - Legal & Compliance/Grants & Authorizations"),

    # Evidence packs
    ("**/evidence/**/*.md",                "audit",         None),
    ("**/evidence/**/*.json",              "audit",         None),
    ("**/evidence/**/*.pdf",               "audit",         None),
]

# Dirs to skip entirely
SKIP_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv",
    "_publish", "deploy", "services", "KoreNet.API", "KoreNetMobileApp",
    "MSTeamsNotification.Module", "JPM.Module", "Common", "apps",
    ".agents", ".github", ".vscode", ".copilot",
}

def iter_files(rules: list[tuple[str, str, str | None]]) -> Iterator[tuple[Path, str, str | None]]:
    """Yield (path, doc_type, subfolder_override) for each matching file."""
    seen: set[Path] = set()
    for pattern, doc_type, override in rules:
        for match in REPO_ROOT.glob(pattern):
            if not match.is_file():
                continue
            # Skip if any part of the path is in SKIP_DIRS
            if any(part in SKIP_DIRS for part in match.parts):
                continue
            if match in seen:
                continue
            seen.add(match)
            yield match, doc_type, override


def main() -> None:
    svc = SharePointDocumentService()
    results: list[dict] = []
    errors:  list[dict] = []
    total = 0

    print(f"KoreNet SharePoint Migration — {datetime.now(timezone.utc).isoformat()}")
    print(f"Target: https://4one7.sharepoint.com/sites/Docs")
    print("=" * 70)

    for file_path, doc_type, override in iter_files(MIGRATION_RULES):
        total += 1
        rel = file_path.relative_to(REPO_ROOT)
        try:
            result = svc.upload_file(
                file_path,
                doc_type,
                sp_folder=override,
                remote_filename=file_path.name,
                correlation_id=f"MIGRATION-{total:05d}",
            )
            sp_url = result.get("spUrl", "")
            folder  = result.get("folder", "")
            size    = result.get("bytes", 0)
            print(f"  OK  [{doc_type:15s}] {rel.name[:55]:<55s} -> {folder}")
            results.append({"file": str(rel), "spUrl": sp_url, "folder": folder, "bytes": size})
        except Exception as exc:
            print(f"  ERR [{doc_type:15s}] {rel.name[:55]:<55s} -- {str(exc)[:60]}")
            errors.append({"file": str(rel), "error": str(exc)})

    print("=" * 70)
    print(f"Done. Uploaded: {len(results)}  Errors: {len(errors)}  Total found: {total}")

    # Save migration report
    report = {
        "migratedAt": datetime.now(timezone.utc).isoformat(),
        "uploaded": len(results),
        "errors":   len(errors),
        "items":    results,
        "failed":   errors,
    }
    report_path = REPO_ROOT / "_sp_migration_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"Report saved: {report_path}")


if __name__ == "__main__":
    main()
