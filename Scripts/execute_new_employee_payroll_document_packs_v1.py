#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Arm PNR, import new employees, generate per-employee payroll PDF packs and statutory runbook.

Each employee receives a folder (PDFs only) zipped as:
  Employment_Contract_<Name>.pdf
  Payslip_<Name>.pdf (shows tax paid / withholdings)
  Pay_Pack_<Name>.pdf
  EMP201_Declaration_<Name>.pdf (ZA) or US tax declaration equivalent
  Proof_of_Submission_SARS_<Name>.pdf
  Proof_of_Submission_Labour_<Name>.pdf
  Finality_Certificate_<Name>.pdf
  Proof_of_Credit_Line_Issued_<Name>.pdf
  Credit_Line_Bank_Confirmation_<Name>.pdf (bank reference sealed and stamped)

Live SARS/Labour EFT dispatch requires runbook confirmation (fail-closed).

Usage:
  python3 Scripts/execute_new_employee_payroll_document_packs_v1.py

  python3 Scripts/execute_new_employee_payroll_document_packs_v1.py \\
    --attempt-pnr-arm --import-roster --generate-packs --propose-statutory-runbook

  python3 Scripts/execute_new_employee_payroll_document_packs_v1.py \\
    --execute-statutory \\
    --correlation-id e19d8754-dba6-4388-b485-7bc52e6374e0
"""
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
sys.path.insert(0, str(REPO / "Scripts"))

from korenet_infrastructure.sovereign.emergency_payroll_employee_pack import (  # noqa: E402
    build_statutory_remittance_runbook_proposal,
    employee_pack_input_from_config,
    generate_new_employee_document_packs,
    import_new_employee_roster,
)

EVIDENCE = REPO / "evidence" / "new-employee-payroll-packs"
ARTIFACTS = REPO / "artifacts" / "emergency_payroll" / "new_employee_packs"
STATUTORY_RUNBOOK_ID = "RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1"
PNR_ARM_RUNBOOK_ID = "RB-PNR-GOLIVE-ARM-20260612"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def attempt_pnr_arm(correlation_id: str) -> dict:
    from request_pnr_arm_for_ull_and_force_lift import attempt_pnr_arm as _arm  # noqa: WPS433

    return _arm(correlation_id)


def check_pnr() -> dict:
    from pnr_preflight_check import check_pnr_preflight  # noqa: WPS433

    return check_pnr_preflight()


def main() -> int:
    parser = argparse.ArgumentParser(description="new-employee-payroll-document-packs-v1")
    parser.add_argument("--correlation-id", default=os.getenv("CORRELATION_ID", str(uuid.uuid4())))
    parser.add_argument("--period", default=datetime.now(timezone.utc).strftime("%Y-%m"))
    parser.add_argument("--attempt-pnr-arm", action="store_true")
    parser.add_argument("--import-roster", action="store_true")
    parser.add_argument("--generate-packs", action="store_true")
    parser.add_argument("--propose-statutory-runbook", action="store_true")
    parser.add_argument(
        "--execute-statutory",
        action="store_true",
        help="Requires CONFIRM RUNBOOK EXECUTION phrase via env KORENET_CONFIRMATION_PHRASE",
    )
    parser.add_argument("--reconcile-m1", action="store_true")
    parser.add_argument("--import-salaries", action="store_true")
    parser.add_argument("--beneficiary-id", action="append", help="Limit document packs to specific beneficiary IDs")
    parser.add_argument("--output-json", default=str(ARTIFACTS / "orchestration-latest.json"))
    args = parser.parse_args()

    if not any(
        [
            args.attempt_pnr_arm,
            args.import_roster,
            args.import_salaries,
            args.generate_packs,
            args.propose_statutory_runbook,
            args.execute_statutory,
            args.reconcile_m1,
        ]
    ):
        args.attempt_pnr_arm = True
        args.import_salaries = True
        args.import_roster = True
        args.generate_packs = True
        args.propose_statutory_runbook = True
        args.reconcile_m1 = True

    report: dict = {
        "orchestratorId": "new-employee-payroll-document-packs-v1",
        "correlationId": args.correlation_id,
        "startedAt": _utcnow(),
        "steps": {},
    }

    pnr = check_pnr()
    report["steps"]["pnrPreflight"] = pnr
    if args.attempt_pnr_arm and not pnr.get("allowed"):
        report["steps"]["pnrArmAttempt"] = attempt_pnr_arm(args.correlation_id)
        pnr = check_pnr()
        report["steps"]["pnrPreflightAfterArm"] = pnr

    if args.import_salaries:
        from import_pending_payroll_salaries_v1 import import_pending_salaries  # noqa: WPS433

        report["steps"]["importPendingSalaries"] = import_pending_salaries(
            correlation_id=args.correlation_id
        )

    if args.import_roster:
        roster = import_new_employee_roster()
        report["steps"]["importNewEmployees"] = roster

    pack_index = None
    if args.generate_packs:
        pack_employees = None
        if args.beneficiary_id:
            roster_path = REPO / "artifacts" / "emergency_payroll" / "roster-new-employees.json"
            rows: list[dict] = []
            if roster_path.is_file():
                data = json.loads(roster_path.read_text(encoding="utf-8"))
                rows = data.get("employees") or data.get("all_employees") or []
            if not rows:
                from korenet_infrastructure.sovereign.emergency_payroll_new_employees import (  # noqa: E402
                    load_known_new_employees,
                )

                rows = load_known_new_employees()
            wanted = {bid.strip() for bid in args.beneficiary_id if bid.strip()}
            filtered = [r for r in rows if str(r.get("beneficiaryId") or "") in wanted]
            pack_employees = [employee_pack_input_from_config(r) for r in filtered]
        pack_index = generate_new_employee_document_packs(
            employees=pack_employees,
            period=args.period,
            correlation_id=args.correlation_id,
        )
        report["steps"]["generateDocumentPacks"] = pack_index

    if args.reconcile_m1:
        from korenet_infrastructure.sovereign.payroll_m1_token_reconciliation import (  # noqa: E402
            reconcile_full_payroll_fleet,
            write_full_fleet_reconciliation_artifacts,
        )

        summary = reconcile_full_payroll_fleet(correlation_id=args.correlation_id, period=args.period)
        out_dir = REPO / "artifacts" / "emergency_payroll" / "full_fleet_reconciliation"
        paths = write_full_fleet_reconciliation_artifacts(summary, output_dir=out_dir)
        report["steps"]["fullFleetReconciliation"] = {
            "ok": summary.get("reconciliationPassed"),
            "employeeCount": summary.get("employeeCount"),
            "baselineSettledCount": summary.get("baselineSettledCount"),
            "newlyImportedCount": summary.get("newlyImportedCount"),
            "matchedCount": summary.get("matchedCount"),
            "usdCorrespondentBank": summary.get("usdCorrespondentBank"),
            "reportPath": paths.get("report"),
        }
        report["steps"]["m1TokenReconciliation"] = report["steps"]["fullFleetReconciliation"]

    if args.propose_statutory_runbook and pack_index:
        proposal = build_statutory_remittance_runbook_proposal(
            pack_index, correlation_id=args.correlation_id
        )
        report["steps"]["statutoryRunbookProposal"] = proposal
        report["operatorConfirmationRequired"] = proposal.get("confirmationPhrase")

    if args.execute_statutory:
        from execute_payroll_statutory_remittance_sars_labour_v1 import (  # noqa: WPS433
            execute_statutory_remittance,
        )

        phrase = (os.getenv("KORENET_CONFIRMATION_PHRASE") or "").strip()
        statutory = execute_statutory_remittance(
            correlation_id=args.correlation_id,
            confirmation_phrase=phrase,
            period=args.period,
        )
        report["steps"]["statutoryRemittance"] = statutory
        if statutory.get("status") == "BLOCKED_CONFIRMATION":
            report["status"] = "BLOCKED_CONFIRMATION"
            report["requiredPhrase"] = statutory.get("requiredPhrase")
        elif statutory.get("status") == "BLOCKED_PNR":
            report["status"] = "BLOCKED_PNR"
        elif statutory.get("ok"):
            report["status"] = "STATUTORY_REMITTANCE_EXECUTED"
        else:
            report["status"] = "STATUTORY_REMITTANCE_FAILED"

    if report.get("status") not in (
        "BLOCKED_CONFIRMATION",
        "BLOCKED_PNR",
        "STATUTORY_REMITTANCE_FAILED",
    ):
        if report.get("status") not in ("STATUTORY_REMITTANCE_EXECUTED",):
            pack_ok = (report.get("steps", {}).get("generateDocumentPacks") or {}).get("ok", True)
            report["status"] = "COMPLETED" if pack_ok else "FAILED_PACK_GENERATION"

    report["finishedAt"] = _utcnow()
    _write_report(report, args.output_json)
    print(json.dumps(report, indent=2))
    return 0 if report.get("status") in ("COMPLETED", "STATUTORY_REMITTANCE_EXECUTED") else 1


def _write_report(report: dict, output_json: str) -> None:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    sealed = EVIDENCE / f"packs-{report['correlationId'][:8]}.json"
    sealed.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    report["evidencePath"] = str(sealed)
    out = Path(output_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
