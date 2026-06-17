#!/usr/bin/env python3
"""Execute primary ULL runbooks (deploy, banking integrate, validator deploy).

Optional --include-circuit-breaker adds RB-ULL-CIRCUIT-BREAKER-001 after the primary three.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sovereign_stack_protocols import sovereign_stack_parameters  # noqa: E402

PRIMARY = [
    "RB-ULL-DEPLOY-001",
    "RB-ULL-BANKING-INTEGRATE-001",
    "RB-ULL-VALIDATOR-DEPLOY-001",
]

CIRCUIT_BREAKER = "RB-ULL-CIRCUIT-BREAKER-001"
ULL_PORT_FORWARD_LOCAL = int(os.getenv("KORENET_ULL_PORT_FORWARD_LOCAL", "18088"))


def _http_status(url: str, timeout: int = 8) -> int | None:
    try:
        with urlopen(url, timeout=timeout) as resp:
            return resp.status
    except HTTPError as exc:
        return exc.code
    except (URLError, TimeoutError, OSError):
        return None


def _ensure_ull_api_base() -> dict[str, Any]:
    """Prefer public ULL host; fall back to kubectl port-forward when ingress is unhealthy."""
    configured = os.getenv("KORENET_ULL_API_BASE", "").strip().rstrip("/")
    if configured:
        return {"mode": "configured", "base": configured}

    public_base = os.getenv("ULL_ENDPOINT", "https://ull.korenet.cloud").strip().rstrip("/")
    if public_base.endswith("/api/v1"):
        public_base = public_base[: -len("/api/v1")]

    public_status = _http_status(f"{public_base}/health")
    if public_status == 200:
        os.environ["KORENET_ULL_API_BASE"] = public_base
        return {"mode": "public", "base": public_base, "healthStatus": public_status}

    pf = subprocess.Popen(
        [
            "kubectl",
            "-n",
            "default",
            "port-forward",
            "svc/korenet-ull",
            f"{ULL_PORT_FORWARD_LOCAL}:80",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(2)
    local_base = f"http://127.0.0.1:{ULL_PORT_FORWARD_LOCAL}"
    local_status = _http_status(f"{local_base}/health")
    if local_status == 200:
        os.environ["KORENET_ULL_API_BASE"] = local_base
        os.environ["KORENET_ULL_PORT_FORWARD_PID"] = str(pf.pid)
        return {
            "mode": "port-forward",
            "base": local_base,
            "healthStatus": local_status,
            "portForwardPid": pf.pid,
            "publicHealthStatus": public_status,
        }

    pf.terminate()
    raise RuntimeError(
        f"ULL API unavailable (public /health={public_status}, port-forward /health={local_status})"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run ULL runbook batch (dry-run by default)")
    parser.add_argument(
        "--include-circuit-breaker",
        action="store_true",
        help="Also execute RB-ULL-CIRCUIT-BREAKER-001 after the primary three runbooks",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Live mode: set dryRun=false and call KoreNet API probes (default is dry-run)",
    )
    return parser.parse_args()


def runbook_list(include_circuit_breaker: bool) -> list[str]:
    runbooks = list(PRIMARY)
    if include_circuit_breaker:
        runbooks.append(CIRCUIT_BREAKER)
    return runbooks


def main() -> int:
    args = parse_args()
    repo = Path(__file__).resolve().parents[1]
    script = repo / "Scripts" / "execute_ull_runbook_dispatch.py"

    env_dry = os.getenv("ULL_BATCH_DRY_RUN", "true").lower()
    dry_run = not args.execute and env_dry not in {"0", "false", "no"}
    ull_target: dict[str, Any] | None = None

    if args.execute and not dry_run:
        sys.path.insert(0, str(repo / "Scripts"))
        from load_pnr_env_from_koreconfigsa import load_pnr_env_from_koreconfigsa  # noqa: WPS433
        from pnr_preflight_check import check_pnr_preflight  # noqa: WPS433

        load_pnr_env_from_koreconfigsa()
        if os.getenv("KORE_LICK_HMAC_KEY") and not os.getenv("LICK_HMAC_KEY"):
            os.environ["LICK_HMAC_KEY"] = os.environ["KORE_LICK_HMAC_KEY"]

        ull_target = _ensure_ull_api_base()

        preflight = check_pnr_preflight()
        if not preflight.get("allowed"):
            print(
                json.dumps(
                    {
                        "batch": "blocked",
                        "reason": preflight.get("reason"),
                        "detail": preflight,
                        "hint": "Arm PNR via Scripts/request_pnr_arm_for_ull_and_force_lift.py or RB-PNR-GOLIVE-ARM-20260612",
                    },
                    indent=2,
                )
            )
            return 2

    batch_name = "primary-three-plus-circuit-breaker" if args.include_circuit_breaker else "primary-three"
    parameters = json.dumps(
        sovereign_stack_parameters({"dryRun": dry_run, "batch": batch_name})
    )
    runbooks = runbook_list(args.include_circuit_breaker)
    results = []

    for runbook_id in runbooks:
        correlation_id = str(uuid.uuid4())
        confirmation = f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
        env = {
            **os.environ,
            "REPO_ROOT": str(repo),
            "KORENET_RUNBOOK_ID": runbook_id,
            "KORENET_CORRELATION_ID": correlation_id,
            "KORENET_CONFIRMATION_PHRASE": confirmation,
            "KORENET_RUNBOOK_PARAMETERS": parameters,
            "KORENET_SOVEREIGN_EVIDENCE_DIR": str(
                repo / "deployments" / "sovereign_evidence"
            ),
        }
        proc = subprocess.run(
            [sys.executable, str(script)],
            cwd=str(repo),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        results.append(
            {
                "runbookId": runbook_id,
                "correlationId": correlation_id,
                "exitCode": proc.returncode,
                "stdoutTail": proc.stdout[-2000:],
                "stderrTail": proc.stderr[-1000:],
            }
        )
        if proc.returncode != 0:
            print(
                json.dumps(
                    {
                        "batch": "failed",
                        "dryRun": dry_run,
                        "includeCircuitBreaker": args.include_circuit_breaker,
                        "results": results,
                    },
                    indent=2,
                )
            )
            return proc.returncode

    print(
        json.dumps(
            {
                "batch": "completed",
                "dryRun": dry_run,
                "includeCircuitBreaker": args.include_circuit_breaker,
                "ullTarget": ull_target,
                "runbooksExecuted": runbooks,
                "results": results,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
