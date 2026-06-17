#!/usr/bin/env python3
"""
Request PNR GO-LIVE arming for ULL + Force Liquidity Lift operations, then execute live.

Sequence (fail-closed):
  1. PNR preflight check
  2. If not Armed ? attempt RB-PNR-GOLIVE-ARM-20260612 (when credentials supplied)
     or write an operator arming-request artifact and stop
  3. Re-check PNR preflight
  4. Live ULL batch (--include-circuit-breaker --execute)
  5. Live Force Liquidity Lift runbook

Required for live PNR arm (CEO non-delegable):
  export PNR_BEARER_TOKEN=<sentinel-or-pnr-ops JWT>
  export PNR_SIGNED_BY_NAME="..."
  export PNR_SIGNED_BY_ROLE="Chief Executive Officer"
  export PNR_SIGNATURE="..."
  export PNR_SIGNED_DATE="YYYY-MM-DD"

Then run:
  python3 Scripts/request_pnr_arm_for_ull_and_force_lift.py

MCP confirmation phrase for PNR arm runbook:
  CONFIRM RUNBOOK EXECUTION: RB-PNR-GOLIVE-ARM-20260612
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
PNR_ARM_RUNBOOK_ID = "RB-PNR-GOLIVE-ARM-20260612"
FORCE_LIFT_RUNBOOK_ID = "RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001"
PURPOSE = ["ull_primary_four", "force_liquidity_lift"]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def import_pnr_check():
    sys.path.insert(0, str(REPO / "Scripts"))
    from pnr_preflight_check import check_pnr_preflight  # noqa: WPS433

    return check_pnr_preflight


def write_arm_request_artifact(preflight: dict, correlation_id: str) -> Path:
    out_dir = REPO / "deployments" / "sovereign_evidence" / "pnr_arm_requests"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = out_dir / f"pnr_arm_request_{stamp}_{correlation_id[:8]}.json"
    payload = {
        "requestType": "PNR_GO_LIVE_ARM_REQUEST",
        "correlationId": correlation_id,
        "requestedAt": now_iso(),
        "purpose": PURPOSE,
        "requiredRunbookId": PNR_ARM_RUNBOOK_ID,
        "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {PNR_ARM_RUNBOOK_ID}",
        "downstreamRunbooks": [
            "RB-ULL-DEPLOY-001",
            "RB-ULL-BANKING-INTEGRATE-001",
            "RB-ULL-VALIDATOR-DEPLOY-001",
            "RB-ULL-CIRCUIT-BREAKER-001",
            FORCE_LIFT_RUNBOOK_ID,
        ],
        "preflightBeforeRequest": preflight,
        "armingParametersTemplate": {
            "signedByName": "${PNR_SIGNED_BY_NAME}",
            "signedByRole": "${PNR_SIGNED_BY_ROLE}",
            "signature": "${PNR_SIGNATURE}",
            "signedDate": "${PNR_SIGNED_DATE}",
            "confirmShadowAttestation": True,
            "executionIntentObject": {
                "runbookId": PNR_ARM_RUNBOOK_ID,
                "operatorConfirmation": f"CONFIRM RUNBOOK EXECUTION: {PNR_ARM_RUNBOOK_ID}",
                "purpose": PURPOSE,
            },
        },
        "operatorActions": [
            "Set PNR_BEARER_TOKEN (or SENTINEL_BEARER) from approved ops secret",
            "Provide sovereign signer attestation fields (CEO non-delegable)",
            f"Confirm: CONFIRM RUNBOOK EXECUTION: {PNR_ARM_RUNBOOK_ID}",
            "Re-run: python3 Scripts/request_pnr_arm_for_ull_and_force_lift.py",
        ],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def attempt_pnr_arm(correlation_id: str) -> dict:
    signed_by_name = os.getenv("PNR_SIGNED_BY_NAME", "").strip()
    signed_by_role = os.getenv("PNR_SIGNED_BY_ROLE", "").strip()
    signature = os.getenv("PNR_SIGNATURE", "").strip()
    signed_date = os.getenv("PNR_SIGNED_DATE", "").strip()
    token = os.getenv("PNR_BEARER_TOKEN") or os.getenv("SENTINEL_BEARER")

    if not all([signed_by_name, signed_by_role, signature, signed_date, token]):
        return {
            "attempted": False,
            "reason": "MISSING_ARMING_CREDENTIALS",
            "missing": [
                name
                for name, val in [
                    ("PNR_SIGNED_BY_NAME", signed_by_name),
                    ("PNR_SIGNED_BY_ROLE", signed_by_role),
                    ("PNR_SIGNATURE", signature),
                    ("PNR_SIGNED_DATE", signed_date),
                    ("PNR_BEARER_TOKEN|SENTINEL_BEARER", token),
                ]
                if not val
            ],
        }

    params = {
        "signedByName": signed_by_name,
        "signedByRole": signed_by_role,
        "signature": signature,
        "signedDate": signed_date,
        "confirmShadowAttestation": True,
        "executionIntentObject": {
            "runbookId": PNR_ARM_RUNBOOK_ID,
            "operatorConfirmation": f"CONFIRM RUNBOOK EXECUTION: {PNR_ARM_RUNBOOK_ID}",
            "purpose": PURPOSE,
        },
        "ensureSignerConfig": True,
    }
    env = {
        **os.environ,
        "REPO_ROOT": str(REPO),
        "KORENET_RUNBOOK_ID": PNR_ARM_RUNBOOK_ID,
        "KORENET_CORRELATION_ID": correlation_id,
        "KORENET_CONFIRMATION_PHRASE": f"CONFIRM RUNBOOK EXECUTION: {PNR_ARM_RUNBOOK_ID}",
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(params),
    }
    proc = subprocess.run(
        [sys.executable, str(REPO / "Scripts" / "execute_pnr_golive_arm_20260612.py")],
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    return {
        "attempted": True,
        "exitCode": proc.returncode,
        "stdoutTail": proc.stdout[-4000:],
        "stderrTail": proc.stderr[-2000:],
    }


def run_ull_live_batch() -> dict:
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO / "Scripts" / "run_ull_primary_runbooks_batch.py"),
            "--include-circuit-breaker",
            "--execute",
        ],
        cwd=str(REPO),
        env={**os.environ, "REPO_ROOT": str(REPO)},
        capture_output=True,
        text=True,
        check=False,
    )
    return {
        "exitCode": proc.returncode,
        "stdout": proc.stdout,
        "stderrTail": proc.stderr[-2000:],
    }


def run_force_lift_live(correlation_id: str) -> dict:
    env = {
        **os.environ,
        "REPO_ROOT": str(REPO),
        "KORENET_RUNBOOK_ID": FORCE_LIFT_RUNBOOK_ID,
        "KORENET_CORRELATION_ID": correlation_id,
        "KORENET_CONFIRMATION_PHRASE": f"CONFIRM RUNBOOK EXECUTION: {FORCE_LIFT_RUNBOOK_ID}",
        "KORENET_RUNBOOK_PARAMETERS": json.dumps({"dryRun": False, "execute": True, "purpose": PURPOSE}),
    }
    proc = subprocess.run(
        [sys.executable, str(REPO / "Scripts" / "force_lift_liquidity_blanket_quantum_sovereign.py")],
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    return {
        "exitCode": proc.returncode,
        "stdoutTail": proc.stdout[-4000:],
        "stderrTail": proc.stderr[-2000:],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="PNR arm request + live ULL + force lift")
    parser.add_argument(
        "--skip-pnr-arm-attempt",
        action="store_true",
        help="Only write arming request artifact; do not call arm endpoint even if creds exist",
    )
    parser.add_argument(
        "--skip-downstream",
        action="store_true",
        help="Stop after PNR is Armed (do not run ULL batch or force lift)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    correlation_id = str(uuid.uuid4())
    check = import_pnr_check()

    report: dict = {
        "correlationId": correlation_id,
        "purpose": PURPOSE,
        "startedAt": now_iso(),
        "steps": {},
    }

    preflight = check()
    report["steps"]["initialPreflight"] = preflight

    if not preflight.get("allowed"):
        artifact = write_arm_request_artifact(preflight, correlation_id)
        report["steps"]["armingRequestArtifact"] = str(artifact)

        if not args.skip_pnr_arm_attempt:
            arm_result = attempt_pnr_arm(correlation_id)
            report["steps"]["pnrArmAttempt"] = arm_result
            if arm_result.get("attempted") and arm_result.get("exitCode") == 0:
                preflight = check()
                report["steps"]["postArmPreflight"] = preflight
        else:
            report["steps"]["pnrArmAttempt"] = {"attempted": False, "reason": "SKIP_FLAG"}

        if not preflight.get("allowed"):
            report["status"] = "BLOCKED_PNR_NOT_ARMED"
            report["message"] = (
                "PNR is not Armed. Sovereign signer must arm via RB-PNR-GOLIVE-ARM-20260612. "
                f"Arming request written to {artifact}"
            )
            print(json.dumps(report, indent=2))
            return 2

    report["steps"]["pnrPreflight"] = preflight
    if args.skip_downstream:
        report["status"] = "PNR_ARMED_READY"
        print(json.dumps(report, indent=2))
        return 0

    ull = run_ull_live_batch()
    report["steps"]["ullLiveBatch"] = {"exitCode": ull["exitCode"]}
    try:
        report["steps"]["ullLiveBatch"]["result"] = json.loads(ull["stdout"])
    except json.JSONDecodeError:
        report["steps"]["ullLiveBatch"]["stdoutTail"] = ull["stdout"][-4000:]

    force_lift = run_force_lift_live(correlation_id)
    report["steps"]["forceLiquidityLift"] = force_lift

    ok = ull["exitCode"] == 0 and force_lift["exitCode"] == 0 and preflight.get("allowed")
    report["status"] = "COMPLETED" if ok else "PARTIAL_OR_FAILED"
    report["finishedAt"] = now_iso()
    print(json.dumps(report, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
