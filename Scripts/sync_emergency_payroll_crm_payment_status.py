#!/usr/bin/env python3
"""Sync emergency-payroll payment status to CRM — phase5 of
RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1.

Runbook orchestrator: Scripts/execute_consolidated_payroll_realise_v1.py
  (PHASE_SCRIPTS["phase5_sync"][0]; invoked via run_script with
  KORENET_RUNBOOK_ID / KORENET_CORRELATION_ID / KORENET_RUNBOOK_PARAMETERS
  in env — the same contract as the two sibling refresh scripts).

What it does:
  1. Locates the emergency-payroll evidence pack
     (deployments/sovereign_evidence/emergency_payroll/<runbook>/
     evidence_pack.json + reconciliation_report.json). The runbook dir is
     taken from --runbook / KORENET_EMERGENCY_PAYROLL_RUNBOOK /
     parameters.emergencyPayrollRunbook, else the newest evidence dir.
  2. Reads the per-employee payment rows and their reconciliation verdicts.
  3. Pushes the rows to the CRM payroll sync-settlement endpoint via
     EmergencyPayrollCrmClient.sync_payroll_payment_status and mirrors the
     case update via update_case_status — the same client calls the sibling
     refresh scripts make.
  4. Writes crm_payment_status_sync.json next to the evidence pack.

Truthfulness contract:
  - Only bank/recon-confirmed rows are reported as settled evidence; the CRM
    payload carries the reconciliation status verbatim. This script never
    asserts settlement that the evidence does not show.
  - Missing evidence pack or unreadable artifacts = exit 2 (fail closed).
  - CRM unreachable / unconfigured is reported, not hidden: exit 1 with the
    detail in the report (the phase5 caller treats non-zero as non-fatal but
    recorded).
  - No money moves here; this is a status sync only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import types
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

try:
    from dotenv import load_dotenv

    load_dotenv(REPO / ".env")
except ImportError:
    pass

_infra = types.ModuleType("korenet_infrastructure")
_infra.__path__ = [str(REPO / "korenet_infrastructure")]
_sovereign = types.ModuleType("korenet_infrastructure.sovereign")
_sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
sys.modules.setdefault("korenet_infrastructure", _infra)
sys.modules["korenet_infrastructure.sovereign"] = _sovereign

from korenet_infrastructure.sovereign.emergency_payroll_crm import (  # noqa: E402
    EmergencyPayrollCrmClient,
)

EVIDENCE_ROOT = REPO / "deployments" / "sovereign_evidence" / "emergency_payroll"
DEFAULT_RUNBOOK = "EPR-RB-20260607211128-BCB3D24B"  # same default as siblings
CONFIRMED_STATUSES = {"SETTLED", "CONFIRMED", "COMPLETED", "MATCHED", "RTGS_CONFIRMED",
                      "IBAN_AMD_CONFIRMED", "GPI_CONFIRMED"}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _runbook_parameters() -> Dict[str, Any]:
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def _resolve_runbook(explicit: Optional[str]) -> str:
    if explicit and explicit.strip():
        return explicit.strip()
    env = os.environ.get("KORENET_EMERGENCY_PAYROLL_RUNBOOK", "").strip()
    if env:
        return env
    param = str(_runbook_parameters().get("emergencyPayrollRunbook") or "").strip()
    if param:
        return param
    # Newest evidence dir that actually contains an evidence pack.
    if EVIDENCE_ROOT.is_dir():
        candidates = [
            d for d in EVIDENCE_ROOT.iterdir()
            if d.is_dir() and (d / "evidence_pack.json").is_file()
        ]
        if candidates:
            return max(candidates, key=lambda d: d.stat().st_mtime).name
    return DEFAULT_RUNBOOK


def _load_json(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise SystemExit(f"FAIL: unreadable {path}: {exc}") from exc
    return data if isinstance(data, dict) else {}


def _payment_rows(pack: Dict[str, Any], recon: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Merge evidence_pack payments with reconciliation_report lines. Status is
    taken from the reconciliation verdict where present — never upgraded."""
    recon_lines = {
        str(line.get("beneficiary_id")): line
        for line in (recon.get("lines") or [])
        if isinstance(line, dict)
    }
    rows: List[Dict[str, Any]] = []
    for payment in pack.get("employee_payments") or []:
        if not isinstance(payment, dict):
            continue
        bid = str(payment.get("beneficiary_id") or payment.get("beneficiaryId") or "")
        line = recon_lines.get(bid, {})
        recon_status = str(
            line.get("reconciliation_status")
            or payment.get("reconciliation_status")
            or payment.get("status")
            or ""
        )
        bank_ack = line.get("bank_ack") or payment.get("bank_ack") or ""
        rows.append(
            {
                "beneficiaryId": bid,
                "amount": payment.get("amount"),
                "currency": payment.get("currency"),
                "rail": payment.get("rail"),
                "status": str(payment.get("status") or "UNVERIFIED"),
                "reconciliationStatus": recon_status or "UNRECONCILED",
                "bankAck": bank_ack,
                "uetr": line.get("uetr") or payment.get("eft_reference") or "",
                "settlementStatus": line.get("settlement_status")
                or payment.get("settlement_status"),
            }
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "runbook",
        nargs="?",
        default=None,
        help="Emergency payroll runbook dir name under "
             "deployments/sovereign_evidence/emergency_payroll/",
    )
    args = parser.parse_args()

    runbook = _resolve_runbook(args.runbook)
    root = EVIDENCE_ROOT / runbook
    pack_path = root / "evidence_pack.json"
    recon_path = root / "reconciliation_report.json"

    if not pack_path.is_file():
        print(f"FAIL: missing evidence pack {pack_path}", file=sys.stderr)
        return 2

    pack = _load_json(pack_path)
    recon = _load_json(recon_path) if recon_path.is_file() else {}
    rows = _payment_rows(pack, recon)
    if not rows:
        print(f"FAIL: no employee_payments rows in {pack_path}", file=sys.stderr)
        return 2

    confirmed = sum(
        1 for r in rows
        if str(r.get("reconciliationStatus", "")).upper() in CONFIRMED_STATUSES
        or r.get("bankAck")
    )

    report: Dict[str, Any] = {
        "runbook_id": runbook,
        "synced_at_utc": _now(),
        "source": "sync_emergency_payroll_crm_payment_status",
        "parentRunbookId": os.environ.get("KORENET_RUNBOOK_ID", ""),
        "correlationId": os.environ.get("KORENET_CORRELATION_ID", ""),
        "employee_count": len(rows),
        "recon_confirmed_count": confirmed,
        "payment_sync": {"success": False, "detail": "not attempted"},
        "case_update": {"success": False, "detail": "not attempted"},
    }

    client = EmergencyPayrollCrmClient(dict(os.environ))
    payroll_run_date = str(pack.get("generated_at") or pack.get("payroll_run_date") or "")[:10]

    try:
        pay_sync = client.sync_payroll_payment_status(
            runbook_id=runbook,
            employee_payments=rows,
            payroll_run_date=payroll_run_date,
        )
        report["payment_sync"] = {
            "success": pay_sync.success,
            "updated": pay_sync.employees_synced,
            "detail": pay_sync.detail,
            "mode": pay_sync.mode,
            "case_id": pay_sync.case_id,
        }
    except Exception as exc:  # noqa: BLE001 — report, never hide
        report["payment_sync"] = {"success": False, "detail": f"{type(exc).__name__}: {exc}"}

    try:
        case_sync = client.update_case_status(
            f"CRM-EPR-{runbook}",
            runbook_id=runbook,
            phase="PAYMENT_STATUS_SYNCED",
            execution_status="READY" if report["payment_sync"].get("success") else "SYNC_PENDING",
            employee_payments=rows,
            korechain_anchor=str(pack.get("korechain_anchor") or ""),
            pasa_batch=str(pack.get("eft_batch_reference") or ""),
            swift_mx_batch=f"SWIFT-MX-BATCH-{runbook}",
        )
        report["case_update"] = {
            "success": case_sync.success,
            "case_id": case_sync.case_id,
            "detail": case_sync.detail,
            "mode": case_sync.mode,
        }
    except Exception as exc:  # noqa: BLE001
        report["case_update"] = {"success": False, "detail": f"{type(exc).__name__}: {exc}"}

    out_path = root / "crm_payment_status_sync.json"
    out_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    print(json.dumps(report, indent=2, default=str))
    print(f"sync_report={out_path}")

    # Exit 0 when the CRM accepted (API) or deliberately degraded to local
    # evidence; exit 1 when the sync genuinely failed so phase5 records it.
    sync_ok = bool(report["payment_sync"].get("success"))
    return 0 if sync_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
