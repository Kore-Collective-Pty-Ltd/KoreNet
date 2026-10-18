#!/usr/bin/env python3
"""Remove incompatible ingress external auth from the Bot Framework callback."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
import ssl
import urllib.error
import urllib.request
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-TEAMS-BOT-CALLBACK-INGRESS-REPAIR-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
EXPECTED_ACTION = "REPAIR_TEAMS_BOT_CALLBACK_INGRESS"
NAMESPACE = "default"
INGRESS = "korenet-comms-teams-bot"
HOST = "teams-bot.korenet.cloud"
CALLBACK_URL = f"https://{HOST}/api/messages"
REGISTERED_HOST = "msteams.korenet.cloud"
CONVERGENCE_SECONDS = 60
POLL_SECONDS = 2
REGISTERED_RULE = {
    "host": REGISTERED_HOST,
    "http": {
        "paths": [
            {
                "path": "/api/messages",
                "pathType": "Exact",
                "backend": {
                    "service": {
                        "name": "korenet-korenet-msteams",
                        "port": {"number": 8080},
                    }
                },
            }
        ]
    },
}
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
    if hosts not in ({HOST}, {HOST, REGISTERED_HOST}):
        raise RuntimeError("Ingress owns unexpected hosts")
    if not metadata.get("uid") or not metadata.get("resourceVersion"):
        raise RuntimeError("Ingress identity/version evidence is missing")
    for rule in ingress["spec"]["rules"]:
        if rule.get("host") == REGISTERED_HOST and rule != REGISTERED_RULE:
            raise RuntimeError(
                "Existing registered callback rule differs from fixed route"
            )
    return raw, ingress


def forbidden_present(ingress: dict[str, Any]) -> list[str]:
    annotations = ingress.get("metadata", {}).get("annotations", {})
    return sorted(FORBIDDEN_ANNOTATIONS & set(annotations))


def desired_spec(ingress: dict[str, Any]) -> dict[str, Any]:
    spec = deepcopy(ingress["spec"])
    if not any(rule.get("host") == REGISTERED_HOST for rule in spec["rules"]):
        spec["rules"].append(deepcopy(REGISTERED_RULE))
    tls = [entry for entry in spec.get("tls", []) if HOST in entry.get("hosts", [])]
    if len(tls) != 1 or not tls[0].get("secretName"):
        raise RuntimeError("Expected callback TLS binding is missing or ambiguous")
    if REGISTERED_HOST not in tls[0]["hosts"]:
        tls[0]["hosts"].append(REGISTERED_HOST)
    return spec


def repair_patch(ingress: dict[str, Any]) -> list[dict[str, Any]]:
    annotations = ingress.get("metadata", {}).get("annotations", {})
    operations = [
        {"op": "test", "path": "/metadata/uid", "value": ingress["metadata"]["uid"]},
        {
            "op": "test",
            "path": "/metadata/resourceVersion",
            "value": ingress["metadata"]["resourceVersion"],
        },
        {"op": "test", "path": "/spec", "value": ingress["spec"]},
    ]
    for key in sorted(FORBIDDEN_ANNOTATIONS & set(annotations)):
        escaped = key.replace("~", "~0").replace("/", "~1")
        operations.append({"op": "remove", "path": f"/metadata/annotations/{escaped}"})
    spec = desired_spec(ingress)
    if spec != ingress["spec"]:
        operations.append({"op": "replace", "path": "/spec", "value": spec})
    return operations


def apply_patch(operations: list[dict[str, Any]]) -> None:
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
    _, current = capture_ingress()
    if current["metadata"]["uid"] != ingress["metadata"]["uid"]:
        raise RuntimeError("Ingress replaced during repair; refusing rollback")
    expected_annotations = dict(ingress.get("metadata", {}).get("annotations", {}))
    for key in FORBIDDEN_ANNOTATIONS:
        expected_annotations.pop(key, None)
    if current["spec"] == ingress["spec"] and current["metadata"].get(
        "annotations", {}
    ) == ingress["metadata"].get("annotations", {}):
        return
    if (
        current["spec"] != desired_spec(ingress)
        or current["metadata"].get("annotations", {}) != expected_annotations
    ):
        raise RuntimeError("Concurrent ingress change; refusing rollback overwrite")
    annotations = ingress.get("metadata", {}).get("annotations", {})
    apply_patch(
        [
            {
                "op": "test",
                "path": "/metadata/uid",
                "value": current["metadata"]["uid"],
            },
            {
                "op": "test",
                "path": "/metadata/resourceVersion",
                "value": current["metadata"]["resourceVersion"],
            },
            {"op": "test", "path": "/spec", "value": current["spec"]},
            {"op": "add", "path": "/metadata/annotations", "value": annotations},
            {"op": "replace", "path": "/spec", "value": ingress["spec"]},
        ]
    )
    _, restored = capture_ingress()
    if (
        restored["spec"] != ingress["spec"]
        or restored["metadata"].get("annotations", {}) != annotations
    ):
        raise RuntimeError("Ingress restoration verification failed")


class RejectCallbackRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError("Callback redirect is not permitted")


def callback_reaches_application(
    *, timeout: float = 20, observations: list[dict[str, Any]] | None = None
) -> tuple[bool, int, str]:
    opener = urllib.request.build_opener(RejectCallbackRedirect())
    for host in (HOST, REGISTERED_HOST):
        for method in ("GET", "POST"):
            request = urllib.request.Request(
                f"https://{host}/api/messages",
                method=method,
                data=b"{}" if method == "POST" else None,
                headers={"Content-Type": "application/json"},
            )
            try:
                with opener.open(request, timeout=timeout) as response:
                    status = response.status
                    content_type = response.headers.get("Content-Type", "")
            except urllib.error.HTTPError as error:
                status = error.code
                content_type = error.headers.get("Content-Type", "")
                error.close()
            if observations is not None:
                observations.append(
                    {"host": host, "method": method, "httpStatus": status}
                )
            accepted = status == 405 if method == "GET" else status in (400, 401, 403)
            if not accepted:
                return False, status, content_type
    return True, status, content_type


def wait_for_callback(original: dict[str, Any], correlation_id: str) -> tuple[int, str]:
    expected = desired_spec(original)
    annotations = dict(original.get("metadata", {}).get("annotations", {}))
    for key in FORBIDDEN_ANNOTATIONS:
        annotations.pop(key, None)
    deadline = time.monotonic() + CONVERGENCE_SECONDS
    attempt = 0
    while True:
        _, current = capture_ingress()
        if (
            current["metadata"]["uid"] != original["metadata"]["uid"]
            or current["spec"] != expected
            or current["metadata"].get("annotations", {}) != annotations
        ):
            raise RuntimeError("Concurrent ingress change during callback convergence")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise RuntimeError("Callback convergence deadline exceeded")
        attempt += 1
        observations: list[dict[str, Any]] = []
        try:
            reached, status, content_type = callback_reaches_application(
                timeout=min(5, remaining / 4), observations=observations
            )
        except (urllib.error.URLError, TimeoutError) as error:
            if isinstance(getattr(error, "reason", None), ssl.SSLError):
                raise
            reached, status, content_type = False, 0, ""
            observations.append({"transportErrorType": type(error).__name__})
        emit(
            "VERIFYING",
            correlation_id,
            "Callback convergence probe",
            attempt=attempt,
            observations=observations,
        )
        if reached and time.monotonic() <= deadline:
            return status, content_type
        if status not in (0, 404, 502, 503, 504):
            raise RuntimeError(f"Callback rejected verification with HTTP {status}")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise RuntimeError("Callback convergence deadline exceeded")
        time.sleep(min(POLL_SECONDS, remaining))


def execute_repair(correlation_id: str, execute: bool) -> int:
    raw, ingress = capture_ingress()
    present = forbidden_present(ingress)
    expected_spec = desired_spec(ingress)
    evidence = {
        "resource": f"{NAMESPACE}/ingress/{INGRESS}",
        "host": HOST,
        "callbackUrl": CALLBACK_URL,
        "registeredCallbackUrl": f"https://{REGISTERED_HOST}/api/messages",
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
        if verified["spec"] != expected_spec:
            raise RuntimeError("Callback alias configuration did not converge")
        status, content_type = wait_for_callback(ingress, correlation_id)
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
        idempotentNoOp=not present and expected_spec == ingress["spec"],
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
