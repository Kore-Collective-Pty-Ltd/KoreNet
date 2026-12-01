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
PIPELINE_RUNBOOK = "process-riaan-payroll-pipeline-v1"

# W8-DELEGATORS: this pipeline shells out to payment-moving leaf scripts
# (statutory remittance, quorum live disbursement). Each money leg is claimed
# under a durable (payment_id, instruction_hash) guard BEFORE the subprocess
# is spawned, using STABLE leg identities (fixed correlation ids / period) —
# never the volatile pipeline correlation id — so a rerun cannot double-pay
# and an ambiguous prior attempt fails closed. Sub-results are aggregated
# honestly: any failed or indeterminate leg means no success claim.
try:
    from payment_idempotency import (  # noqa: E402
        PaymentGuard,
        record_script_decision,
    )
except ImportError:  # pragma: no cover - fail closed at runtime
    PaymentGuard = None  # type: ignore[assignment]
    record_script_decision = None  # type: ignore[assignment]

_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def _run_guarded(
    step: str,
    payment_id: str,
    instruction: dict,
    cmd: list[str],
    *,
    env: dict,
) -> dict:
    """Run a money-moving subprocess leg under a durable idempotency claim."""
    if PaymentGuard is None:
        return {
            "command": cmd,
            "exitCode": None,
            "idempotencyBlocked": "PaymentGuardUnavailable",
            "error": (
                "payment_idempotency unavailable — refusing money-moving leg "
                "without durable run-level idempotency (fail-closed)"
            ),
        }
    try:
        claim = _get_payment_guard().claim(
            payment_id, instruction, channel=f"pipeline:{step}"
        )
    except Exception as exc:  # PaymentConflict etc. — fail closed
        return {
            "command": cmd,
            "exitCode": None,
            "idempotencyBlocked": type(exc).__name__,
            "error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}",
        }
    if claim.status == "duplicate":
        return {
            "command": cmd,
            "exitCode": 0,
            "idempotencySkipped": "duplicate",
            "idempotencyDetail": claim.detail,
            "json": {"status": "ALREADY_DISPATCHED_DEDUPE"},
            "note": (
                "identical leg already acknowledged on a prior run — "
                "subprocess not re-spawned"
            ),
        }
    if claim.status == "indeterminate":
        return {
            "command": cmd,
            "exitCode": None,
            "idempotencyBlocked": "IndeterminateSubmission",
            "error": (
                "prior identical leg outcome unknown — reconcile the "
                "original dispatch, never auto-resubmit"
            ),
            "idempotencyDetail": claim.detail,
        }

    payload = _run(cmd, env=env)
    exit_code = payload.get("exitCode")
    try:
        _get_payment_guard().finish(
            payment_id,
            instruction,
            "acknowledged" if exit_code == 0 else "rejected",
            detail=f"{step} exitCode={exit_code}",
        )
    except Exception:
        pass
    payload["idempotencyPaymentId"] = payment_id
    return payload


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
    # Money leg 1: statutory remittance (SARS/Labour). Stable leg identity —
    # the remittance period, not the volatile pipeline correlation id.
    _statutory_period = datetime.now(timezone.utc).strftime("%Y-%m")
    report["steps"]["statutoryRemittance"] = _run_guarded(
        "statutoryRemittance",
        f"RIAAN-PIPELINE:STATUTORY-REMITTANCE:{_statutory_period}",
        {
            "leg": "execute_payroll_statutory_remittance_sars_labour_v1",
            "period": _statutory_period,
            "runbook": "RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1",
            "pipeline": PIPELINE_RUNBOOK,
        },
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
        # Money leg 2: quorum live salary disbursement. The leaf script is
        # itself guard-wired; this claim fences the delegated subprocess.
        report["steps"]["quorumDisbursement"] = _run_guarded(
            "quorumDisbursement",
            "RIAAN-PIPELINE:QUORUM-LIVE-DISBURSEMENT",
            {
                "leg": "execute_payroll_quorum_live_disbursement_v1",
                "correlationId": "quorum-live-d19c",
                "rerunNew": True,
                "pipeline": PIPELINE_RUNBOOK,
            },
            [
                sys.executable,
                "Scripts/execute_payroll_quorum_live_disbursement_v1.py",
                "--correlation-id",
                "quorum-live-d19c",
                "--rerun-new",
            ],
            env=env,
        )

    # W8-DELEGATORS: honest aggregation — EVERY step's exit code counts,
    # including the quorum disbursement leg (previously ignored, so a failed
    # payroll run could still report pipeline success). A dedupe-skipped leg
    # counts as satisfied (already acknowledged); an indeterminate/blocked
    # leg fails the pipeline — no success claim on ambiguous sub-results.
    def _leg_ok(step_name: str) -> bool:
        step = report["steps"].get(step_name) or {}
        if step.get("idempotencySkipped") == "duplicate":
            return True
        if step.get("idempotencyBlocked"):
            return False
        return step.get("exitCode") == 0

    ok = all(
        _leg_ok(k)
        for k in (
            "importSalaries",
            "importRoster",
            "riaanDocumentPacks",
            "statutoryRemittance",
        )
    )
    if not args.skip_payroll_run:
        ok = ok and _leg_ok("vaultPairings") and _leg_ok("quorumDisbursement")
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
    report["canonicalEvidenceClass"] = None
    report["truthNote"] = (
        "pipeline aggregation only — ok reflects every delegated leg's exit "
        "status; money legs carry their own idempotency claims and the leaf "
        "scripts' evidence packs hold the rail truth"
    )
    out = REPO / "artifacts" / "emergency_payroll" / "riaan-payroll-pipeline-latest.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    report["artifactPath"] = str(out)
    if record_script_decision is not None:
        record_script_decision(
            scope=f"{PIPELINE_RUNBOOK}:{RIAN_BENEFICIARY_ID}",
            decision="accept_for_purpose" if ok else "fail_closed",
            rule_id="PAYROLL_PIPELINE_RUN",
            evidence_ref=report.get("artifactPath") or "",
            next_authorised_action=(
                "inspect per-leg step results and leaf evidence packs; "
                "any failed or indeterminate leg must be reconciled before "
                "re-run"
                if ok
                else "reconcile failed/indeterminate legs before re-running "
                "the pipeline — money legs are idempotency-fenced"
            ),
            service=PIPELINE_RUNBOOK,
        )
    print(json.dumps(report, indent=2))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
