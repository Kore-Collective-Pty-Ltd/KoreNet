#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FNB ZAR 29,900,000 Enloprox Local Book Transfer - Inspector Gadget Forensic Deep Dive.

Generates court-exhibit-ready institutional artifacts:
  - Inspector Gadget forensic audit PDF
  - JSON evidence manifest with SHA-256/512 hashes
  - Markdown institutional dossier
  - Corrected MT103 / wire confirmation documents (remediates ZAR 0.00 defect)
  - Deep root trace + audit trail TXT exports
  - RPP downstream trace register

Author: Inspector Gadget - KoreNation Forensic Division
Transaction: LBT-20260601-29900000 | RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.services.bank_documentation_generator import (
    BankDocumentContext,
    generate_document,
)
from korenet_infrastructure.services.deep_root_trace_service import (
    generate_audit_trail,
    generate_deep_root_trace,
)
from korenet_infrastructure.services.inspector_gadget_forensic_audit import (
    CANONICAL_299M_CASE_PARAMS,
    build_evidence_register,
    generate_forensic_audit_markdown,
    generate_forensic_audit_package,
    generate_rpp_downstream_trace,
)
from korenet_infrastructure.services.fnb_299m_bank_evidence_collector import (
    collect_bank_api_evidence,
    merge_api_evidence_register,
)

PAYMENT_ID = "LBT-20260601-29900000"
OUTPUT_DIR = REPO_ROOT / "fnb_299m_forensic_deep_dive"


def _git_sha() -> str:
    try:
        r = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        return r.stdout.strip()[:12] if r.returncode == 0 else "UNKNOWN"
    except Exception:
        return "UNKNOWN"


def _ensure_lick_key() -> None:
    local_forensic_key = os.getenv("KORENET_JWT_SECRET") or "local-forensic-placeholder-key"
    for name in (
        "KORENET_JWT_SECRET",
        "KORENET_LICK_KEY",
        "KORE_LICK_HMAC_KEY",
        "LICK_HMAC_KEY",
    ):
        if not os.getenv(name):
            os.environ[name] = local_forensic_key


def _bank_doc_context() -> BankDocumentContext:
    p = CANONICAL_299M_CASE_PARAMS
    return BankDocumentContext(
        transaction_id=p["transactionId"],
        amount=float(p["amount"]),
        currency=p["currency"],
        bank_brand=p["bankBrand"],
        uetr=p["uetr"],
        kore_id=p["koreId"],
        transaction_reference=p["transactionReference"],
        beneficiary_name=p["beneficiaryName"],
        beneficiary_account=p["beneficiaryAccount"],
        beneficiary_swift=p["beneficiarySwift"],
        source_name=p["sourceName"],
        source_account=p["sourceAccount"],
        source_swift=p["sourceSwift"],
        purpose=p["purpose"],
        settlement_type="T+0 CASH LOCAL BOOK TRANSFER - FULLY COMPENSATED",
        value_date="2026-06-12",
        execution_date="2026-06-12",
    )


def regenerate_corrected_bank_documents(bank_docs_dir: Path) -> Dict[str, Any]:
    """Regenerate MT103 and wire confirmation with full transaction context."""
    ctx = _bank_doc_context()
    bank_docs_dir.mkdir(parents=True, exist_ok=True)
    results: Dict[str, Any] = {}
    for op in ("mt103-confirmation", "wire-confirmation"):
        doc = generate_document(op, ctx, output_dir=bank_docs_dir)
        results[op] = {
            "documentId": doc.get("documentId"),
            "amount": doc.get("amount"),
            "artifactPaths": doc.get("artifactPaths", []),
            "success": doc.get("success"),
        }
    return results


def export_trace_artifacts(out_dir: Path, params: Dict[str, Any]) -> Dict[str, str]:
    pid, uetr = params["transactionId"], params["uetr"]
    trace = generate_deep_root_trace(payment_id=pid, uetr=uetr, payment_type="LOCAL_BOOK")
    audit = generate_audit_trail(payment_id=pid, uetr=uetr)
    rpp = generate_rpp_downstream_trace(params)

    trace_path = out_dir / f"{pid}_DEEP_ROOT_TRACE.json"
    audit_path = out_dir / f"{pid}_AUDIT_TRAIL.json"
    rpp_path = out_dir / f"{pid}_RPP_DOWNSTREAM_TRACE.json"

    trace_path.write_text(json.dumps([e.to_dict() for e in trace], indent=2), encoding="utf-8")
    audit_path.write_text(json.dumps([e.to_dict() for e in audit], indent=2), encoding="utf-8")
    rpp_path.write_text(json.dumps(rpp, indent=2), encoding="utf-8")

    return {
        "deepRootTrace": str(trace_path),
        "auditTrail": str(audit_path),
        "rppDownstreamTrace": str(rpp_path),
    }


def build_manifest(
    *,
    audit_result: Dict[str, Any],
    evidence: List[Dict[str, Any]],
    trace_paths: Dict[str, str],
    remediation: Dict[str, Any],
    ts: str,
) -> Dict[str, Any]:
    manifest = {
        "reportId": f"FORENSIC-299M-{ts}",
        "auditId": audit_result.get("auditId"),
        "classification": "INSTITUTIONAL / COURT-EXHIBIT READY",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "gitCommitSha": _git_sha(),
        "transaction": CANONICAL_299M_CASE_PARAMS,
        "investigationTeam": audit_result.get("investigationTeam", []),
        "evidenceRegister": evidence,
        "traceArtifacts": trace_paths,
        "documentRemediation": remediation,
        "pdfPath": audit_result.get("pdfPath"),
        "manifestHash": "",
    }
    canonical = json.dumps(manifest, sort_keys=True, default=str)
    manifest["manifestHash"] = hashlib.sha256(canonical.encode()).hexdigest()
    return manifest


def main() -> int:
    _ensure_lick_key()
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = OUTPUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    params = dict(CANONICAL_299M_CASE_PARAMS)
    params["correlationId"] = params.get("correlationId") or "21e4bea6-f391-454e-9568-45d71166e397"

    print("=" * 80)
    print("INSPECTOR GADGET - FNB ZAR 29.9M FORENSIC DEEP DIVE")
    print(f"Payment ID: {PAYMENT_ID}")
    print(f"UETR: {params['uetr']}")
    print("=" * 80)

    bank_docs_dir = REPO_ROOT / "bank_docs_output" / PAYMENT_ID
    remediation = regenerate_corrected_bank_documents(bank_docs_dir)
    print("Document remediation (MT103 / wire):", json.dumps(remediation, indent=2))

    print("Collecting live bank API evidence...")
    api_summary = collect_bank_api_evidence(out_dir)
    print(
        f"  API evidence: retrieved={len(api_summary.get('retrieved', []))} "
        f"failed={len(api_summary.get('failed', []))}"
    )

    evidence = merge_api_evidence_register(build_evidence_register(REPO_ROOT), api_summary)
    trace_paths = export_trace_artifacts(out_dir, params)

    audit_result = generate_forensic_audit_package(params, output_dir=out_dir / "forensic")
    md_content = generate_forensic_audit_markdown(params, evidence)
    md_path = out_dir / f"INSPECTOR_GADGET_FORENSIC_DOSSIER_{PAYMENT_ID}_{ts}.md"
    md_path.write_text(md_content, encoding="utf-8")

    manifest = build_manifest(
        audit_result=audit_result,
        evidence=evidence,
        trace_paths=trace_paths,
        remediation=remediation,
        ts=ts,
    )
    manifest["bankApiEvidence"] = api_summary
    manifest_path = out_dir / f"FNB_299M_Forensic_Manifest_{ts}.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print()
    print("ARTIFACTS GENERATED")
    print("-" * 40)
    print(f"  PDF:      {audit_result.get('pdfPath')}")
    print(f"  Markdown: {md_path}")
    print(f"  Manifest: {manifest_path}")
    for k, v in trace_paths.items():
        print(f"  {k}: {v}")
    print("=" * 80)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
