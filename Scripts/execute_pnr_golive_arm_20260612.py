#!/usr/bin/env python3
"""
RB-PNR-GOLIVE-ARM-20260612
===========================

Narrow bootstrap runbook for sovereign PNR GO-LIVE arming.

Scope:
- Ensures only the required PNR sovereign signer env refs on the KoreNet API deployment.
- Calls only POST /api/v1/pnr/go-live/arm on the repaired PNR module route after API rollout.
- Requires exact runbook confirmation and an explicit signed arming payload.
- Does NOT modify payments, settlement state, or ledger data.

This arming runbook is necessarily PNR-preflight-bootstrap exempt because the
purpose of the runbook is to transition PNR from NotArmed to Armed. The runbook
executor still enforces exact confirmation and immutable audit events before
invoking this script.
"""

from __future__ import annotations

import json
import os
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-PNR-GOLIVE-ARM-20260612"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
DEFAULT_API_BASE_URL = "https://pnr.korenet.cloud"
ARM_PATH = "/api/v1/pnr/go-live/arm"
STATUS_PATH = "/api/v1/pnr/go-live/status"
API_NAMESPACE = "korenet"
API_DEPLOYMENT = "korenet-akskoreneet-korenet-api"
API_CONTAINER = "korenet-api"
SIGNER_SECRET_NAME = "korenet-secrets"
SIGNER_NAME_KEY = "PNR_SOVEREIGN_SIGNER_NAME"
SIGNER_ROLE_KEY = "PNR_SOVEREIGN_SIGNER_ROLE"


def emit(severity: str, message: str, **data: Any) -> None:
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "pnr-golive-arm-runbook",
        "severity": severity,
        "correlationId": os.environ.get("KORENET_CORRELATION_ID", "unknown"),
        "runbookId": RUNBOOK_ID,
        "message": message,
        **data,
    }
    print(json.dumps(record, sort_keys=True), flush=True)


def fail(message: str, exit_code: int = 1, **data: Any) -> None:
    emit("CRITICAL", message, **data)
    raise SystemExit(exit_code)


def load_parameters() -> dict[str, Any]:
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        fail("KORENET_RUNBOOK_PARAMETERS is not valid JSON", 2, error=str(exc))
    if not isinstance(parsed, dict):
        fail("KORENET_RUNBOOK_PARAMETERS must be a JSON object", 2)
    return parsed


def require_confirmation(params: dict[str, Any]) -> None:
    runbook_id = os.environ.get("KORENET_RUNBOOK_ID", "")
    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    if runbook_id != RUNBOOK_ID:
        fail("Runbook ID mismatch", 2, observedRunbookId=runbook_id)
    if phrase != EXPECTED_CONFIRMATION:
        fail("Confirmation phrase mismatch", 2)

    intent = params.get("executionIntentObject") or params.get("execution_intent_object")
    if not isinstance(intent, dict):
        fail("Missing required executionIntentObject", 2)
    if intent.get("runbookId") not in (None, RUNBOOK_ID):
        fail("executionIntentObject.runbookId mismatch", 2, observed=intent.get("runbookId"))
    if intent.get("operatorConfirmation") not in (None, EXPECTED_CONFIRMATION):
        fail("executionIntentObject.operatorConfirmation mismatch", 2)


def require_str(params: dict[str, Any], key: str) -> str:
    value = params.get(key)
    if not isinstance(value, str) or not value.strip():
        fail(f"Missing required arming parameter: {key}", 2)
    return value.strip()


def build_payload(params: dict[str, Any]) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "signedByName": require_str(params, "signedByName"),
        "signedByRole": require_str(params, "signedByRole"),
        "signature": require_str(params, "signature"),
        "signedDate": require_str(params, "signedDate"),
        "confirmShadowAttestation": params.get("confirmShadowAttestation") is True,
    }
    if not payload["confirmShadowAttestation"]:
        fail("confirmShadowAttestation must be true for production PNR arming", 2)
    attestation_prompt_hash = params.get("attestationPromptHash")
    if isinstance(attestation_prompt_hash, str) and attestation_prompt_hash.strip():
        payload["attestationPromptHash"] = attestation_prompt_hash.strip()
    return payload


def redact_payload(payload: dict[str, Any]) -> dict[str, Any]:
    redacted = dict(payload)
    if "signature" in redacted:
        redacted["signature"] = "<redacted>"
    return redacted


def resolve_bearer_token(params: dict[str, Any]) -> str:
    token = os.environ.get("PNR_BEARER_TOKEN") or os.environ.get("SENTINEL_BEARER")
    if token and token.strip():
        return token.strip()

    secret_namespace = str(params.get("tokenSecretNamespace") or "korenet-copilot")
    secret_name = str(params.get("tokenSecretName") or "pnr-ops-auth")
    secret_key = str(params.get("tokenSecretKey") or "JWT_BEARER")
    proc = subprocess.run(
        ["kubectl", "-n", secret_namespace, "get", "secret", secret_name, "-o", f"jsonpath={{.data.{secret_key}}}"],
        text=True,
        capture_output=True,
        timeout=60,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        fail(
            "Unable to resolve PNR bearer token from environment or Kubernetes secret",
            2,
            tokenSecret=f"{secret_namespace}/{secret_name}:{secret_key}",
            stderrTail=proc.stderr[-1000:],
        )
    import base64

    try:
        decoded = base64.b64decode(proc.stdout.strip()).decode("utf-8").strip()
    except Exception as exc:  # noqa: BLE001 - fail closed with redacted context
        fail("Unable to decode PNR bearer token secret", 2, error=str(exc), tokenSecret=f"{secret_namespace}/{secret_name}:{secret_key}")
    if not decoded:
        fail("PNR bearer token secret decoded to an empty value", 2, tokenSecret=f"{secret_namespace}/{secret_name}:{secret_key}")
    return decoded


def run_kubectl(args: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(["kubectl", *args], text=True, capture_output=True, timeout=timeout, check=False)
    command_reads_secret = any(arg.lower() in {"secret", "secrets"} for arg in args)
    emit(
        "LOW" if proc.returncode == 0 else "HIGH",
        "kubectl command completed",
        args=args,
        returnCode=proc.returncode,
        stdoutTail="<redacted: kubectl secret output>" if command_reads_secret else proc.stdout[-2000:],
        stderrTail=proc.stderr[-2000:],
    )
    return proc


def get_json(args: list[str]) -> dict[str, Any]:
    proc = run_kubectl(args, timeout=60)
    if proc.returncode != 0:
        fail("kubectl get failed", proc.returncode or 1, args=args, stderrTail=proc.stderr[-2000:])
    try:
        parsed = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        fail("kubectl returned non-JSON output", 1, args=args, error=str(exc))
    if not isinstance(parsed, dict):
        fail("kubectl JSON output was not an object", 1, args=args)
    return parsed


def check_signer_secret_keys() -> None:
    secret = get_json(["-n", API_NAMESPACE, "get", "secret", SIGNER_SECRET_NAME, "-o", "json"])
    keys = (secret.get("data") or {}).keys()
    missing = [key for key in (SIGNER_NAME_KEY, SIGNER_ROLE_KEY) if key not in keys]
    if missing:
        fail("PNR signer secret keys are missing", 2, secret=f"{API_NAMESPACE}/{SIGNER_SECRET_NAME}", missingKeys=missing)
    emit("LOW", "PNR signer secret keys exist", secret=f"{API_NAMESPACE}/{SIGNER_SECRET_NAME}")


def signer_env_entry(name: str, key: str) -> dict[str, Any]:
    return {
        "name": name,
        "valueFrom": {"secretKeyRef": {"name": SIGNER_SECRET_NAME, "key": key}},
    }


def ensure_signer_config(params: dict[str, Any]) -> None:
    if params.get("ensureSignerConfig") is False:
        emit("HIGH", "Skipping signer env bootstrap because ensureSignerConfig=false")
        return

    check_signer_secret_keys()
    deployment = get_json(["-n", API_NAMESPACE, "get", "deploy", API_DEPLOYMENT, "-o", "json"])
    containers = deployment.get("spec", {}).get("template", {}).get("spec", {}).get("containers") or []
    container_index = next((i for i, c in enumerate(containers) if c.get("name") == API_CONTAINER), 0)
    env = containers[container_index].get("env") or []
    existing_names = {entry.get("name") for entry in env if isinstance(entry, dict)}
    required = [
        signer_env_entry("PnrControlPlane__SovereignSigner__Name", SIGNER_NAME_KEY),
        signer_env_entry("PnrControlPlane__SovereignSigner__Role", SIGNER_ROLE_KEY),
    ]
    missing_entries = [entry for entry in required if entry["name"] not in existing_names]
    if not missing_entries:
        emit("LOW", "PNR signer env refs already configured", deployment=f"{API_NAMESPACE}/{API_DEPLOYMENT}")
        return

    patch = [
        {
            "op": "add",
            "path": f"/spec/template/spec/containers/{container_index}/env/-",
            "value": entry,
        }
        for entry in missing_entries
    ]
    proc = run_kubectl(
        ["-n", API_NAMESPACE, "patch", "deploy", API_DEPLOYMENT, "--type=json", "-p", json.dumps(patch)],
        timeout=120,
    )
    if proc.returncode != 0:
        fail("Failed to patch PNR signer env refs onto API deployment", proc.returncode or 1, stderrTail=proc.stderr[-2000:])
    rollout = run_kubectl(["-n", API_NAMESPACE, "rollout", "status", f"deploy/{API_DEPLOYMENT}", "--timeout=300s"], timeout=360)
    if rollout.returncode != 0:
        fail("API deployment rollout failed after signer env bootstrap", rollout.returncode or 1, stderrTail=rollout.stderr[-2000:])
    emit(
        "HIGH",
        "PNR signer env refs bootstrapped and API rollout completed",
        deployment=f"{API_NAMESPACE}/{API_DEPLOYMENT}",
        addedEnvNames=[entry["name"] for entry in missing_entries],
    )


def request_json(method: str, url: str, token: str, body: dict[str, Any] | None = None) -> tuple[int, str]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/json")
    req.add_header("Authorization", f"Bearer {token}")
    if body is not None:
        req.add_header("Content-Type", "application/json")
    context = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=45, context=context) as resp:  # noqa: S310 - target URL is controlled by runbook params/default
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")


def main() -> int:
    params = load_parameters()
    require_confirmation(params)
    payload = build_payload(params)

    api_base_url = str(params.get("apiBaseUrl") or DEFAULT_API_BASE_URL).rstrip("/")
    ensure_signer_config(params)
    token = resolve_bearer_token(params)
    arm_url = f"{api_base_url}{ARM_PATH}"
    status_url = f"{api_base_url}{STATUS_PATH}"

    emit("CRITICAL", "Starting sovereign PNR GO-LIVE arming", apiBaseUrl=api_base_url, payload=redact_payload(payload))

    status_code, response_text = request_json("POST", arm_url, token, payload)
    response_preview = response_text[:3000]
    emit("HIGH" if 200 <= status_code < 300 else "CRITICAL", "PNR arming endpoint returned", httpStatus=status_code, responsePreview=response_preview)
    if not 200 <= status_code < 300:
        fail("PNR arming failed", 1, httpStatus=status_code, responsePreview=response_preview)

    verify_code, verify_text = request_json("GET", status_url, token)
    verify_preview = verify_text[:3000]
    emit("HIGH", "PNR status verification returned", httpStatus=verify_code, responsePreview=verify_preview)
    if verify_code != 200:
        fail("PNR status verification failed", 1, httpStatus=verify_code, responsePreview=verify_preview)

    try:
        status = json.loads(verify_text)
    except json.JSONDecodeError as exc:
        fail("PNR status verification returned non-JSON", 1, error=str(exc), responsePreview=verify_preview)
    if status.get("killSwitchArmed") is True:
        fail("PNR arming verification failed: kill-switch is armed", 1, status=status)
    if status.get("state") not in (1, "Armed", "ARMED"):
        fail("PNR arming verification failed: state is not Armed", 1, status=status)

    emit("CRITICAL", "PNR GO-LIVE arming completed and verified", status=status)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
