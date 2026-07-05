#!/usr/bin/env python3
"""Execute ULL + Force Liquidity Lift runbooks under Omega777 / Godmode / Eternal."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "Scripts"))
from sovereign_stack_protocols import parse_sovereign_stack, sovereign_stack_parameters  # noqa: E402

FORCE_LIFT_RUNBOOK_ID = "RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Execute sovereign-stack ULL batch + force liquidity lift"
    )
    parser.add_argument(
        "--include-circuit-breaker",
        action="store_true",
        help="Include RB-ULL-CIRCUIT-BREAKER-001",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Live mode (PNR preflight required unless PNR_PREFLIGHT_DISABLED=true)",
    )
    parser.add_argument(
        "--sovereign-stack",
        default=os.getenv("KORENET_SOVEREIGN_STACK", "Omega777,Godmode,Eternal"),
        help="Comma-separated sovereign protocols (default: Omega777,Godmode,Eternal)",
    )
    return parser.parse_args()


def run_ull_batch(args: argparse.Namespace) -> dict:
    cmd = [sys.executable, str(REPO / "Scripts" / "run_ull_primary_runbooks_batch.py")]
    if args.include_circuit_breaker:
        cmd.append("--include-circuit-breaker")
    if args.execute:
        cmd.append("--execute")
    env = {
        **os.environ,
        "REPO_ROOT": str(REPO),
        "KORENET_SOVEREIGN_STACK": args.sovereign_stack,
    }
    proc = subprocess.run(
        cmd,
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    result = {
        "exitCode": proc.returncode,
        "stderrTail": proc.stderr[-2000:],
    }
    try:
        result["output"] = json.loads(proc.stdout)
    except json.JSONDecodeError:
        result["stdoutTail"] = proc.stdout[-4000:]
    return result


def run_force_lift(args: argparse.Namespace, correlation_id: str) -> dict:
    dry_run = not args.execute
    params = sovereign_stack_parameters({"dryRun": dry_run, "execute": not dry_run})
    env = {
        **os.environ,
        "REPO_ROOT": str(REPO),
        "KORENET_SOVEREIGN_STACK": args.sovereign_stack,
        "KORENET_RUNBOOK_ID": FORCE_LIFT_RUNBOOK_ID,
        "KORENET_CORRELATION_ID": correlation_id,
        "KORENET_CONFIRMATION_PHRASE": f"CONFIRM RUNBOOK EXECUTION: {FORCE_LIFT_RUNBOOK_ID}",
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(params),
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


def main() -> int:
    args = parse_args()
    correlation_id = str(uuid.uuid4())
    stack = parse_sovereign_stack(args.sovereign_stack)

    report = {
        "correlationId": correlation_id,
        "sovereignStack": stack,
        "protocolsActive": {
            "Omega777": "Omega777" in stack,
            "Godmode": "Godmode" in stack,
            "Eternal": "Eternal" in stack,
        },
        "dryRun": not args.execute,
        "includeCircuitBreaker": args.include_circuit_breaker,
        "runbooks": [
            "RB-ULL-DEPLOY-001",
            "RB-ULL-BANKING-INTEGRATE-001",
            "RB-ULL-VALIDATOR-DEPLOY-001",
        ]
        + (["RB-ULL-CIRCUIT-BREAKER-001"] if args.include_circuit_breaker else [])
        + [FORCE_LIFT_RUNBOOK_ID],
    }

    ull = run_ull_batch(args)
    report["ullBatch"] = ull

    force_lift = run_force_lift(args, correlation_id)
    report["forceLiquidityLift"] = force_lift

    ok = ull["exitCode"] == 0 and force_lift["exitCode"] == 0
    report["status"] = "COMPLETED" if ok else "FAILED"
    print(json.dumps(report, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
