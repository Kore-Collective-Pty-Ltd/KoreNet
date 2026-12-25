#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The Scribe - generate LICK-signed employment contracts for all CRM payroll employees."""
from __future__ import annotations

import argparse
import json
import sys
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

RUNBOOK_ID = "RB-PAYROLL-EMPLOYMENT-CONTRACTS-SA-LABOUR-V1"
DEFAULT_OUT = REPO / "artifacts" / "employment-contracts" / "sa-labour-submission"


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_lick_key() -> bytes:
    from korenet_infrastructure.sovereign._evidence import load_hmac_key_from_env
    from korenet_infrastructure.sovereign.payroll_letterhead_pdf import _load_lick_key

    try:
        return load_hmac_key_from_env()
    except Exception:
        return _load_lick_key().encode("utf-8")


def _load_employees() -> List[Dict[str, Any]]:
    from korenet_infrastructure.sovereign.emergency_payroll_crm import (
        EmergencyPayrollCrmClient,
        warmup_crm_payroll_auth,
    )

    warmup_crm_payroll_auth()
    client = EmergencyPayrollCrmClient()
    roster = client.fetch_payroll_roster_from_crm(status="ACTIVE", payable_only=False)
    rows = roster.get("all_employees") or roster.get("employees") or []
    employees: List[Dict[str, Any]] = []
    for row in rows:
        eid = str(row.get("beneficiaryId") or row.get("employee_id") or "")
        if not eid:
            continue
        profile = client.fetch_employee_full_profile(eid) or {}
        employees.append(
            {
                "employee_id": eid,
                "full_name": str(
                    profile.get("full_name")
                    or row.get("destinationAccountHolder")
                    or row.get("full_name")
                    or eid
                ),
                "position": profile.get("position")
                or row.get("position")
                or "Employee",
                "department": profile.get("department")
                or row.get("department")
                or "KoreNet Operations",
                "salary_usd": float(
                    profile.get("salary_usd") or row.get("amount") or 0
                ),
                "currency": str(
                    profile.get("currency") or row.get("currency") or "ZAR"
                ).upper(),
                "email": profile.get("email") or row.get("email"),
                "physical_address": profile.get("physical_address")
                or row.get("physical_address"),
                "start_date": profile.get("start_date") or row.get("start_date"),
                "status": profile.get("status") or row.get("status") or "ACTIVE",
            }
        )
    return employees


def run(*, execute: bool, output_dir: Path) -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.employment_contract_generator import (
        build_contract_evidence,
        contract_pdf_filename,
        generate_contract_pdf,
    )

    correlation_id = f"SCRIBE-EMP-CONTRACTS-{uuid.uuid4()}"
    contract_date = _utcnow()
    employees = _load_employees()
    lick_key = _resolve_lick_key() if execute else b"dry-run-key"

    contracts_dir = output_dir / "contracts"
    evidence_dir = output_dir / "evidence"
    contracts_dir.mkdir(parents=True, exist_ok=True)
    evidence_dir.mkdir(parents=True, exist_ok=True)

    manifest_contracts: List[Dict[str, Any]] = []
    progress_every = max(
        1, int(__import__("os").environ.get("CONTRACT_PROGRESS_EVERY", "25"))
    )

    for idx, employee in enumerate(employees, start=1):
        eid = employee["employee_id"]
        evidence, signatures = build_contract_evidence(
            employee,
            correlation_id=correlation_id,
            runbook_id=RUNBOOK_ID,
            contract_date=contract_date,
            lick_key=lick_key,
        )
        pdf_name = contract_pdf_filename(employee["full_name"], eid)
        pdf_path = contracts_dir / pdf_name
        if execute:
            generate_contract_pdf(pdf_path, evidence)
            evidence_path = (
                evidence_dir
                / f"contract-{eid}-{signatures['canonical_sha256'][:12]}.json"
            )
            evidence_path.write_text(
                json.dumps(
                    {
                        "canonical_sha256": signatures["canonical_sha256"],
                        "evidence": evidence,
                        "lick_signature_hex": signatures["document_lick_hex"],
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
        manifest_contracts.append(
            {
                "employeeId": eid,
                "fullName": employee["full_name"],
                "pdf": pdf_name,
                "contractId": evidence["contractId"],
                "signatures": signatures,
            }
        )
        if idx == 1 or idx % progress_every == 0 or idx == len(employees):
            print(
                json.dumps(
                    {
                        "progress": {
                            "completed": idx,
                            "total": len(employees),
                            "employeeId": eid,
                        }
                    }
                ),
                flush=True,
            )

    date_tag = contract_date[:10]
    manifest = {
        "runbookId": RUNBOOK_ID,
        "scribeAgent": "the-scribe",
        "correlationId": correlation_id,
        "status": "COMPLETED" if execute else "DRY_RUN",
        "employeeCount": len(manifest_contracts),
        "outputDir": str(output_dir),
        "timestampUtc": contract_date,
        "contracts": manifest_contracts,
    }
    manifest_path = output_dir / "submission-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    zip_path = output_dir / f"sa-labour-employment-contracts-{date_tag}.zip"
    if execute:
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("manifest.json", json.dumps(manifest, indent=2))
            for entry in manifest_contracts:
                pdf = contracts_dir / entry["pdf"]
                if pdf.is_file():
                    zf.write(pdf, entry["pdf"])

    result = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "employeeCount": len(manifest_contracts),
        "manifestPath": str(manifest_path),
        "zipPath": str(zip_path) if execute else None,
        "status": manifest["status"],
    }
    print(json.dumps(result, indent=2))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate LICK-signed employment contracts for CRM payroll."
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Generate PDFs and zip (default dry-run counts only)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Count employees only")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    execute = args.execute and not args.dry_run
    run(execute=execute, output_dir=args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
