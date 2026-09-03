#!/usr/bin/env python3
"""Remove incompatible ingress external auth from the Bot Framework callback."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-TEAMS-BOT-CALLBACK-INGRESS-REPAIR-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
EXPECTED_ACTION = "REPAIR_TEAMS_BOT_CALLBACK_INGRESS"
NAMESPACE = "default"
INGRESS = "korenet-comms-teams-bot"
HOST = "teams-bot.korenet.cloud"
CALLBACK_URL = f"https://{HOST}/api/messages"
FORBIDDEN_ANNOTATIONS = {
    "nginx.ingress.kubernetes.io/auth-url",
    "nginx.ingress.kubernetes.io/auth-snippet",
    "nginx.ingress.kubernetes.io/auth-response-headers",
}


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "teams.bot.callback.ingress.repair",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": True,
                **extra,
            },
            sort_keys=True,
        )
    )


def validate_parameters(parameters: dict[str, Any]) -> str | None:
    if set(parameters) != {"execute", "executionIntentObject"}:
        return "Only execute and executionIntentObject parameters are allowed"
    if type(parameters.get("execute")) is not bool:
        return "execute must be a boolean"
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        return "executionIntentObject is required"
    expected = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": EXPECTED_ACTION,
        "movesMoney": False,
        "setsCustomerVisible": True,
    }
    for key, value in expected.items():
        if intent.get(key) != value:
            return f"executionIntentObject.{key} mismatch"
    return None


def run_kubectl(args: list[str], *, input_text: str | None = None) -> str:
    completed = subprocess.run(
        ["kubectl", *args],
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
        timeout=180,
    )
    if completed.returncode != 0:
        detail = completed.stderr.strip().replace("\n", " ")[:500]
        raise RuntimeError(f"kubectl failed with exit {completed.returncode}: {detail}")
    return completed.stdout


def capture_ingress() -> tuple[str, dict[str, Any]]:
    raw = run_kubectl(["get", "ingress", INGRESS, "-n", NAMESPACE, "-o", "json"])
    ingress = json.loads(raw)
    metadata = ingress.get("metadata", {})
    if metadata.get("name") != INGRESS or metadata.get("namespace") != NAMESPACE:
        raise RuntimeError("Ingress identity mismatch")
    hosts = {rule.get("host") for rule in ingress.get("spec", {}).get("rules", [])}
    if hosts != {HOST}:
        raise RuntimeError(f"Ingress must own only {HOST}")
    return raw, ingress


def forbidden_present(ingress: dict[str, Any]) -> list[str]:
    annotations = ingress.get("metadata", {}).get("annotations", {})
    return sorted(FORBIDDEN_ANNOTATIONS & set(annotations))


def repair_patch(ingress: dict[str, Any]) -> list[dict[str, str]]:
    annotations = ingress.get("metadata", {}).get("annotations", {})
    operations = []
    for key in sorted(FORBIDDEN_ANNOTATIONS & set(annotations)):
        escaped = key.replace("~", "~0").replace("/", "~1")
        operations.append({"op": "remove", "path": f"/metadata/annotations/{escaped}"})
    return operations


def apply_patch(operations: list[dict[str, str]]) -> None:
    if not operations:
        return
    run_kubectl(
        [
            "patch",
            "ingress",
            INGRESS,
            "-n",
            NAMESPACE,
            "--type=json",
            "--patch",
            json.dumps(operations, separators=(",", ":")),
        ]
    )


def restore_ingress(raw: str) -> None:
    ingress = json.loads(raw)
    annotations = ingress.get("metadata", {}).get("annotations", {})
    captured = {
        key: annotations[key] for key in FORBIDDEN_ANNOTATIONS if key in annotations
    }
    if not captured:
        return
    patch = json.dumps({"metadata": {"annotations": captured}}, separators=(",", ":"))
    run_kubectl(
        [
            "patch",
            "ingress",
            INGRESS,
            "-n",
            NAMESPACE,
            "--type=merge",
            "--patch",
            patch,
        ]
    )


def callback_reaches_application() -> tuple[bool, int, str]:
    request = urllib.request.Request(
        CALLBACK_URL,
        data=b"{}",
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            status = response.status
            content_type = response.headers.get("Content-Type", "")
            body = response.read(512).decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        status = error.code
        content_type = error.headers.get("Content-Type", "")
        body = error.read(512).decode("utf-8", "replace")
    nginx_denial = (
        status == 401 and "text/html" in content_type and "nginx" in body.lower()
    )
    return not nginx_denial, status, content_type


def execute_repair(correlation_id: str, execute: bool) -> int:
    raw, ingress = capture_ingress()
    present = forbidden_present(ingress)
    evidence = {
        "resource": f"{NAMESPACE}/ingress/{INGRESS}",
        "host": HOST,
        "callbackUrl": CALLBACK_URL,
        "snapshotSha256": hashlib.sha256(raw.encode()).hexdigest(),
        "forbiddenAnnotations": present,
    }
    if not execute:
        emit("DRY_RUN", correlation_id, "Ingress captured; no changes made", **evidence)
        return 0

    try:
        apply_patch(repair_patch(ingress))
        _, verified = capture_ingress()
        remaining = forbidden_present(verified)
        if remaining:
            raise RuntimeError(f"Forbidden annotations remain: {remaining}")
        reached, status, content_type = callback_reaches_application()
        if not reached:
            raise RuntimeError("Callback still receives nginx external-auth 401")
    except Exception as exc:
        recovery_error = None
        try:
            restore_ingress(raw)
        except Exception as recovery_exc:
            recovery_error = str(recovery_exc)
        emit(
            "FAILED",
            correlation_id,
            "Repair failed; exact ingress restore attempted",
            error=str(exc),
            recoveryError=recovery_error,
            **evidence,
        )
        return 10 if recovery_error is None else 11

    emit(
        "COMPLETED",
        correlation_id,
        "Bot callback reaches application authentication without nginx external auth",
        callbackStatus=status,
        callbackContentType=content_type,
        annotationsRemoved=present,
        idempotentNoOp=not present,
        **evidence,
    )
    return 0


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        parsed = uuid.UUID(correlation_id)
    except (ValueError, AttributeError):
        parsed = None
    if parsed is None or parsed.version != 4 or str(parsed) != correlation_id.lower():
        emit(
            "REJECTED", correlation_id, "A canonical UUID v4 correlationId is required"
        )
        return 2
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 3
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 4
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        emit("REJECTED", correlation_id, f"Invalid parameters JSON: {exc}")
        return 5
    error = validate_parameters(parameters)
    if error:
        emit("REJECTED", correlation_id, error)
        return 6
    return execute_repair(correlation_id, parameters["execute"])


if __name__ == "__main__":
    raise SystemExit(main())
