#!/usr/bin/env python3
"""Backfill crm_payments.status=SETTLED from emergency payroll evidence pack."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.sovereign.emergency_payroll_crm import (  # noqa: E402
    EmergencyPayrollCrmClient,
)


def _employee_rows_from_pack(pack: dict) -> list[dict]:
    rows = []
    for pay in pack.get("employee_payments") or []:
        rows.append(
            {
                "beneficiaryId": pay.get("beneficiary_id") or pay.get("beneficiaryId"),
                "amount": pay.get("amount"),
                "currency": pay.get("currency"),
                "rail": pay.get("rail"),
                "status": pay.get("status") or "SETTLED",
                "bankAck": pay.get("bank_ack") or pay.get("bankAck"),
                "uetr": pay.get("eft_reference") or pay.get("uetr") or "",
            }
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync CRM payroll payment statuses from evidence")
    parser.add_argument(
        "runbook",
        nargs="?",
        default="EPR-RB-20260607211128-BCB3D24B",
        help="Emergency payroll runbook id",
    )
    parser.add_argument(
        "--evidence-root",
        default=str(REPO / "deployments/sovereign_evidence/emergency_payroll"),
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    pack_path = Path(args.evidence_root) / args.runbook / "evidence_pack.json"
    if not pack_path.is_file():
        summary_path = Path(args.evidence_root) / args.runbook / "orchestration_summary.json"
        if summary_path.is_file():
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            pack = {"employee_payments": summary.get("employee_payments", [])}
            generated_at = summary.get("generated_at") or ""
        else:
            print(f"Missing evidence pack: {pack_path}", file=sys.stderr)
            return 1
    else:
        pack = json.loads(pack_path.read_text(encoding="utf-8"))
        generated_at = pack.get("generated_at") or ""

    rows = _employee_rows_from_pack(pack)
    if not rows:
        print("No employee_payments in evidence", file=sys.stderr)
        return 1

    if args.dry_run:
        settled = sum(1 for r in rows if str(r.get("status", "")).upper() == "SETTLED")
        print(json.dumps({"runbook": args.runbook, "rows": len(rows), "settled": settled}, indent=2))
        return 0

    client = EmergencyPayrollCrmClient(dict(os.environ))
    result = client.sync_payroll_payment_status(
        runbook_id=args.runbook,
        employee_payments=rows,
        payroll_run_date=str(generated_at)[:10],
    )
    print(
        json.dumps(
            {
                "runbook": args.runbook,
                "success": result.success,
                "updated": result.employees_synced,
                "mode": result.mode,
                "detail": result.detail,
            },
            indent=2,
        )
    )
    return 0 if result.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
