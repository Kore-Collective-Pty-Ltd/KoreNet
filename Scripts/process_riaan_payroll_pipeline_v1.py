#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Import Rian Van Der Walt, generate documents, refresh statutory remittance, run payroll."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

RIAN_BENEFICIARY_ID = "EMP-518155"
STATUTORY_CONFIRMATION = "CONFIRM RUNBOOK EXECUTION: RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1"


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _run(cmd: list[str], *, env: dict | None = None) -> dict:
    proc = subprocess.run(
        cmd,
        cwd=str(REPO),
        env=env or os.environ.copy(),
        capture_output=True,
        text=True,
    )
    stdout = (proc.stdout or "").strip()
    stderr = (proc.stderr or "").strip()
    payload: dict = {"command": cmd, "exitCode": proc.returncode}
    if stdout:
        try:
            payload["json"] = json.loads(stdout)
        except json.JSONDecodeError:
            payload["stdout"] = stdout[-4000:]
    if stderr:
        payload["stderr"] = stderr[-2000:]
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="process-riaan-payroll-pipeline-v1")
    parser.add_argument("--correlation-id", default=os.getenv("CORRELATION_ID", str(uuid.uuid4())))
    parser.add_argument("--skip-payroll-run", action="store_true")
    args = parser.parse_args()

    corr = args.correlation_id
    env = os.environ.copy()
    env["PATH"] = f"{Path.home() / '.local' / 'bin'}:{env.get('PATH', '')}"
    env.setdefault("KORENET_SOVEREIGN_EVIDENCE_DIR", str(REPO / "evidence" / "customer-visible-go-live"))
    env["KORENET_CONFIRMATION_PHRASE"] = STATUTORY_CONFIRMATION
    env.setdefault("PAYROLL_STATUTORY_LIVE_RAIL", "true")
    try:
        from load_pnr_env_from_koreconfigsa import load_pnr_env_from_koreconfigsa

        load_pnr_env_from_koreconfigsa()
        for key, val in os.environ.items():
            env[key] = val
    except Exception:
        pass
    if not env.get("LICK_HMAC_KEY") and env.get("KORE_LICK_HMAC_KEY"):
        env["LICK_HMAC_KEY"] = env["KORE_LICK_HMAC_KEY"]

    report: dict = {
        "orchestratorId": "process-riaan-payroll-pipeline-v1",
        "correlationId": corr,
        "beneficiaryId": RIAN_BENEFICIARY_ID,
        "startedAt": _utcnow(),
        "steps": {},
    }

    report["steps"]["importSalaries"] = _run(
        [sys.executable, "Scripts/import_pending_payroll_salaries_v1.py", "--correlation-id", f"{corr}-import"],
        env=env,
    )
    report["steps"]["importRoster"] = _run(
        [
            sys.executable,
            "Scripts/execute_new_employee_payroll_document_packs_v1.py",
            "--import-roster",
            "--correlation-id",
            f"{corr}-roster",
        ],
        env=env,
    )
    report["steps"]["riaanDocumentPacks"] = _run(
        [
            sys.executable,
            "Scripts/execute_new_employee_payroll_document_packs_v1.py",
            "--generate-packs",
            "--beneficiary-id",
            RIAN_BENEFICIARY_ID,
            "--correlation-id",
            f"{corr}-packs",
        ],
        env=env,
    )
    report["steps"]["statutoryRemittance"] = _run(
        [
            sys.executable,
            "Scripts/execute_payroll_statutory_remittance_sars_labour_v1.py",
            "--correlation-id",
            f"{corr}-statutory",
            "--confirmation-phrase",
            STATUTORY_CONFIRMATION,
        ],
        env=env,
    )

    if not args.skip_payroll_run:
        report["steps"]["vaultPairings"] = _run(
            [
                sys.executable,
                "Scripts/resolve_all_vault_pairings_v1.py",
                "--correlation-id",
                "vault-pair-resolve-d19c",
                "--skip-api",
            ],
            env=env,
        )
        report["steps"]["quorumDisbursement"] = _run(
            [
                sys.executable,
                "Scripts/execute_payroll_quorum_live_disbursement_v1.py",
                "--correlation-id",
                "quorum-live-d19c",
                "--rerun-new",
            ],
            env=env,
        )

    ok = all(
        (report["steps"].get(k) or {}).get("exitCode") == 0
        for k in ("importSalaries", "riaanDocumentPacks", "statutoryRemittance")
    )
    if not args.skip_payroll_run:
        ok = ok and (report["steps"].get("vaultPairings") or {}).get("exitCode") == 0
        disburse = (report["steps"].get("quorumDisbursement") or {}).get("json") or {}
        report["payrollExecutionStatus"] = disburse.get("executionStatus")
        report["payrollBlockedReason"] = disburse.get("blockedReason")
    stat = (report["steps"].get("statutoryRemittance") or {}).get("json") or {}
    report["statutoryTotals"] = {
        "sarsTotal": (stat.get("aggregate") or {}).get("sarsTotal"),
        "labourTotal": (stat.get("aggregate") or {}).get("labourTotal"),
        "employeeCount": (stat.get("aggregate") or {}).get("employeeCount"),
    }
    report["finishedAt"] = _utcnow()
    out = REPO / "artifacts" / "emergency_payroll" / "riaan-payroll-pipeline-latest.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    report["artifactPath"] = str(out)
    print(json.dumps(report, indent=2))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
