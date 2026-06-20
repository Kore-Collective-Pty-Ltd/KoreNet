#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Import all payroll salaries added but not yet imported into the emergency payroll roster."""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.sovereign.emergency_payroll_employee_pack import (  # noqa: E402
    employee_pack_input_from_config,
    import_new_employee_roster,
)
from korenet_infrastructure.sovereign.emergency_payroll_new_employees import (  # noqa: E402
    detect_new_payroll_employees,
    imported_beneficiary_ids_from_registry,
    load_known_new_employees,
    load_pending_secondary_employees,
)

ARTIFACTS = REPO / "artifacts" / "emergency_payroll"
REGISTRY = ARTIFACTS / "imported-salaries-registry.json"
EVIDENCE = REPO / "evidence" / "payroll-salary-import"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_registry() -> dict:
    if REGISTRY.is_file():
        return json.loads(REGISTRY.read_text(encoding="utf-8"))
    return {"version": "1.0.0", "imports": []}


def _save_registry(data: dict) -> None:
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def import_pending_salaries(
    *,
    correlation_id: str,
    secondary: bool = False,
    merge_crm: bool = True,
) -> dict:
    """Import salaries not yet present in the imported-salaries registry."""
    probe = detect_new_payroll_employees()
    known = load_known_new_employees()
    secondary = load_pending_secondary_employees()
    registry = _load_registry()
    imported_ids = imported_beneficiary_ids_from_registry(registry)

    pending: list[dict] = []
    seen: set[str] = set()
    for source_rows, source in (
        (probe.get("newEmployees") or [], "probe"),
        (known, "known_config"),
        (secondary, "pending_secondary_config"),
    ):
        for row in source_rows:
            bid = str(row.get("beneficiaryId") or row.get("beneficiary_id") or "")
            if not bid or bid in seen:
                continue
            seen.add(bid)
            already = bid in imported_ids
            if already and not secondary:
                continue
            emp = employee_pack_input_from_config(row if row.get("amount") else {**row, **next((k for k in known if k.get("beneficiaryId") == bid), {})})
            pending.append(
                {
                    "beneficiaryId": bid,
                    "destinationAccountHolder": emp.full_name,
                    "amount": float(emp.amount),
                    "currency": emp.currency,
                    "country": emp.country,
                    "source": source,
                    "importStatus": "SECONDARY_PENDING" if secondary and already else "IMPORTED",
                }
            )

    roster = import_new_employee_roster(merge_crm=merge_crm)
    batch_id = f"IMP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    import_record = {
        "batchId": batch_id,
        "correlationId": correlation_id,
        "importedAt": _utcnow(),
        "secondaryRun": secondary,
        "employeeCount": len(pending),
        "employees": pending,
        "rosterPath": roster.get("rosterPath"),
    }
    registry.setdefault("imports", []).append(import_record)
    registry["lastImport"] = import_record
    registry["totalImportedEmployees"] = len(
        {e["beneficiaryId"] for imp in registry["imports"] for e in imp.get("employees") or []}
    )
    _save_registry(registry)

    report = {
        "ok": len(pending) > 0 or secondary,
        "batchId": batch_id,
        "correlationId": correlation_id,
        "importedCount": len(pending),
        "pendingSecondaryNote": "Run again with --secondary when 4 additional employees arrive",
        "probe": {
            "newEmployeeCount": probe.get("newEmployeeCount"),
            "priorRunbook": probe.get("priorRunbook"),
            "headcountGap": probe.get("headcountGap"),
            "pendingSecondaryConfigCount": probe.get("pendingSecondaryConfigCount"),
        },
        "headcountGap": probe.get("headcountGap"),
        "roster": roster,
        "registryPath": str(REGISTRY),
        "employees": pending,
    }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="import-pending-payroll-salaries-v1")
    parser.add_argument("--correlation-id", default=os.getenv("CORRELATION_ID", str(uuid.uuid4())))
    parser.add_argument(
        "--secondary",
        action="store_true",
        help="Secondary import pass for additional employees (e.g. 4 more arriving later)",
    )
    parser.add_argument("--no-crm-merge", action="store_true")
    parser.add_argument("--output-json", default=str(ARTIFACTS / "salary-import-latest.json"))
    args = parser.parse_args()

    report = import_pending_salaries(
        correlation_id=args.correlation_id,
        secondary=args.secondary,
        merge_crm=not args.no_crm_merge,
    )
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    sealed = EVIDENCE / f"import-{args.correlation_id[:8]}.json"
    sealed.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    report["evidencePath"] = str(sealed)
    out = Path(args.output_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
