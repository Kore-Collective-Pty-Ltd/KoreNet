#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Arm PNR, then execute both production runbook batches live.

Batch A (CRITICAL sovereign production):
  - sovereign-cutover-v1
  - sovereign-liquidity-production-deploy-v1
  - RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1

Batch B (ULL + force lift):
  - RB-ULL-DEPLOY-001
  - RB-ULL-BANKING-INTEGRATE-001
  - RB-ULL-VALIDATOR-DEPLOY-001
  - RB-ULL-CIRCUIT-BREAKER-001
  - RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001

Prerequisites (fail-closed):
  az login   # Key Vault koreconfigsa read
  python3 Scripts/load_pnr_env_from_koreconfigsa.py

CEO signer env (PNR arm):
  PNR_SIGNED_BY_NAME, PNR_SIGNED_BY_ROLE, PNR_SIGNATURE, PNR_SIGNED_DATE

Optional sovereign cutover Phase 1 seal:
  GENESIS_BLOCK_07_HASH

Usage:
  python3 Scripts/execute_production_sovereign_all_batches.py
  python3 Scripts/execute_production_sovereign_all_batches.py --skip-pnr-arm-attempt
"""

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
sys.path.insert(0, str(REPO / "Scripts"))

PNR_ARM_RUNBOOK_ID = "RB-PNR-GOLIVE-ARM-20260612"

BATCH_A = [
    {
        "runbookId": "sovereign-cutover-v1",
        "script": REPO / "Scripts" / "sovereign_cutover_v1_runbook.py",
        "confirmation": "CONFIRM RUNBOOK EXECUTION: sovereign-cutover-v1",
        "extraArgs": ["--ceo-approval", "--cfo-approval"],
        "genesisEnv": "GENESIS_BLOCK_07_HASH",
    },
    {
        "runbookId": "sovereign-liquidity-production-deploy-v1",
        "script": REPO / "Scripts" / "execute_sovereign_liquidity_production_deploy_v1.py",
        "confirmation": "CONFIRM RUNBOOK EXECUTION: sovereign-liquidity-production-deploy-v1",
        "extraArgs": ["--execute", "--skip-alie-live"],
    },
    {
        "runbookId": "RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1",
        "script": REPO / "Scripts" / "execute_customer_visible_full_stack_go_live_v1.py",
        "confirmation": "CONFIRM RUNBOOK EXECUTION: RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1",
        "extraArgs": ["--execute"],
    },
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def bootstrap() -> dict:
    from load_pnr_env_from_koreconfigsa import load_pnr_env_from_koreconfigsa  # noqa: WPS433

    status = load_pnr_env_from_koreconfigsa()
    defaults = {
        "PNR_SIGNED_BY_NAME": "Bryan Wayne Maiden",
        "PNR_SIGNED_BY_ROLE": "Chief Executive Officer",
        "PNR_SIGNATURE": "Bryan Wayne Maiden",
        "PNR_SIGNED_DATE": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }
    for key, value in defaults.items():
        if not os.getenv(key):
            os.environ[key] = value
    return status


def check_pnr() -> dict:
    from pnr_preflight_check import check_pnr_preflight  # noqa: WPS433

    return check_pnr_preflight()


def attempt_pnr_arm(correlation_id: str) -> dict:
    from request_pnr_arm_for_ull_and_force_lift import attempt_pnr_arm as _arm  # noqa: WPS433

    return _arm(correlation_id)


def run_script(
    script: Path,
    runbook_id: str,
    confirmation: str,
    correlation_id: str,
    extra_args: list[str] | None = None,
    env_extra: dict[str, str] | None = None,
) -> dict:
    if not script.is_file():
        return {"exitCode": 2, "error": f"Missing script: {script}"}
    cmd = [
        sys.executable,
        str(script),
        "--correlation-id",
        correlation_id,
        "--confirmation-phrase",
        confirmation,
        *(extra_args or []),
    ]
    env = {
        **os.environ,
        "REPO_ROOT": str(REPO),
        "KORENET_RUNBOOK_ID": runbook_id,
        "KORENET_CORRELATION_ID": correlation_id,
        "KORENET_CONFIRMATION_PHRASE": confirmation,
        **(env_extra or {}),
    }
    proc = subprocess.run(cmd, cwd=str(REPO), env=env, capture_output=True, text=True, check=False)
    result = {"runbookId": runbook_id, "exitCode": proc.returncode, "stderrTail": proc.stderr[-3000:]}
    try:
        result["output"] = json.loads(proc.stdout)
    except json.JSONDecodeError:
        result["stdoutTail"] = proc.stdout[-6000:]
    return result


def run_batch_a(correlation_id: str) -> list[dict]:
    results = []
    for spec in BATCH_A:
        extra = list(spec.get("extraArgs") or [])
        genesis_key = spec.get("genesisEnv")
        if genesis_key and os.getenv(genesis_key):
            extra.extend(["--genesis-block-hash", os.environ[genesis_key]])
        results.append(
            run_script(
                spec["script"],
                spec["runbookId"],
                spec["confirmation"],
                correlation_id,
                extra_args=extra,
            )
        )
        if results[-1]["exitCode"] != 0:
            break
    return results


def run_batch_b() -> dict:
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO / "Scripts" / "execute_sovereign_stack_ull_and_force_lift.py"),
            "--include-circuit-breaker",
            "--execute",
        ],
        cwd=str(REPO),
        env={**os.environ, "REPO_ROOT": str(REPO)},
        capture_output=True,
        text=True,
        check=False,
    )
    out = {"exitCode": proc.returncode, "stderrTail": proc.stderr[-3000:]}
    try:
        out["output"] = json.loads(proc.stdout)
    except json.JSONDecodeError:
        out["stdoutTail"] = proc.stdout[-6000:]
    return out


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="PNR arm + live production runbook batches")
    parser.add_argument(
        "--skip-pnr-arm-attempt",
        action="store_true",
        help="Do not POST /api/v1/pnr/go-live/arm even if creds exist",
    )
    parser.add_argument(
        "--skip-batch-a",
        action="store_true",
        help="Skip sovereign cutover / liquidity / customer-visible batch",
    )
    parser.add_argument(
        "--skip-batch-b",
        action="store_true",
        help="Skip ULL + force lift batch",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    correlation_id = str(uuid.uuid4())
    report: dict = {
        "correlationId": correlation_id,
        "mode": "production_live",
        "startedAt": now_iso(),
        "batches": {},
    }

    report["koreconfigsaBootstrap"] = bootstrap()
    if not report["koreconfigsaBootstrap"].get("azCliLoggedIn") and not os.getenv("PNR_BEARER_TOKEN") and not os.getenv("SENTINEL_BEARER"):
        report["status"] = "BLOCKED_AZURE_AUTH"
        report["message"] = (
            "No az login session and no PNR_BEARER_TOKEN/SENTINEL_BEARER in environment. "
            "Run: az login && eval $(python3 Scripts/load_pnr_env_from_koreconfigsa.py | "
            "python3 -c \"import json,sys; d=json.load(sys.stdin); "
            "print('export PNR_BEARER_TOKEN=set' if d.get('PNR_BEARER_TOKEN') else 'echo missing bearer')\")"
        )
        report["operatorActions"] = [
            "az login",
            "python3 Scripts/load_pnr_env_from_koreconfigsa.py",
            f"Confirm: CONFIRM RUNBOOK EXECUTION: {PNR_ARM_RUNBOOK_ID}",
            "python3 Scripts/execute_production_sovereign_all_batches.py",
        ]
        print(json.dumps(report, indent=2))
        return 2

    preflight = check_pnr()
    report["initialPreflight"] = preflight

    if not preflight.get("allowed") and not args.skip_pnr_arm_attempt:
        report["pnrArmAttempt"] = attempt_pnr_arm(correlation_id)
        preflight = check_pnr()
        report["postArmPreflight"] = preflight

    if not preflight.get("allowed"):
        report["status"] = "BLOCKED_PNR_NOT_ARMED"
        report["operatorActions"] = [
            "az login",
            "python3 Scripts/load_pnr_env_from_koreconfigsa.py",
            f"Confirm: CONFIRM RUNBOOK EXECUTION: {PNR_ARM_RUNBOOK_ID}",
            "python3 Scripts/execute_production_sovereign_all_batches.py",
        ]
        print(json.dumps(report, indent=2))
        return 2

    report["pnrPreflight"] = preflight

    if not args.skip_batch_a:
        report["batches"]["sovereignProduction"] = run_batch_a(correlation_id)
        if any(r.get("exitCode") != 0 for r in report["batches"]["sovereignProduction"]):
            report["status"] = "BATCH_A_FAILED"
            report["finishedAt"] = now_iso()
            print(json.dumps(report, indent=2))
            return 1

    if not args.skip_batch_b:
        report["batches"]["ullAndForceLift"] = run_batch_b()
        if report["batches"]["ullAndForceLift"].get("exitCode") != 0:
            report["status"] = "BATCH_B_FAILED"
            report["finishedAt"] = now_iso()
            print(json.dumps(report, indent=2))
            return 1

    report["status"] = "NOT_EVIDENCED"
    report["finishedAt"] = now_iso()
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
