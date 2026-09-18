#!/usr/bin/env python3
"""Governed ABN AMRO Business Account Insight API and route rollout.

This runbook is dry-run by default and cannot move money. It mutates only the
fixed ABN API Deployment plus the canonical ABN credential-page ConfigMap,
Deployment, Service and Ingress. Every mutated object is captured before the
change and restored on any rollout or verification failure.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-ABNAMRO-ACCOUNT-INFORMATION-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "ROLL_OUT_ABNAMRO_ACCOUNT_INFORMATION"

NAMESPACE = "korenet"
API_DEPLOYMENT = "korenet-api-abnamro"
API_CONTAINER = "korenet-api"
PAGE_DEPLOYMENT = "abnamro-iso20022-credentials-page"
PAGE_CONFIGMAP = "abnamro-iso20022-credentials-page"
PAGE_SERVICE = "abnamro-iso20022-credentials-page"
INGRESS = "abnamro-tenant"
MANIFEST_PATH = Path("Infrastructure/k8s/abnamro-credentials-page.yaml")
INGRESS_MANIFEST_PATH = Path("Infrastructure/k8s/abnamro-ingress.yaml")
PUBLIC_BASE_URL = "https://abn-amro.korenet.cloud"
LOCAL_PORT = 18098
ROLLOUT_TIMEOUT = "300s"

IMAGE_RE = re.compile(r"^korenetsacr\.azurecr\.io/korenet-api@sha256:[a-f0-9]{64}$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
COMMIT_RE = re.compile(r"^[a-f0-9]{40}$")


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "abnamro.account_information.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "auditId": f"ABNAMRO-ACCOUNT-INFORMATION-{correlation_id}",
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


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require_resource(resource_type: str, name: str) -> dict[str, Any]:
    result = run(
        [
            "kubectl",
            "get",
            resource_type,
            name,
            "-n",
            NAMESPACE,
            "-o",
            "json",
        ]
    )
    if result.returncode != 0:
        raise RuntimeError(f"Cannot read {resource_type}/{name}: {detail(result)}")
    resource = json.loads(result.stdout)
    if not isinstance(resource, dict):
        raise RuntimeError(f"Invalid Kubernetes response for {resource_type}/{name}")
    return resource


def current_container_image(deployment: dict[str, Any], container_name: str) -> str:
    containers = deployment["spec"]["template"]["spec"]["containers"]
    for container in containers:
        if container.get("name") == container_name:
            image = container.get("image")
            if isinstance(image, str) and image:
                return image
    raise RuntimeError(f"Container {container_name} is absent from Deployment")


def sanitize_resource(resource: dict[str, Any]) -> dict[str, Any]:
    restored = copy.deepcopy(resource)
    restored.pop("status", None)
    metadata = restored.setdefault("metadata", {})
    for key in (
        "creationTimestamp",
        "deletionGracePeriodSeconds",
        "deletionTimestamp",
        "generation",
        "managedFields",
        "resourceVersion",
        "selfLink",
        "uid",
    ):
        metadata.pop(key, None)
    annotations = metadata.get("annotations")
    if isinstance(annotations, dict):
        annotations.pop("kubectl.kubernetes.io/last-applied-configuration", None)
        if not annotations:
            metadata.pop("annotations", None)
    return restored


def restore_resources(resources: list[dict[str, Any]]) -> list[dict[str, object]]:
    payload = {
        "apiVersion": "v1",
        "kind": "List",
        "items": [sanitize_resource(resource) for resource in resources],
    }
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", encoding="utf-8", delete=False
    ) as stream:
        json.dump(payload, stream)
        snapshot_path = stream.name
    try:
        applied = run(["kubectl", "apply", "-f", snapshot_path])
        return [
            {
                "action": "restore-resources",
                "exitCode": applied.returncode,
                "detail": detail(applied),
            }
        ]
    finally:
        Path(snapshot_path).unlink(missing_ok=True)


def status(url: str) -> tuple[int, str]:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "KoreNet-ABNAMRO-AccountInformation-Rollout/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return int(response.status), response.read().decode(
                "utf-8", errors="replace"
            )
    except urllib.error.HTTPError as error:
        return int(error.code), error.read().decode("utf-8", errors="replace")


def verify_direct_service() -> dict[str, object]:
    process = subprocess.Popen(
        [
            "kubectl",
            "port-forward",
            f"service/{API_DEPLOYMENT}",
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
        for _ in range(30):
            try:
                account_status, account_body = status(
                    f"{base}/api/v1/abnamro/account-information/health"
                )
                payment_status, _ = status(f"{base}/api/v1/abnamro/iso20022/health")
                credentials_status, credentials_body = status(
                    f"{base}/api/v1/abnamro/account-information/credentials/status"
                )
                if (
                    account_status != 200
                    or "abnamro-business-account-insight" not in account_body
                ):
                    raise RuntimeError(
                        f"direct Account Information health returned HTTP {account_status} or wrong marker"
                    )
                if payment_status != 200:
                    raise RuntimeError(
                        f"existing ISO 20022 health returned HTTP {payment_status}"
                    )
                if credentials_status != 200:
                    raise RuntimeError(
                        f"credential status returned HTTP {credentials_status}"
                    )
                credential_json = json.loads(credentials_body)
                status_payload = credential_json.get("status", {})
                serialized = json.dumps(status_payload, sort_keys=True)
                forbidden_keys = (
                    '"clientId"',
                    '"apiKey"',
                    '"transportCertificateBase64"',
                    '"transportCertificatePassword"',
                )
                if any(key in serialized for key in forbidden_keys):
                    raise RuntimeError(
                        "credential status exposed a credential value field"
                    )
                return {
                    "accountInformationHealth": account_status,
                    "iso20022Health": payment_status,
                    "credentialStatus": credentials_status,
                }
            except Exception as exc:  # noqa: BLE001 - bounded readiness retry
                last_error = str(exc)
                time.sleep(1)
        raise RuntimeError(f"direct service verification failed: {last_error}")
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()


def verify_public() -> dict[str, object]:
    last_error = "public verification did not run"
    for _ in range(30):
        try:
            health_status, health_body = status(
                f"{PUBLIC_BASE_URL}/api/v1/abnamro/account-information/health"
            )
            page_status, page_body = status(f"{PUBLIC_BASE_URL}/iso20022-credentials")
            protected_status, _ = status(
                f"{PUBLIC_BASE_URL}/api/v1/abnamro/account-information/accounts/"
                "NL12ABNA9999876523/details?rail=sandbox"
            )
            if (
                health_status != 200
                or "abnamro-business-account-insight" not in health_body
            ):
                raise RuntimeError(
                    f"public Account Information health returned HTTP {health_status} or wrong marker"
                )
            if (
                page_status != 200
                or "Business Account Insight (read-only)" not in page_body
            ):
                raise RuntimeError(
                    f"credential page returned HTTP {page_status} or lacks product selector"
                )
            if protected_status not in (401, 403):
                raise RuntimeError(
                    f"anonymous account details returned HTTP {protected_status}, expected 401/403"
                )
            return {
                "accountInformationHealth": health_status,
                "credentialPage": page_status,
                "anonymousAccountDetails": protected_status,
            }
        except Exception as exc:  # noqa: BLE001 - bounded ingress convergence retry
            last_error = str(exc)
            time.sleep(2)
    raise RuntimeError(f"public verification failed: {last_error}")


def verify_ingress_paths() -> list[str]:
    ingress = require_resource("ingress", INGRESS)
    required = {
        "/api/v1/abnamro/iso20022",
        "/api/v1/abnamro/account-information",
        "/iso20022-credentials",
    }
    for host in ("abn-amro.korenet.cloud", "abnamro.korenet.cloud"):
        paths = {
            path.get("path", "")
            for rule in ingress.get("spec", {}).get("rules", [])
            if rule.get("host") == host
            for path in rule.get("http", {}).get("paths", [])
        }
        missing = required.difference(paths)
        if missing:
            raise RuntimeError(
                f"ABN ingress host {host} is missing paths: {sorted(missing)}"
            )
    return sorted(required)


def rollout_status(deployment: str) -> subprocess.CompletedProcess[str]:
    return run(
        [
            "kubectl",
            "rollout",
            "status",
            f"deployment/{deployment}",
            "-n",
            NAMESPACE,
            f"--timeout={ROLLOUT_TIMEOUT}",
        ],
        timeout=360,
    )


def main() -> int:  # noqa: C901 - explicit linear gate and rollback path
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    repo_root = Path(os.environ.get("REPO_ROOT", os.getcwd())).resolve()
    manifest = repo_root / MANIFEST_PATH
    ingress_manifest = repo_root / INGRESS_MANIFEST_PATH

    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        emit("REJECTED", correlation_id, f"Invalid parameters JSON: {exc}")
        return 4
    if not isinstance(parameters, dict):
        emit("REJECTED", correlation_id, "parameters must be an object")
        return 4

    image = parameters.get("image")
    source_commit = parameters.get("sourceCommit")
    manifest_sha256 = parameters.get("manifestSha256")
    ingress_manifest_sha256 = parameters.get("ingressManifestSha256")
    execute = parameters.get("execute") is True
    intent = parameters.get("executionIntentObject")

    if not isinstance(image, str) or not IMAGE_RE.fullmatch(image):
        emit(
            "REJECTED",
            correlation_id,
            "image must be an immutable korenet-api ACR digest",
        )
        return 5
    if not isinstance(source_commit, str) or not COMMIT_RE.fullmatch(source_commit):
        emit("REJECTED", correlation_id, "sourceCommit must be a 40-character Git SHA")
        return 6
    if not isinstance(manifest_sha256, str) or not SHA256_RE.fullmatch(manifest_sha256):
        emit(
            "REJECTED",
            correlation_id,
            "manifestSha256 must be 64 lowercase hex characters",
        )
        return 7
    if not isinstance(ingress_manifest_sha256, str) or not SHA256_RE.fullmatch(
        ingress_manifest_sha256
    ):
        emit(
            "REJECTED",
            correlation_id,
            "ingressManifestSha256 must be 64 lowercase hex characters",
        )
        return 7
    if not isinstance(intent, dict):
        emit("REJECTED", correlation_id, "executionIntentObject is required")
        return 8
    if intent.get("runbookId") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "executionIntentObject.runbookId mismatch")
        return 9
    if intent.get("requestedAction") != REQUESTED_ACTION:
        emit(
            "REJECTED",
            correlation_id,
            f"executionIntentObject.requestedAction must be {REQUESTED_ACTION}",
        )
        return 10
    if not manifest.is_file():
        emit("REJECTED", correlation_id, f"Manifest is missing: {MANIFEST_PATH}")
        return 11
    actual_manifest_sha256 = sha256(manifest)
    if actual_manifest_sha256 != manifest_sha256:
        emit(
            "REJECTED",
            correlation_id,
            "Manifest hash mismatch",
            expectedManifestSha256=manifest_sha256,
            actualManifestSha256=actual_manifest_sha256,
        )
        return 12

    if not ingress_manifest.is_file():
        emit(
            "REJECTED",
            correlation_id,
            f"Ingress manifest is missing: {INGRESS_MANIFEST_PATH}",
        )
        return 11
    actual_ingress_sha256 = sha256(ingress_manifest)
    if actual_ingress_sha256 != ingress_manifest_sha256:
        emit(
            "REJECTED",
            correlation_id,
            "Ingress manifest hash mismatch",
            expectedIngressManifestSha256=ingress_manifest_sha256,
            actualIngressManifestSha256=actual_ingress_sha256,
        )
        return 12

    try:
        snapshots = [
            require_resource("deployment", API_DEPLOYMENT),
            require_resource("configmap", PAGE_CONFIGMAP),
            require_resource("deployment", PAGE_DEPLOYMENT),
            require_resource("service", PAGE_SERVICE),
            require_resource("ingress", INGRESS),
        ]
        previous_image = current_container_image(snapshots[0], API_CONTAINER)
    except Exception as exc:
        emit("REJECTED", correlation_id, f"Cannot capture rollback baseline: {exc}")
        return 13

    manifest_dry_run = run(
        [
            "kubectl",
            "apply",
            "--dry-run=server",
            "-f",
            str(manifest),
            "-f",
            str(ingress_manifest),
        ]
    )
    image_dry_run = run(
        [
            "kubectl",
            "set",
            "image",
            f"deployment/{API_DEPLOYMENT}",
            f"{API_CONTAINER}={image}",
            "-n",
            NAMESPACE,
            "--dry-run=server",
            "-o",
            "name",
        ]
    )
    if manifest_dry_run.returncode != 0 or image_dry_run.returncode != 0:
        emit(
            "REJECTED",
            correlation_id,
            "Kubernetes server-side dry-run failed",
            manifestError=detail(manifest_dry_run),
            imageError=detail(image_dry_run),
        )
        return 14

    plan = {
        "namespace": NAMESPACE,
        "apiDeployment": API_DEPLOYMENT,
        "apiContainer": API_CONTAINER,
        "previousImage": previous_image,
        "targetImage": image,
        "sourceCommit": source_commit,
        "manifest": MANIFEST_PATH.as_posix(),
        "manifestSha256": manifest_sha256,
        "ingressManifest": INGRESS_MANIFEST_PATH.as_posix(),
        "ingressManifestSha256": ingress_manifest_sha256,
        "canonicalIngress": INGRESS,
        "credentialPageDeployment": PAGE_DEPLOYMENT,
        "autoRollbackOnFailure": True,
    }
    if not execute:
        emit(
            "COMPLETED",
            correlation_id,
            "ABN AMRO Account Information rollout dry-run completed",
            mode="DRY_RUN",
            plan=plan,
        )
        return 0

    mutated = False
    try:
        mutated = True
        applied = run(
            ["kubectl", "apply", "-f", str(manifest), "-f", str(ingress_manifest)]
        )
        if applied.returncode != 0:
            raise RuntimeError(f"manifest apply failed: {detail(applied)}")

        image_changed = run(
            [
                "kubectl",
                "set",
                "image",
                f"deployment/{API_DEPLOYMENT}",
                f"{API_CONTAINER}={image}",
                "-n",
                NAMESPACE,
            ]
        )
        if image_changed.returncode != 0:
            raise RuntimeError(f"image update failed: {detail(image_changed)}")

        api_rollout = rollout_status(API_DEPLOYMENT)
        page_rollout = rollout_status(PAGE_DEPLOYMENT)
        if api_rollout.returncode != 0:
            raise RuntimeError(f"API rollout failed: {detail(api_rollout)}")
        if page_rollout.returncode != 0:
            raise RuntimeError(
                f"credential page rollout failed: {detail(page_rollout)}"
            )

        ingress_paths = verify_ingress_paths()
        direct_validation = verify_direct_service()
        public_validation = verify_public()
    except Exception as exc:  # noqa: BLE001 - all failures must restore baseline
        rollback: list[dict[str, object]] = []
        if mutated:
            rollback.extend(restore_resources(snapshots))
            api_restored = rollout_status(API_DEPLOYMENT)
            page_restored = rollout_status(PAGE_DEPLOYMENT)
            rollback.extend(
                [
                    {
                        "action": "verify-api-rollback",
                        "exitCode": api_restored.returncode,
                        "detail": detail(api_restored),
                    },
                    {
                        "action": "verify-page-rollback",
                        "exitCode": page_restored.returncode,
                        "detail": detail(page_restored),
                    },
                ]
            )
        emit(
            "FAILED",
            correlation_id,
            "ABN AMRO Account Information rollout failed; rollback attempted",
            mode="EXECUTE",
            error=str(exc),
            plan=plan,
            rollback=rollback,
        )
        return 15

    emit(
        "COMPLETED",
        correlation_id,
        "ABN AMRO Account Information rollout completed and verified",
        mode="EXECUTE",
        plan=plan,
        ingressPaths=ingress_paths,
        directValidation=direct_validation,
        publicValidation=public_validation,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
