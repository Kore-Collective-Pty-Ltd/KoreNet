#!/usr/bin/env python3
"""RB-PORTAL-PACK-AUTH-ROLLOUT-001: governed korenet-portal security rollout.

Ships the fix for the unauthenticated welcome-pack download
(``GET /packs/{tenant_id}/download``) which served client_secret, the HS256
JWT secret and the PFX passphrase to anonymous callers.

Moves no money. Customer-visible: korenet.cloud is the public portal, so the
post-rollout gate asserts the site still answers 200 BEFORE declaring success,
and rolls back to the previous revision on any failure.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-PORTAL-PACK-AUTH-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "ROLL_OUT_PORTAL_PACK_DOWNLOAD_AUTH_FIX"
NAMESPACE = "korenet"
DEPLOYMENT = "korenet-portal"
SERVICE = "korenet-portal"
CONTAINER = "portal"
LOCAL_PORT = 18087
IMAGE_RE = re.compile(r"^korenetsacr\.azurecr\.io/korenet-portal@sha256:[a-f0-9]{64}$")
# Probed anonymously after rollout; must 404 once the fix is live.
PROBE_TENANTS = ("absa", "investec", "sarb", "vector-zulu")


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "portal.pack_auth.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "auditId": f"PORTAL-PACK-AUTH-AUDIT-{correlation_id}",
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


def _detail(result: subprocess.CompletedProcess[str]) -> str:
    return (result.stderr or result.stdout or "").strip()[-3000:]


def _status(url: str) -> int:
    request = urllib.request.Request(
        url, headers={"User-Agent": "KoreNet-Portal-PackAuth-Rollout/1.0"}
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return int(response.status)
    except urllib.error.HTTPError as error:
        return int(error.code)


def verify_pack_auth() -> dict[str, Any]:
    """Assert the site still serves AND anonymous pack download is refused.

    Port-forwards the service so the gate tests the newly rolled-out pods
    directly rather than whatever the public edge happens to be caching.
    """
    process = subprocess.Popen(
        [
            "kubectl",
            "port-forward",
            f"service/{SERVICE}",
            f"{LOCAL_PORT}:80",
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
        for _ in range(30):
            try:
                home = _status(f"{base}/")
                if home != 200:
                    raise RuntimeError(
                        f"portal home returned HTTP {home}, expected 200"
                    )

                refused: dict[str, int] = {}
                for tenant in PROBE_TENANTS:
                    code = _status(f"{base}/packs/{tenant}/download")
                    refused[tenant] = code
                    if code != 404:
                        raise RuntimeError(
                            f"anonymous pack download for {tenant} returned HTTP {code}, "
                            "expected 404 — the fix is NOT live"
                        )

                packs_page = _status(f"{base}/packs")
                if packs_page != 404:
                    raise RuntimeError(
                        f"anonymous /packs returned HTTP {packs_page}, expected 404"
                    )

                return {
                    "homeStatus": home,
                    "anonymousPacksIndexStatus": packs_page,
                    "anonymousPackDownloadStatuses": refused,
                }
            except Exception as exc:  # noqa: BLE001 - retried until timeout
                last_error = str(exc)
                time.sleep(1)
        raise RuntimeError(f"pack-auth validation did not pass: {last_error}")
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        emit("FAILED", correlation_id, f"Invalid parameters JSON: {exc}")
        return 4

    image = params.get("image")
    execute = params.get("execute") is True
    if not isinstance(image, str) or not IMAGE_RE.fullmatch(image):
        emit(
            "REJECTED",
            correlation_id,
            "image must be an immutable korenetsacr korenet-portal digest",
        )
        return 5

    intent = params.get("executionIntentObject")
    if not isinstance(intent, dict) or not intent:
        emit("REJECTED", correlation_id, "executionIntentObject is required")
        return 6
    if intent.get("runbookId") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "executionIntentObject.runbookId mismatch")
        return 7
    if intent.get("requestedAction") != REQUESTED_ACTION:
        emit(
            "REJECTED",
            correlation_id,
            f"executionIntentObject.requestedAction must be {REQUESTED_ACTION}",
        )
        return 8

    current = run(
        ["kubectl", "get", "deployment", DEPLOYMENT, "-n", NAMESPACE, "-o", "json"]
    )
    if current.returncode != 0:
        emit(
            "REJECTED",
            correlation_id,
            "Target deployment not readable",
            error=_detail(current),
        )
        return 9
    deployment = json.loads(current.stdout)
    previous_revision = (
        deployment.get("metadata", {})
        .get("annotations", {})
        .get("deployment.kubernetes.io/revision")
    )
    if not previous_revision:
        emit("REJECTED", correlation_id, "Target deployment revision is missing")
        return 10
    previous_image = next(
        (
            container.get("image")
            for container in deployment["spec"]["template"]["spec"]["containers"]
            if container.get("name") == CONTAINER
        ),
        None,
    )
    if not previous_image:
        emit("REJECTED", correlation_id, f"Container {CONTAINER} not found")
        return 11

    plan = {
        "namespace": NAMESPACE,
        "deployment": DEPLOYMENT,
        "container": CONTAINER,
        "previousImage": previous_image,
        "targetImage": image,
        "previousRevision": previous_revision,
        "probeTenants": list(PROBE_TENANTS),
    }
    if not execute:
        emit(
            "COMPLETED",
            correlation_id,
            "Portal pack-auth rollout dry-run completed",
            mode="DRY_RUN",
            plan=plan,
        )
        return 0

    patch = json.dumps(
        {
            "spec": {
                "template": {
                    "spec": {"containers": [{"name": CONTAINER, "image": image}]}
                }
            }
        }
    )
    server_dry_run = run(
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
    if server_dry_run.returncode != 0:
        emit(
            "REJECTED",
            correlation_id,
            "Server-side dry-run failed",
            error=_detail(server_dry_run),
        )
        return 12

    changed = run(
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
    mutated = changed.returncode == 0
    try:
        if not mutated:
            raise RuntimeError(_detail(changed))
        rollout = run(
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
        if rollout.returncode != 0:
            raise RuntimeError(_detail(rollout))
        validation = verify_pack_auth()
    except Exception as exc:  # noqa: BLE001 - always rolls back and reports
        rollback = []
        if mutated:
            undo = run(
                [
                    "kubectl",
                    "rollout",
                    "undo",
                    f"deployment/{DEPLOYMENT}",
                    f"--to-revision={previous_revision}",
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
            rollback = [
                {"action": "undo", "exitCode": undo.returncode, "error": _detail(undo)},
                {
                    "action": "verify",
                    "exitCode": restored.returncode,
                    "error": _detail(restored),
                },
            ]
        emit(
            "FAILED",
            correlation_id,
            "Portal pack-auth rollout failed; rollback attempted",
            error=str(exc),
            rollback=rollback,
        )
        return 13

    emit(
        "COMPLETED",
        correlation_id,
        "Portal pack-auth rollout completed",
        mode="EXECUTE",
        plan=plan,
        validation=validation,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
