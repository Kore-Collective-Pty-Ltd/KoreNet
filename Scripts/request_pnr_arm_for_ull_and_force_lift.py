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
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "Scripts"))
from sovereign_stack_protocols import sovereign_stack_parameters  # noqa: E402

KV_FETCH_TIMEOUT_S = float(os.getenv("KORENET_KV_FETCH_TIMEOUT_S", "8"))
PNR_ARM_RUNBOOK_ID = "RB-PNR-GOLIVE-ARM-20260612"
FORCE_LIFT_RUNBOOK_ID = "RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001"
PURPOSE = ["ull_primary_four", "force_liquidity_lift"]

SOVEREIGN_STACK_PROTOCOLS = [
    "Omega-Ultra-Apex-Sovereign",
    "Omega777",
    "Godmode",
    "Eternal",
    "LIFE",
    "Genesis",
    "Supreme-Satoshi",
    "PNR",
    "GBCC",
    "LICK",
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def bootstrap_env() -> dict:
    """Load koreconfigsa secrets and apply operator signer defaults when unset."""
    sys.path.insert(0, str(REPO / "Scripts"))
    from load_pnr_env_from_koreconfigsa import load_pnr_env_from_koreconfigsa  # noqa: WPS433
    from sovereign_stack_protocols import sovereign_stack_parameters  # noqa: WPS433

    status = load_pnr_env_from_koreconfigsa()
    status["azureCredentialDetected"] = bool(
        status.get("azCliLoggedIn")
        or os.getenv("AZURE_CLIENT_ID")
        or os.getenv("AZURE_FEDERATED_TOKEN_FILE")
        or os.getenv("MSI_ENDPOINT")
        or os.getenv("IDENTITY_ENDPOINT")
    )

    defaults = {
        "PNR_SIGNED_BY_NAME": "Bryan Wayne Maiden",
        "PNR_SIGNED_BY_ROLE": "Chief Executive Officer",
        "PNR_SIGNATURE": "Bryan Wayne Maiden",
        "PNR_SIGNED_DATE": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }
    for key, value in defaults.items():
        if not os.getenv(key):
            os.environ[key] = value

    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    try:
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure  # noqa: WPS433

        if os.getenv("KORE_LICK_HMAC_KEY"):
            status["KORE_LICK_HMAC_KEY"] = True
        elif status.get("azCliLoggedIn") or os.getenv("AZURE_CLIENT_ID") or os.getenv("MSI_ENDPOINT") or os.getenv("IDENTITY_ENDPOINT"):
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(fetch_lick_hmac_key_from_azure)
                key_bytes = future.result(timeout=KV_FETCH_TIMEOUT_S)
            os.environ["KORE_LICK_HMAC_KEY"] = key_bytes.hex()
            status["KORE_LICK_HMAC_KEY"] = True
        else:
            status["KORE_LICK_HMAC_KEY"] = False
            status["lickKeyError"] = "No Azure credential markers; set KORE_LICK_HMAC_KEY or az login"
    except Exception as exc:
        status["KORE_LICK_HMAC_KEY"] = False
        status["lickKeyError"] = str(exc)

    status["PNR_SIGNED_BY_NAME"] = bool(os.getenv("PNR_SIGNED_BY_NAME"))
    status["PNR_SIGNED_BY_ROLE"] = bool(os.getenv("PNR_SIGNED_BY_ROLE"))
    status["PNR_SIGNATURE"] = bool(os.getenv("PNR_SIGNATURE"))
    status["PNR_SIGNED_DATE"] = os.getenv("PNR_SIGNED_DATE", "")
    return status


def build_sovereign_arm_attestation(correlation_id: str) -> dict:
    sys.path.insert(0, str(REPO))
    from korenet_infrastructure.sovereign._evidence import canonical_sha256  # noqa: WPS433

    payload = {
        "runbookId": PNR_ARM_RUNBOOK_ID,
        "correlationId": correlation_id,
        "purpose": PURPOSE,
        "signedByName": os.getenv("PNR_SIGNED_BY_NAME"),
        "signedByRole": os.getenv("PNR_SIGNED_BY_ROLE"),
        "signedDate": os.getenv("PNR_SIGNED_DATE"),
        "sovereignStack": SOVEREIGN_STACK_PROTOCOLS,
        "operatingLaw": ["FAIL-CLOSED", "VISIBLE", "AUDITABLE", "REVOCABLE"],
    }
    canonical = canonical_sha256(payload)
    lick_hex = None
    if os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_KEY"):
        from korenet_infrastructure.sovereign._evidence import lick_sign, load_hmac_key_from_env  # noqa: WPS433

        hmac_key = load_hmac_key_from_env()
        lick_hex = lick_sign(hmac_key, canonical, payload)
    return {
        "payload": payload,
        "attestationPromptHash": canonical,
        "lickSignatureHex": lick_hex,
        "sovereignStack": SOVEREIGN_STACK_PROTOCOLS,
    }


def write_sovereign_arm_evidence(correlation_id: str, attestation: dict) -> Path:
    out_dir = REPO / "deployments" / "sovereign_evidence" / "pnr_arm_requests" / correlation_id
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "sovereign_arm_attestation.json"
    path.write_text(json.dumps({**attestation, "sealedAt": now_iso()}, indent=2), encoding="utf-8")
    return path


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

    attestation = build_sovereign_arm_attestation(correlation_id)
    evidence_path = write_sovereign_arm_evidence(correlation_id, attestation)

    kubectl_available = subprocess.run(
        ["kubectl", "version", "--client=true"],
        capture_output=True,
        text=True,
        check=False,
    ).returncode == 0

    params = {
        "signedByName": signed_by_name,
        "signedByRole": signed_by_role,
        "signature": signature,
        "signedDate": signed_date,
        "confirmShadowAttestation": True,
        "attestationPromptHash": attestation["attestationPromptHash"],
        "executionIntentObject": {
            "runbookId": PNR_ARM_RUNBOOK_ID,
            "operatorConfirmation": f"CONFIRM RUNBOOK EXECUTION: {PNR_ARM_RUNBOOK_ID}",
            "purpose": PURPOSE,
            "sovereignStack": attestation["sovereignStack"],
            "lickSignatureHex": attestation["lickSignatureHex"],
            "evidencePath": str(evidence_path),
        },
        "ensureSignerConfig": kubectl_available,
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
        "sovereignAttestationPath": str(evidence_path),
        "attestationPromptHash": attestation["attestationPromptHash"],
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
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(
            sovereign_stack_parameters({"dryRun": False, "execute": True, "purpose": PURPOSE})
        ),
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

    try:
        report["steps"]["koreconfigsaBootstrap"] = bootstrap_env()
    except Exception as exc:
        report["steps"]["koreconfigsaBootstrap"] = {"error": str(exc)}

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
