#!/usr/bin/env python3
"""Seed artifacts/emergency_payroll/last-run.json from a prior orchestration_summary."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEFAULT_SRC = (
    REPO
    / "deployments/sovereign_evidence/emergency_payroll"
    / "EPR-RB-20260602193903-5CFE8B1D/orchestration_summary.json"
)
DEST = REPO / "artifacts/emergency_payroll/last-run.json"


def main() -> int:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SRC
    summary = json.loads(src.read_text(encoding="utf-8"))
    out = {
        "1_execution_status": summary.get("execution_status", "READY"),
        "4_employee_payment_summary": [
            {
                "beneficiary_id": p["beneficiary_id"],
                "amount": p["amount"],
                "currency": p["currency"],
                "status": p["status"],
                "rail": p["rail"],
            }
            for p in summary.get("employee_payments", [])
        ],
        "5_korechain_anchor": summary.get("korechain_anchor", ""),
        "korechain_anchor": summary.get("korechain_anchor", ""),
        "6_runbook_id": summary.get("runbook_id", ""),
        "6_audit_reference": summary.get("audit_reference", ""),
        "seeded_from": str(src),
    }
    DEST.parent.mkdir(parents=True, exist_ok=True)
    DEST.write_text(json.dumps(out, indent=2), encoding="utf-8")
    settled = sum(
        1 for r in out["4_employee_payment_summary"] if r.get("status") == "SETTLED"
    )
    print(f"Seeded {DEST} with {settled} SETTLED payments, runbook {out['6_runbook_id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
