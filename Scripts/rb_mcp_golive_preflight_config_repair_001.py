#!/usr/bin/env python3
# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

"""Repair the mcp-golive PNR preflight configuration under runbook governance."""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-MCP-GOLIVE-PREFLIGHT-CONFIG-REPAIR-001"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "korenet-copilot"
CONFIGMAP = "mcp-golive-config"
DEPLOYMENT = "mcp-golive"
EXPECTED_PNR_URL = "http://koreops-pnr.korenet.svc.cluster.local:8080"
READINESS_URL = "https://mcp-golive.korenet.cloud/readyz"


def emit(severity: str, message: str, **data: Any) -> None:
    print(
        json.dumps(
            {
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "mcp-golive-preflight-config-repair",
                "correlationId": os.environ.get("KORENET_CORRELATION_ID", "unknown"),
                "runbookId": RUNBOOK_ID,
                "severity": severity,
                "message": message,
                **data,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def fail(message: str, exit_code: int = 1, **data: Any) -> None:
    emit("CRITICAL", message, **data)
    raise SystemExit(exit_code)


def load_parameters() -> dict[str, Any]:
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        fail("KORENET_RUNBOOK_PARAMETERS is invalid JSON", 2, error=str(error))
    if not isinstance(parameters, dict):
        fail("KORENET_RUNBOOK_PARAMETERS must be a JSON object", 2)
    return parameters


def require_governance(parameters: dict[str, Any]) -> bool:
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        fail("Runbook ID mismatch", 2)
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_CONFIRMATION:
        fail("Confirmation phrase mismatch", 2)
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        fail("Missing required executionIntentObject", 2)
    if intent.get("runbookId") != RUNBOOK_ID:
        fail("executionIntentObject.runbookId mismatch", 2)
    if intent.get("action") != "repair-mcp-golive-pnr-preflight-config":
        fail("executionIntentObject.action mismatch", 2)
    return parameters.get("execute") is True


def run_kubectl(
    args: list[str], timeout: int = 240
) -> subprocess.CompletedProcess[str]:
    process = subprocess.run(
        ["kubectl", *args],
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    emit(
        "LOW" if process.returncode == 0 else "HIGH",
        "kubectl command completed",
        args=args,
        returnCode=process.returncode,
        stdoutTail=process.stdout[-2000:],
        stderrTail=process.stderr[-2000:],
    )
    return process


def require_success(process: subprocess.CompletedProcess[str], operation: str) -> None:
    if process.returncode != 0:
        fail(
            f"{operation} failed",
            process.returncode or 1,
            stdoutTail=process.stdout[-2000:],
            stderrTail=process.stderr[-2000:],
        )


def read_config() -> dict[str, str]:
    process = run_kubectl(
        ["-n", NAMESPACE, "get", "configmap", CONFIGMAP, "-o", "json"]
    )
    require_success(process, "ConfigMap read")
    try:
        document = json.loads(process.stdout)
    except json.JSONDecodeError as error:
        fail("ConfigMap response was not JSON", 1, error=str(error))
    data = document.get("data") if isinstance(document, dict) else None
    if not isinstance(data, dict):
        fail("ConfigMap data is missing", 1)
    return {str(key): str(value) for key, value in data.items()}


def patch_config(values: dict[str, str | None], *, dry_run: bool) -> None:
    patch = json.dumps({"data": values}, separators=(",", ":"), sort_keys=True)
    args = [
        "-n",
        NAMESPACE,
        "patch",
        "configmap",
        CONFIGMAP,
        "--type=merge",
        "-p",
        patch,
    ]
    if dry_run:
        args.extend(["--dry-run=server", "-o", "json"])
    require_success(run_kubectl(args), "ConfigMap patch")


def restart_and_wait() -> None:
    require_success(
        run_kubectl(
            ["-n", NAMESPACE, "rollout", "restart", f"deployment/{DEPLOYMENT}"]
        ),
        "Deployment restart",
    )
    require_success(
        run_kubectl(
            [
                "-n",
                NAMESPACE,
                "rollout",
                "status",
                f"deployment/{DEPLOYMENT}",
                "--timeout=180s",
            ],
            timeout=210,
        ),
        "Deployment rollout health gate",
    )


def probe_readiness(attempts: int = 12, interval_seconds: float = 5.0) -> None:
    last_error = "no response"
    for attempt in range(1, attempts + 1):
        try:
            request = urllib.request.Request(
                READINESS_URL,
                headers={
                    "Accept": "application/json",
                    "X-Correlation-Id": os.environ.get(
                        "KORENET_CORRELATION_ID", "unknown"
                    ),
                },
            )
            with urllib.request.urlopen(request, timeout=8) as response:
                body = response.read().decode("utf-8", errors="replace")
                if response.status == 200:
                    emit(
                        "LOW",
                        "mcp-golive readiness gate passed",
                        httpStatus=200,
                        responseBody=body[:1000],
                    )
                    return
                last_error = f"HTTP {response.status}: {body[:500]}"
        except (
            Exception
        ) as error:  # urllib exposes transport and non-2xx failures as exceptions.
            last_error = f"{type(error).__name__}: {error}"
        emit(
            "MEDIUM",
            "mcp-golive readiness probe not ready",
            attempt=attempt,
            detail=last_error,
        )
        if attempt < attempts:
            time.sleep(interval_seconds)
    raise RuntimeError(f"mcp-golive readiness did not pass: {last_error}")


def desired_values() -> dict[str, str]:
    return {
        "PNR_PREFLIGHT_URL": EXPECTED_PNR_URL,
        "PNR_PREFLIGHT_DISABLED": "false",
    }


def rollback_values(previous: dict[str, str]) -> dict[str, str | None]:
    return {
        "PNR_PREFLIGHT_URL": previous.get("PNR_PREFLIGHT_URL"),
        "PNR_PREFLIGHT_DISABLED": previous.get("PNR_PREFLIGHT_DISABLED"),
    }


def execute_repair(parameters: dict[str, Any]) -> dict[str, Any]:
    execute = require_governance(parameters)
    previous = read_config()
    expected = desired_values()
    emit(
        "HIGH",
        "mcp-golive PNR preflight configuration repair planned",
        mode="EXECUTE" if execute else "DRY_RUN",
        scope=[
            f"{NAMESPACE}/configmap/{CONFIGMAP}",
            f"{NAMESPACE}/deployment/{DEPLOYMENT}",
        ],
        previous={key: previous.get(key) for key in expected},
        desired=expected,
    )

    if not execute:
        patch_config(expected, dry_run=True)
        return {"status": "DRY_RUN", "previous": previous, "desired": expected}

    try:
        patch_config(expected, dry_run=False)
        restart_and_wait()
        observed = read_config()
        if any(observed.get(key) != value for key, value in expected.items()):
            raise RuntimeError("ConfigMap verification mismatch after rollout")
        probe_readiness()
    except BaseException as error:
        emit(
            "CRITICAL",
            "Repair failed; restoring previous ConfigMap values",
            error=str(error),
        )
        rollback_error: str | None = None
        try:
            patch_config(rollback_values(previous), dry_run=False)
            restart_and_wait()
        except BaseException as rollback_exception:
            rollback_error = str(rollback_exception)
            emit("CRITICAL", "Automatic rollback failed", error=rollback_error)
        fail(
            "mcp-golive PNR preflight configuration repair failed",
            1,
            error=str(error),
            rollbackError=rollback_error,
        )

    emit(
        "HIGH",
        "mcp-golive PNR preflight configuration repair completed",
        observed=expected,
    )
    return {"status": "COMPLETED_LOCAL", "previous": previous, "observed": expected}


def main() -> int:
    execute_repair(load_parameters())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
