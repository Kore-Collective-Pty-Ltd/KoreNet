#!/usr/bin/env python3
"""Remove one obsolete Argo-tracked admin ingress after replacement verification."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scale_instruction_gate import (  # noqa: E402
    ScaleInstructionError,
    assert_target_allowed,
    load_instruction,
)

RUNBOOK_ID = "RB-ADMIN-INGRESS-DUPLICATE-CLEANUP-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
STALE_NAMESPACE = "korenet-umbrella"
REPLACEMENT_NAMESPACE = "korenet"
INGRESS_NAME = "korenet-akskoreneet-admin"
SERVICE_NAME = "korenet-akskoreneet-admin"
HOST = "admin-backend.korenet.cloud"
STALE_TRACKING_ID = (
    "korenet-akskoreneet:networking.k8s.io/Ingress:" f"{STALE_NAMESPACE}/{INGRESS_NAME}"
)
REPLACEMENT_TRACKING_ID = (
    "korenet-akskoreneet:networking.k8s.io/Ingress:"
    f"{REPLACEMENT_NAMESPACE}/{INGRESS_NAME}"
)


class RunbookError(RuntimeError):
    pass


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "admin.ingress.duplicate.cleanup",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": True,
                **extra,
            },
            indent=2,
        ),
        flush=True,
    )


def run(args: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["kubectl", *args], capture_output=True, text=True, timeout=timeout
    )


def require(result: subprocess.CompletedProcess[str], operation: str) -> str:
    if result.returncode != 0:
        raise RunbookError(
            f"{operation} failed: {(result.stderr or result.stdout)[-2000:]}"
        )
    return result.stdout


def get_resource(kind: str, namespace: str, name: str) -> dict[str, Any] | None:
    result = run(
        ["get", kind, name, "-n", namespace, "--ignore-not-found", "-o", "json"]
    )
    require(result, f"read {namespace}/{kind}/{name}")
    if not result.stdout.strip():
        return None
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError(
            f"Malformed Kubernetes JSON for {namespace}/{name}"
        ) from error


def tracking_id(resource: dict[str, Any]) -> str | None:
    return (
        resource.get("metadata", {})
        .get("annotations", {})
        .get("argocd.argoproj.io/tracking-id")
    )


def public_status() -> int:
    request = urllib.request.Request(f"https://{HOST}/", method="GET")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except urllib.error.URLError as error:
        raise RunbookError(
            f"Public admin route is unreachable: {error.reason}"
        ) from error


def preflight() -> tuple[dict[str, Any] | None, dict[str, Any]]:
    stale = get_resource("ingress", STALE_NAMESPACE, INGRESS_NAME)
    replacement = get_resource("ingress", REPLACEMENT_NAMESPACE, INGRESS_NAME)
    service = get_resource("service", REPLACEMENT_NAMESPACE, SERVICE_NAME)
    if replacement is None or service is None:
        raise RunbookError("Replacement ingress and service must both exist")
    if tracking_id(replacement) != REPLACEMENT_TRACKING_ID:
        raise RunbookError("Replacement ingress tracking ID mismatch")
    if replacement.get("spec", {}).get("rules", [{}])[0].get("host") != HOST:
        raise RunbookError("Replacement ingress host mismatch")
    protocol = (
        replacement.get("metadata", {})
        .get("annotations", {})
        .get("nginx.ingress.kubernetes.io/backend-protocol", "HTTP")
    )
    if protocol.upper() != "HTTP":
        raise RunbookError("Replacement ingress must use HTTP backend protocol")
    ports = service.get("spec", {}).get("ports", [])
    if not any(port.get("port") == 80 for port in ports):
        raise RunbookError("Replacement service must expose port 80")
    status = public_status()
    if status >= 500:
        raise RunbookError(f"Replacement public route is unhealthy: HTTP {status}")
    if stale is not None and tracking_id(stale) != STALE_TRACKING_ID:
        raise RunbookError("Stale ingress tracking ID mismatch")
    return stale, {"host": HOST, "httpStatus": status, "servicePort": 80}


def execute(stale: dict[str, Any], snapshot: Path) -> None:
    snapshot.write_text(json.dumps(stale), encoding="utf-8")
    dry_run = run(
        [
            "delete",
            "ingress",
            INGRESS_NAME,
            "-n",
            STALE_NAMESPACE,
            "--dry-run=server",
            "-o",
            "name",
        ]
    )
    require(dry_run, "stale ingress server dry-run")
    deleted = run(
        [
            "delete",
            "ingress",
            INGRESS_NAME,
            "-n",
            STALE_NAMESPACE,
            "--wait=true",
        ]
    )
    require(deleted, "stale ingress delete")
    if get_resource("ingress", STALE_NAMESPACE, INGRESS_NAME) is not None:
        raise RunbookError("Stale ingress still exists after deletion")
    status = public_status()
    if status >= 500:
        raise RunbookError(f"Public admin route failed after cleanup: HTTP {status}")


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    try:
        if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise RunbookError("Runbook ID mismatch")
        if os.getenv("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
            raise RunbookError("Confirmation phrase mismatch")
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
        intent = parameters.get("executionIntentObject")
        if (
            not isinstance(intent, dict)
            or intent.get("runbookId") != RUNBOOK_ID
            or intent.get("requestedAction") != "DELETE_OBSOLETE_ADMIN_INGRESS"
            or intent.get("movesMoney") is not False
        ):
            raise RunbookError(
                "Matching non-financial executionIntentObject is required"
            )
        stale, evidence = preflight()
        plan = {
            "delete": f"ingress/{STALE_NAMESPACE}/{INGRESS_NAME}",
            "replacement": f"ingress/{REPLACEMENT_NAMESPACE}/{INGRESS_NAME}",
            "evidence": evidence,
            "alreadyAbsent": stale is None,
        }
        if parameters.get("execute") is not True or stale is None:
            emit(
                "COMPLETED",
                correlation_id,
                "Admin ingress cleanup dry-run completed",
                mode="DRY_RUN",
                plan=plan,
            )
            return 0
        # Owner directive (SCRIPTS remediation): deleting an ingress removes
        # traffic routing — requires an authenticated human instruction
        # artifact (config/scale-control/instructions/<id>.json, action
        # "reclaim" or "decommission") covering this ingress.
        try:
            instruction = load_instruction(parameters.get("instructionId"))
            if instruction["action"] not in {"reclaim", "decommission"}:
                raise ScaleInstructionError(
                    f"instruction action {instruction['action']!r} does not "
                    "authorise ingress removal"
                )
            assert_target_allowed(
                instruction,
                kind="ingress",
                namespace=STALE_NAMESPACE,
                name=INGRESS_NAME,
            )
        except ScaleInstructionError as error:
            raise RunbookError(f"scale-control instruction refused: {error}") from error
        plan["instructionId"] = instruction["instructionId"]
        with tempfile.TemporaryDirectory(prefix="admin-ingress-cleanup-") as directory:
            snapshot = Path(directory) / "stale-ingress.json"
            try:
                execute(stale, snapshot)
            except Exception as error:
                rollback = (
                    run(["apply", "-f", str(snapshot)]) if snapshot.exists() else None
                )
                emit(
                    "FAILED",
                    correlation_id,
                    "Admin ingress cleanup failed; rollback attempted",
                    error=str(error),
                    rollbackSucceeded=rollback is not None and rollback.returncode == 0,
                    plan=plan,
                )
                return 10
        emit(
            "COMPLETED",
            correlation_id,
            "Obsolete admin ingress removed",
            mode="EXECUTE",
            plan=plan,
        )
        return 0
    except (json.JSONDecodeError, RunbookError) as error:
        emit("FAILED", correlation_id, str(error))
        return 10


if __name__ == "__main__":
    sys.exit(main())
