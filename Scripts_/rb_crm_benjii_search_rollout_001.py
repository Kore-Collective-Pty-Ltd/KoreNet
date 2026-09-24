#!/usr/bin/env python3
"""Governed CRM Benjii Search static-asset rollout."""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-CRM-BENJII-SEARCH-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "ROLL_OUT_CRM_BENJII_SEARCH_ASSETS"
APPROVED_IMAGE = (
    "korenetsacr.azurecr.io/crm-portal@sha256:"
    "eca5cadbafb85ff341d460848e791291a49c6c1981b67c0d50696236f7d67b93"
)
NAMESPACE = "default"
DEPLOYMENT = "crm-portal"
SERVICE = "crm-portal"
CONTAINER = "crm-portal"
LOCAL_PORT = 18088


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        return None


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "crm.benjii_search.rollout",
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
        )
    )


def run(args: list[str], timeout: int = 600) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def detail(result: subprocess.CompletedProcess[str]) -> str:
    return (result.stderr or result.stdout or "").strip()[-3000:]


def current_deployment() -> dict[str, Any]:
    result = run(
        ["kubectl", "get", "deployment", DEPLOYMENT, "-n", NAMESPACE, "-o", "json"]
    )
    if result.returncode != 0:
        raise RuntimeError(f"target deployment not readable: {detail(result)}")
    return json.loads(result.stdout)


def deployment_state(deployment: dict[str, Any]) -> tuple[str, str]:
    revision = (
        deployment.get("metadata", {})
        .get("annotations", {})
        .get("deployment.kubernetes.io/revision")
    )
    image = next(
        (
            item.get("image")
            for item in deployment["spec"]["template"]["spec"]["containers"]
            if item.get("name") == CONTAINER
        ),
        None,
    )
    if not revision:
        raise RuntimeError("target deployment revision is missing")
    if not image:
        raise RuntimeError(f"container {CONTAINER} not found")
    return str(revision), str(image)


def server_dry_run(image: str) -> None:
    patch = json.dumps(
        {
            "spec": {
                "template": {
                    "spec": {"containers": [{"name": CONTAINER, "image": image}]}
                }
            }
        }
    )
    result = run(
        [
            "kubectl",
            "patch",
            "deployment",
            DEPLOYMENT,
            "-n",
            NAMESPACE,
            "--type=strategic",
            "--patch",
            patch,
            "--dry-run=server",
            "-o",
            "name",
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(f"server-side dry-run failed: {detail(result)}")


def set_image(image: str) -> None:
    result = run(
        [
            "kubectl",
            "set",
            "image",
            f"deployment/{DEPLOYMENT}",
            f"{CONTAINER}={image}",
            "-n",
            NAMESPACE,
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(f"image update failed: {detail(result)}")


def rollout_status() -> None:
    result = run(
        [
            "kubectl",
            "rollout",
            "status",
            f"deployment/{DEPLOYMENT}",
            "-n",
            NAMESPACE,
            "--timeout=300s",
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(f"rollout did not become ready: {detail(result)}")


def rollback(revision: str) -> list[dict[str, object]]:
    undo = run(
        [
            "kubectl",
            "rollout",
            "undo",
            f"deployment/{DEPLOYMENT}",
            f"--to-revision={revision}",
            "-n",
            NAMESPACE,
        ]
    )
    restored = run(
        [
            "kubectl",
            "rollout",
            "status",
            f"deployment/{DEPLOYMENT}",
            "-n",
            NAMESPACE,
            "--timeout=300s",
        ]
    )
    return [
        {"action": "undo", "exitCode": undo.returncode, "error": detail(undo)},
        {
            "action": "verify",
            "exitCode": restored.returncode,
            "error": detail(restored),
        },
    ]


def request_status(url: str) -> tuple[int, str | None, str | None, bytes]:
    opener = urllib.request.build_opener(NoRedirect)
    request = urllib.request.Request(
        url, headers={"User-Agent": "KoreNet-CRM-BenjiiSearch-Rollout/1.0"}
    )
    try:
        with opener.open(request, timeout=10) as response:
            return (
                int(response.status),
                response.headers.get("Location"),
                response.headers.get("Content-Type"),
                response.read(512),
            )
    except urllib.error.HTTPError as error:
        return (
            int(error.code),
            error.headers.get("Location"),
            error.headers.get("Content-Type"),
            error.read(512),
        )


def validate_runtime_checks(
    checks: dict[str, tuple[int, str | None, str | None, bytes]],
) -> dict[str, object]:
    for key in ("health", "searchCss", "searchJs"):
        if checks[key][0] != 200:
            raise RuntimeError(f"{key} returned HTTP {checks[key][0]}")

    expected_types = {
        "searchCss": {"text/css"},
        "searchJs": {"application/javascript", "text/javascript"},
    }
    for key, accepted_types in expected_types.items():
        content_type = (checks[key][2] or "").split(";", 1)[0].strip().lower()
        body = checks[key][3].lstrip().lower()
        if content_type not in accepted_types:
            raise RuntimeError(
                f"{key} returned Content-Type {content_type or 'missing'}"
            )
        if not body or body.startswith((b"<!doctype html", b"<html")):
            raise RuntimeError(f"{key} returned HTML or an empty asset body")

    query_code, query_location, _, _ = checks["searchQuery"]
    if query_code != 302 or not (query_location or "").startswith(
        "/auth/login?next=/benjii-search/api/query"
    ):
        raise RuntimeError(
            "search query is not protected by the expected login redirect"
        )

    return {
        key: {
            "httpCode": code,
            "location": location,
            "contentType": content_type,
        }
        for key, (code, location, content_type, _) in checks.items()
    }


def verify_runtime() -> dict[str, object]:
    process = subprocess.Popen(
        [
            "kubectl",
            "port-forward",
            f"service/{SERVICE}",
            f"{LOCAL_PORT}:8080",
            "-n",
            NAMESPACE,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    base = f"http://127.0.0.1:{LOCAL_PORT}"
    try:
        last_error = "port-forward did not become ready"
        for _ in range(60):
            try:
                checks = {
                    "health": request_status(f"{base}/health"),
                    "searchCss": request_status(f"{base}/benjii-search/widget.css"),
                    "searchJs": request_status(f"{base}/benjii-search/widget.js"),
                    "searchQuery": request_status(f"{base}/benjii-search/api/query"),
                }
                return validate_runtime_checks(checks)
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
                time.sleep(1)
        raise RuntimeError(f"CRM validation did not pass: {last_error}")
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()


def validate_parameters(parameters: dict[str, Any]) -> None:
    if parameters.get("image") != APPROVED_IMAGE:
        raise RuntimeError("image does not match the approved immutable CRM digest")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise RuntimeError("executionIntentObject is required")
    if intent.get("runbookId") != RUNBOOK_ID:
        raise RuntimeError("executionIntentObject.runbookId mismatch")
    if intent.get("requestedAction") != REQUESTED_ACTION:
        raise RuntimeError(
            f"executionIntentObject.requestedAction must be {REQUESTED_ACTION}"
        )


def execute(parameters: dict[str, Any], correlation_id: str) -> int:
    validate_parameters(parameters)
    deployment = current_deployment()
    previous_revision, previous_image = deployment_state(deployment)
    plan = {
        "namespace": NAMESPACE,
        "deployment": DEPLOYMENT,
        "container": CONTAINER,
        "previousRevision": previous_revision,
        "previousImage": previous_image,
        "targetImage": APPROVED_IMAGE,
    }
    if parameters.get("execute") is not True:
        emit(
            "COMPLETED",
            correlation_id,
            "CRM Benjii Search rollout dry-run completed",
            mode="DRY_RUN",
            plan=plan,
        )
        return 0

    if previous_image == APPROVED_IMAGE:
        verification = verify_runtime()
        emit(
            "COMPLETED",
            correlation_id,
            "CRM Benjii Search rollout already converged",
            mode="VERIFY_ONLY",
            plan=plan,
            verification=verification,
        )
        return 0

    server_dry_run(APPROVED_IMAGE)
    mutated = False
    try:
        set_image(APPROVED_IMAGE)
        mutated = True
        rollout_status()
        verification = verify_runtime()
    except Exception as exc:  # noqa: BLE001
        rollback_evidence = rollback(previous_revision) if mutated else []
        emit(
            "FAILED",
            correlation_id,
            "CRM Benjii Search rollout failed; rollback attempted",
            error=str(exc),
            plan=plan,
            rollback=rollback_evidence,
        )
        raise RuntimeError(
            f"CRM rollout failed: {exc}; rollback={rollback_evidence}"
        ) from exc

    emit(
        "COMPLETED",
        correlation_id,
        "CRM Benjii Search rollout completed",
        mode="EXECUTE",
        plan=plan,
        verification=verification,
    )
    return 0


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        return execute(parameters, correlation_id)
    except (json.JSONDecodeError, RuntimeError, KeyError) as exc:
        emit("FAILED", correlation_id, str(exc))
        return 4


if __name__ == "__main__":
    raise SystemExit(main())
