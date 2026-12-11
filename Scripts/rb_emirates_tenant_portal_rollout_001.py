#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Governed rollout of Emirates tenants on the existing KoreNet portal."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-EMIRATES-TENANT-PORTAL-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "ROLL_OUT_EMIRATES_TENANTS_ON_EXISTING_PORTAL"
NAMESPACE = "korenet"
DEPLOYMENT = "korenet-portal"
CONTAINER = "portal"
PVC = "korenet-portal-data"
SECRET = "kore-security-secrets"
SECRET_KEY = "ENCRYPTION_KEY"
SOURCE_COMMIT = "e810317199e0f6349cd8828064ca6d2cab0a3c35"
TARGET_IMAGE = "korenetsacr.azurecr.io/korenet-portal@sha256:ad2a2bf22c1be1275c60e620211a59573c0c591b364f4f88d9a51d13c8c557e3"
ROLLBACK_IMAGE = "korenetsacr.azurecr.io/korenet-portal@sha256:ffbb6b3d4b0af6f194d31b4a09c1abc0cd5e9d19349973c37d39d12b83d84de8"
INGRESS_IP = "172.191.98.135"
HOSTS = {
    "nbd.korenet.cloud": "Emirates NBD",
    "eib.korenet.cloud": "Emirates Islamic",
}
PUBLIC_EXPECTATIONS = {
    "/": 200,
    "/signin": 200,
    "/intake": 200,
    "/healthz": 200,
    "/packs": 404,
    "/documents": 303,
    "/credentials": 303,
    "/vault": 303,
    "/payments": 303,
    "/api/v1/health": 401,
}
FORBIDDEN_PUBLIC_TERMS = (
    "welcome pack",
    "all corridors",
    "rails posture",
    "tenant rails",
    "vault pairing",
    "client_credentials",
    "private rails credentials",
    "pending_bank_credentials",
    "bootstrap mode",
    "vz-bootstrap",
)


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(json.dumps({
        "eventType": "emirates.tenant_portal.rollout",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "status": status,
        "reason": reason,
        "movesMoney": False,
        "enablesPaymentRails": False,
        "linksVaults": False,
        **extra,
    }, indent=2))


def run(args: list[str], *, stdin: str | None = None, timeout: int = 600) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, input=stdin, capture_output=True, text=True, timeout=timeout)


def detail(result: subprocess.CompletedProcess[str]) -> str:
    return (result.stderr or result.stdout or "").strip()[-3000:]


def load_json(result: subprocess.CompletedProcess[str], label: str) -> dict[str, Any]:
    if result.returncode != 0:
        raise RuntimeError(f"{label} failed: {detail(result)}")
    value = json.loads(result.stdout)
    if not isinstance(value, dict):
        raise RuntimeError(f"{label} did not return an object")
    return value


def validate_parameters(params: dict[str, Any]) -> str | None:
    allowed = {
        "namespace", "deployment", "container", "image", "sourceCommit",
        "rollbackImage", "rollbackOnFailure", "executionIntentObject", "execute",
    }
    unknown = sorted(set(params) - allowed)
    if unknown:
        return f"unknown parameters are forbidden: {', '.join(unknown)}"
    expected = {
        "namespace": NAMESPACE,
        "deployment": DEPLOYMENT,
        "container": CONTAINER,
        "image": TARGET_IMAGE,
        "sourceCommit": SOURCE_COMMIT,
        "rollbackImage": ROLLBACK_IMAGE,
        "rollbackOnFailure": True,
    }
    for key, value in expected.items():
        if params.get(key) != value:
            return f"{key} must be {value}"
    intent = params.get("executionIntentObject")
    if not isinstance(intent, dict):
        return "executionIntentObject must be an object"
    if intent.get("runbookId") != RUNBOOK_ID:
        return "executionIntentObject.runbookId mismatch"
    if intent.get("requestedAction") != REQUESTED_ACTION:
        return f"executionIntentObject.requestedAction must be {REQUESTED_ACTION}"
    return None


def pvc_manifest() -> dict[str, Any]:
    return {
        "apiVersion": "v1",
        "kind": "PersistentVolumeClaim",
        "metadata": {"name": PVC, "namespace": NAMESPACE, "labels": {"app": DEPLOYMENT}},
        "spec": {
            "accessModes": ["ReadWriteMany"],
            "storageClassName": "azurefile-csi-premium",
            "resources": {"requests": {"storage": "10Gi"}},
        },
    }


def deployment_patch() -> dict[str, Any]:
    return {"spec": {"template": {"spec": {
        "containers": [{
            "name": CONTAINER,
            "image": TARGET_IMAGE,
            "env": [
                {"name": "KORENET_TENANT_INTAKE_DATA_DIR", "value": "/var/lib/korenet-portal"},
                {"name": "KORENET_TENANT_INTAKE_CREDENTIAL_KEY", "valueFrom": {
                    "secretKeyRef": {"name": SECRET, "key": SECRET_KEY, "optional": False}
                }},
            ],
            "volumeMounts": [{"name": "tenant-intake-data", "mountPath": "/var/lib/korenet-portal"}],
        }],
        "volumes": [{"name": "tenant-intake-data", "persistentVolumeClaim": {"claimName": PVC}}],
    }}}}


def verify_dns() -> dict[str, list[str]]:
    evidence: dict[str, list[str]] = {}
    for host in HOSTS:
        try:
            addresses = sorted({item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)})
        except socket.gaierror as error:
            raise RuntimeError(f"{host} DNS resolution failed: {error}") from error
        if INGRESS_IP not in addresses:
            raise RuntimeError(f"{host} must resolve to {INGRESS_IP}; observed {addresses}")
        evidence[host] = addresses
    return evidence


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201
        return None


def http_get(host: str, path: str) -> tuple[int, str, str]:
    request = urllib.request.Request(
        f"https://{host}{path}", headers={"User-Agent": "KoreNet-Emirates-Portal-Rollout/1.0"}
    )
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=20) as response:
            return (
                int(response.status),
                response.read().decode("utf-8", errors="replace"),
                response.headers.get("Location", ""),
            )
    except urllib.error.HTTPError as error:
        return (
            int(error.code),
            error.read().decode("utf-8", errors="replace"),
            error.headers.get("Location", ""),
        )


def verify_public() -> dict[str, dict[str, int]]:
    evidence: dict[str, dict[str, int]] = {}
    for host in HOSTS:
        host_evidence: dict[str, int] = {}
        for path, expected_status in PUBLIC_EXPECTATIONS.items():
            last_error = ""
            status = 0
            body = ""
            location = ""
            for attempt in range(1, 6):
                try:
                    status, body, location = http_get(host, path)
                    if status == expected_status:
                        break
                    last_error = f"HTTP {status}"
                except (OSError, urllib.error.URLError) as error:
                    last_error = str(error)
                if attempt < 5:
                    time.sleep(5)
            if status != expected_status:
                raise RuntimeError(
                    f"{host}{path} expected HTTP {expected_status}, got {status} "
                    f"after 5 attempts: {last_error}"
                )
            if status == 303 and location != "/signin":
                raise RuntimeError(f"{host}{path} must redirect to /signin; observed {location!r}")
            if status == 200:
                lowered = body.lower()
                leaked = [term for term in FORBIDDEN_PUBLIC_TERMS if term in lowered]
                if leaked:
                    raise RuntimeError(f"{host}{path} disclosed pre-login content: {leaked}")
            host_evidence[path] = status
        evidence[host] = host_evidence
    return evidence


def current_image(deployment: dict[str, Any]) -> str:
    for container in deployment["spec"]["template"]["spec"]["containers"]:
        if container.get("name") == CONTAINER:
            return str(container.get("image", ""))
    raise RuntimeError(f"container {CONTAINER} not found")


def verify_existing_key_reference(deployment: dict[str, Any]) -> None:
    if int(deployment.get("status", {}).get("readyReplicas", 0)) < 1:
        raise RuntimeError("existing portal must have at least one ready replica")
    for container in deployment["spec"]["template"]["spec"]["containers"]:
        if container.get("name") != CONTAINER:
            continue
        for item in container.get("env", []):
            reference = item.get("valueFrom", {}).get("secretKeyRef", {})
            if reference.get("name") == SECRET and reference.get("key") == SECRET_KEY:
                return
    raise RuntimeError(f"existing portal does not reference {SECRET}:{SECRET_KEY}")


def verify_existing_pvc(pvc: dict[str, Any]) -> None:
    spec = pvc.get("spec", {})
    if spec.get("storageClassName") != "azurefile-csi-premium":
        raise RuntimeError("existing PVC storageClassName must be azurefile-csi-premium")
    if spec.get("accessModes") != ["ReadWriteMany"]:
        raise RuntimeError("existing PVC accessModes must be exactly ReadWriteMany")
    if spec.get("resources", {}).get("requests", {}).get("storage") != "10Gi":
        raise RuntimeError("existing PVC storage request must be exactly 10Gi")
    if pvc.get("status", {}).get("phase") != "Bound":
        raise RuntimeError("existing PVC must be Bound")


def rollback(snapshot: dict[str, Any], pvc_created: bool) -> list[dict[str, Any]]:
    evidence: list[dict[str, Any]] = []
    try:
        restored = None
        for _attempt in range(1, 4):
            latest = load_json(run(["kubectl", "-n", NAMESPACE, "get", "deployment", DEPLOYMENT, "-o", "json"]), "read latest deployment")
            snapshot["metadata"]["resourceVersion"] = latest["metadata"]["resourceVersion"]
            restored = run(["kubectl", "-n", NAMESPACE, "replace", "-f", "-"], stdin=json.dumps(snapshot))
            if restored.returncode == 0 or "Conflict" not in detail(restored):
                break
        if restored is None:
            raise RuntimeError("Deployment restore was not attempted")
        evidence.append({"action": "restoreDeployment", "exitCode": restored.returncode, "error": detail(restored)})
        waited = run(["kubectl", "-n", NAMESPACE, "rollout", "status", f"deployment/{DEPLOYMENT}", "--timeout=300s"])
        evidence.append({"action": "verifyRestore", "exitCode": waited.returncode, "error": detail(waited)})
        verified = False
        if restored.returncode == 0 and waited.returncode == 0:
            live = load_json(run(["kubectl", "-n", NAMESPACE, "get", "deployment", DEPLOYMENT, "-o", "json"]), "verify restored deployment")
            verified = current_image(live) == current_image(snapshot) and int(live.get("status", {}).get("readyReplicas", 0)) >= 1
        evidence.append({"action": "verifyRollbackImageAndReadiness", "verified": verified})
    except Exception as error:  # noqa: BLE001 - rollback must preserve original failure reporting
        evidence.append({"action": "restoreDeployment", "exitCode": None, "error": str(error), "verified": False})
    if pvc_created:
        try:
            removed = run(["kubectl", "-n", NAMESPACE, "delete", "pvc", PVC, "--ignore-not-found=true"])
            evidence.append({"action": "removeCreatedPvc", "exitCode": removed.returncode, "error": detail(removed)})
        except Exception as error:  # noqa: BLE001
            evidence.append({"action": "removeCreatedPvc", "exitCode": None, "error": str(error)})
    return evidence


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
    except json.JSONDecodeError as error:
        emit("REJECTED", correlation_id, f"Invalid parameters JSON: {error}")
        return 4
    if not isinstance(params, dict):
        emit("REJECTED", correlation_id, "parameters must be an object")
        return 5
    invalid = validate_parameters(params)
    if invalid:
        emit("REJECTED", correlation_id, invalid)
        return 6

    try:
        dns = verify_dns()
        deployment = load_json(run(["kubectl", "-n", NAMESPACE, "get", "deployment", DEPLOYMENT, "-o", "json"]), "read deployment")
        previous_image = current_image(deployment)
        if previous_image not in {ROLLBACK_IMAGE, TARGET_IMAGE}:
            raise RuntimeError(f"refusing unexpected current image {previous_image}")
        verify_existing_key_reference(deployment)
        pvc_read = run(["kubectl", "-n", NAMESPACE, "get", "pvc", PVC, "-o", "json"])
        if pvc_read.returncode != 0 and "NotFound" not in detail(pvc_read):
            raise RuntimeError(f"PVC preflight failed: {detail(pvc_read)}")
        pvc_exists = pvc_read.returncode == 0
        if pvc_exists:
            verify_existing_pvc(load_json(pvc_read, "read existing PVC"))
        plan = {"dns": dns, "previousImage": previous_image, "targetImage": TARGET_IMAGE, "pvcExists": pvc_exists}
        if params.get("execute") is not True:
            emit("COMPLETED", correlation_id, "Emirates portal rollout dry-run completed", mode="DRY_RUN", plan=plan)
            return 0

        patch_text = json.dumps(deployment_patch())
        dry_run = run(["kubectl", "-n", NAMESPACE, "patch", "deployment", DEPLOYMENT, "--type=strategic", "--patch", patch_text, "--dry-run=server", "-o", "name"])
        if dry_run.returncode != 0:
            raise RuntimeError(f"server-side Deployment dry-run failed: {detail(dry_run)}")
    except Exception as error:  # noqa: BLE001
        emit("REJECTED", correlation_id, str(error))
        return 7

    pvc_created = False
    mutated = False
    try:
        if not pvc_exists:
            created = run(["kubectl", "-n", NAMESPACE, "create", "-f", "-"], stdin=json.dumps(pvc_manifest()))
            if created.returncode != 0:
                raise RuntimeError(f"PVC creation failed: {detail(created)}")
            pvc_created = True
        patched = run(["kubectl", "-n", NAMESPACE, "patch", "deployment", DEPLOYMENT, "--type=strategic", "--patch", patch_text])
        if patched.returncode != 0:
            raise RuntimeError(f"Deployment patch failed: {detail(patched)}")
        mutated = True
        waited = run(["kubectl", "-n", NAMESPACE, "rollout", "status", f"deployment/{DEPLOYMENT}", "--timeout=300s"])
        if waited.returncode != 0:
            raise RuntimeError(f"rollout failed: {detail(waited)}")
        live = load_json(run(["kubectl", "-n", NAMESPACE, "get", "deployment", DEPLOYMENT, "-o", "json"]), "read rolled-out deployment")
        if current_image(live) != TARGET_IMAGE:
            raise RuntimeError("anti-reversion image verification failed")
        public = verify_public()
    except Exception as error:  # noqa: BLE001
        rollback_evidence = rollback(deployment, pvc_created) if mutated or pvc_created else []
        emit("FAILED", correlation_id, str(error), rollback=rollback_evidence)
        return 8

    emit("COMPLETED", correlation_id, "Emirates tenant portal rollout completed", mode="EXECUTE", plan=plan, publicVerification=public)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())