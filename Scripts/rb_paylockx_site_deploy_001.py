#!/usr/bin/env python3
"""Governed PayLockX site deploy: workload, canonical ingress, and validation.

Gives paylockx.korenet.cloud a real backend. Additive until the ingress step,
which is the first customer-visible moment; any failure after that deletes the
ingress, then the Service, then the Deployment, restoring the pre-execution
state exactly (no ingress existed before).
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

RUNBOOK_ID = "RB-PAYLOCKX-SITE-DEPLOY-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "DEPLOY_PAYLOCKX_SITE"
NAMESPACE = "default"
WORKLOAD = "paylockx-frontend"
CONTAINER = "paylockx-frontend"
INGRESS = "korenet-paylockx"
TLS_SECRET = "wildcardcloudcert-fullchain"
HOST = "paylockx.korenet.cloud"
SERVICE_PORT = 80
CONTAINER_PORT = 8080
REPLICAS = 2
IMAGE_PATTERN = re.compile(
    r"^korenetsacr\.azurecr\.io/korenet/paylockx-frontend@sha256:[a-f0-9]{64}$"
)

# The extra-"s" host and the monitor are different services; this runbook must
# leave them byte-identical.
PROTECTED_INGRESSES = (
    ("korenet", "korenet-akskoreneet-paylocksx"),
    ("default", "korenet-paylocksx"),
    ("korenet", "korenet-akskoreneet-paylockx-monitor"),
)


class RunbookError(RuntimeError):
    """Fail-closed PayLockX deploy error."""


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "paylockx.site.deploy",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "paylockx-site-deploy-runbook",
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "runbookId": RUNBOOK_ID,
                "severity": severity,
                "movesMoney": False,
                "setsCustomerVisible": True,
                "message": message,
                **data,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def load_parameters() -> dict[str, Any]:
    try:
        value = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is invalid JSON") from error
    if not isinstance(value, dict):
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS must be an object")
    return value


def validate_parameters(parameters: dict[str, Any]) -> None:
    image = parameters.get("image")
    if not isinstance(image, str) or not IMAGE_PATTERN.fullmatch(image):
        raise RunbookError(
            "image must be an immutable korenet/paylockx-frontend ACR digest"
        )
    operator = parameters.get("operatorIdentity")
    reason = parameters.get("reason")
    if not isinstance(operator, str) or not (3 <= len(operator.strip()) <= 160):
        raise RunbookError("operatorIdentity must be 3-160 characters")
    if not isinstance(reason, str) or not (10 <= len(reason.strip()) <= 500):
        raise RunbookError("reason must be 10-500 characters")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise RunbookError("executionIntentObject is required")
    if intent.get("runbookId") != RUNBOOK_ID:
        raise RunbookError("executionIntentObject.runbookId mismatch")
    if intent.get("requestedAction") != REQUESTED_ACTION:
        raise RunbookError(
            f"executionIntentObject.requestedAction must be {REQUESTED_ACTION}"
        )
    if intent.get("verificationOnly") is not False:
        raise RunbookError("executionIntentObject.verificationOnly must be false")


def kubectl(
    args: list[str], *, stdin: str | None = None, timeout: int = 180
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["kubectl", *args],
        input=stdin,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def kube_json(namespace: str, kind: str, name: str) -> dict[str, Any] | None:
    result = kubectl(["-n", namespace, "get", kind, name, "-o", "json"])
    if result.returncode != 0:
        combined = (result.stderr or result.stdout).lower()
        if "notfound" in combined.replace(" ", ""):
            return None
        raise RunbookError(
            f"Failed to read {namespace}/{kind}/{name}: "
            f"{(result.stderr or result.stdout)[-1000:]}"
        )
    try:
        document = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError(
            f"{namespace}/{kind}/{name} returned malformed JSON"
        ) from error
    if not isinstance(document, dict):
        raise RunbookError(f"{namespace}/{kind}/{name} was not an object")
    return document


def apply_document(document: dict[str, Any]) -> None:
    result = kubectl(
        ["-n", NAMESPACE, "apply", "-f", "-"],
        stdin=json.dumps(document, separators=(",", ":")),
    )
    if result.returncode != 0:
        kind = document.get("kind", "resource")
        raise RunbookError(f"Failed to apply {kind}: {result.stderr[-1000:]}")


def delete_resource(kind: str, name: str) -> None:
    result = kubectl(["-n", NAMESPACE, "delete", kind, name, "--ignore-not-found"])
    if result.returncode != 0:
        raise RunbookError(f"Failed to delete {kind}/{name}: {result.stderr[-1000:]}")


def selector_labels() -> dict[str, str]:
    return {"app.kubernetes.io/name": WORKLOAD, "app.kubernetes.io/instance": WORKLOAD}


def deployment_document(image: str) -> dict[str, Any]:
    labels = selector_labels()
    return {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {"name": WORKLOAD, "namespace": NAMESPACE, "labels": labels},
        "spec": {
            "replicas": REPLICAS,
            "selector": {"matchLabels": labels},
            "template": {
                "metadata": {"labels": labels},
                "spec": {
                    "securityContext": {
                        "runAsNonRoot": True,
                        "runAsUser": 101,
                        "seccompProfile": {"type": "RuntimeDefault"},
                    },
                    "containers": [
                        {
                            "name": CONTAINER,
                            "image": image,
                            "imagePullPolicy": "IfNotPresent",
                            "ports": [{"containerPort": CONTAINER_PORT}],
                            "securityContext": {
                                "allowPrivilegeEscalation": False,
                                "readOnlyRootFilesystem": True,
                                "capabilities": {"drop": ["ALL"]},
                            },
                            "resources": {
                                "requests": {"cpu": "25m", "memory": "64Mi"},
                                "limits": {"cpu": "250m", "memory": "256Mi"},
                            },
                            # Probes hit the SPA itself, not the ingress.
                            "readinessProbe": {
                                "httpGet": {"path": "/health", "port": CONTAINER_PORT},
                                "initialDelaySeconds": 3,
                                "periodSeconds": 10,
                            },
                            "livenessProbe": {
                                "httpGet": {"path": "/health", "port": CONTAINER_PORT},
                                "initialDelaySeconds": 10,
                                "periodSeconds": 20,
                            },
                            # nginx writes only under /tmp so the rootfs stays read-only.
                            "volumeMounts": [{"name": "tmp", "mountPath": "/tmp"}],
                        }
                    ],
                    "volumes": [{"name": "tmp", "emptyDir": {}}],
                },
            },
        },
    }


def service_document() -> dict[str, Any]:
    labels = selector_labels()
    return {
        "apiVersion": "v1",
        "kind": "Service",
        "metadata": {"name": WORKLOAD, "namespace": NAMESPACE, "labels": labels},
        "spec": {
            "type": "ClusterIP",
            "selector": labels,
            "ports": [
                {
                    "name": "http",
                    "port": SERVICE_PORT,
                    "targetPort": CONTAINER_PORT,
                    "protocol": "TCP",
                }
            ],
        },
    }


def ingress_document() -> dict[str, Any]:
    return {
        "apiVersion": "networking.k8s.io/v1",
        "kind": "Ingress",
        "metadata": {
            "name": INGRESS,
            "namespace": NAMESPACE,
            "annotations": {
                "nginx.ingress.kubernetes.io/ssl-redirect": "true",
                "nginx.ingress.kubernetes.io/force-ssl-redirect": "true",
            },
        },
        "spec": {
            "ingressClassName": "nginx",
            "tls": [{"hosts": [HOST], "secretName": TLS_SECRET}],
            "rules": [
                {
                    "host": HOST,
                    "http": {
                        "paths": [
                            {
                                "path": "/",
                                "pathType": "Prefix",
                                "backend": {
                                    "service": {
                                        "name": WORKLOAD,
                                        "port": {"number": SERVICE_PORT},
                                    }
                                },
                            }
                        ]
                    },
                }
            ],
        },
    }


def verify_image_present(image: str) -> None:
    digest = image.split("@", 1)[1]
    result = subprocess.run(
        [
            "az",
            "acr",
            "manifest",
            "show-metadata",
            "-r",
            "korenetsacr",
            "-n",
            f"korenet/paylockx-frontend@{digest}",
            "--query",
            "digest",
            "-o",
            "tsv",
            "--only-show-errors",
        ],
        text=True,
        capture_output=True,
        timeout=120,
        check=False,
    )
    if result.returncode != 0 or result.stdout.strip() != digest:
        raise RunbookError(f"Image digest {digest} is not present in korenetsacr")


def wait_rollout() -> None:
    rollout = kubectl(
        [
            "-n",
            NAMESPACE,
            "rollout",
            "status",
            f"deployment/{WORKLOAD}",
            "--timeout=300s",
        ],
        timeout=330,
    )
    if rollout.returncode != 0:
        raise RunbookError(f"PayLockX rollout failed: {rollout.stderr[-1000:]}")


def endpoint_addresses() -> int:
    document = kube_json(NAMESPACE, "endpoints", WORKLOAD)
    if document is None:
        return 0
    return sum(
        len(subset.get("addresses", []) or [])
        for subset in document.get("subsets", []) or []
    )


def wait_endpoints(attempts: int = 12, delay_seconds: float = 5.0) -> int:
    for attempt in range(1, attempts + 1):
        count = endpoint_addresses()
        if count > 0:
            return count
        if attempt == attempts:
            break
        time.sleep(delay_seconds)
    raise RunbookError("PayLockX Service has no ready endpoints")


def protected_snapshots() -> dict[str, Any]:
    snapshots: dict[str, Any] = {}
    for namespace, name in PROTECTED_INGRESSES:
        document = kube_json(namespace, "ingress", name)
        snapshots[f"{namespace}/{name}"] = (
            None if document is None else document.get("spec")
        )
    return snapshots


def http_probe(path: str) -> tuple[int, str]:
    request = urllib.request.Request(f"https://{HOST}{path}", method="GET")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")


def verify_public() -> dict[str, Any]:
    root_status, root_body = http_probe("/")
    if root_status != 200:
        raise RunbookError(f"PayLockX / returned HTTP {root_status}")
    if '"service":"KoreNet.API"' in root_body:
        raise RunbookError("PayLockX / is still served by the default backend")
    health_status, health_body = http_probe("/health")
    if health_status != 200:
        raise RunbookError(f"PayLockX /health returned HTTP {health_status}")
    return {
        "rootStatus": root_status,
        "healthStatus": health_status,
        "healthBody": health_body[:200],
    }


def verify_public_with_retry(
    attempts: int = 6, delay_seconds: float = 5.0
) -> dict[str, Any]:
    """Allow nginx to admit the new ingress before asserting the host serves it."""
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            return verify_public()
        except (RunbookError, TimeoutError, urllib.error.URLError) as error:
            last_error = error
            if attempt == attempts:
                break
            emit(
                "MEDIUM",
                "PayLockX public validation pending ingress admission",
                attempt=attempt,
                attempts=attempts,
                error=f"{type(error).__name__}: {error}",
            )
            time.sleep(delay_seconds)
    assert last_error is not None
    raise last_error


def verify_exclusive_owner() -> list[str]:
    # Compact snapshot: a cluster-wide `-o json` ingress dump blocks the event
    # loop long enough for the executor liveness probe to fail mid-execution.
    result = kubectl(
        [
            "get",
            "ingress",
            "-A",
            "-o",
            "custom-columns=NS:.metadata.namespace,NAME:.metadata.name,HOSTS:.spec.rules[*].host",
            "--no-headers",
        ]
    )
    if result.returncode != 0:
        raise RunbookError("Failed to list ingress ownership")
    owners = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        row = line.split()
        if len(row) != 3:
            continue
        namespace, name, hosts = row
        if HOST in hosts.split(","):
            owners.append(f"{namespace}/{name}")
    owners.sort()
    expected = [f"{NAMESPACE}/{INGRESS}"]
    if owners != expected:
        raise RunbookError(f"PayLockX ingress ownership is not exclusive: {owners}")
    return owners


def execute(parameters: dict[str, Any]) -> int:
    validate_parameters(parameters)
    image = parameters["image"]
    verify_image_present(image)
    protected_before = protected_snapshots()
    existing_ingress = kube_json(NAMESPACE, "ingress", INGRESS)

    if parameters.get("execute") is not True:
        emit(
            "LOW",
            "PayLockX site deploy dry-run completed",
            mode="DRY_RUN",
            operatorIdentity=parameters["operatorIdentity"],
            reason=parameters["reason"],
            requestedImage=image,
            ingressExists=existing_ingress is not None,
            protectedIngresses=sorted(protected_before),
        )
        return 0

    deployment_created = False
    service_created = False
    ingress_created = False
    try:
        apply_document(deployment_document(image))
        deployment_created = True
        apply_document(service_document())
        service_created = True
        wait_rollout()
        endpoints = wait_endpoints()

        # First customer-visible step: until now paylockx stayed on the default backend.
        apply_document(ingress_document())
        ingress_created = True
        owners = verify_exclusive_owner()
        validation = verify_public_with_retry()

        if protected_snapshots() != protected_before:
            raise RunbookError("A protected paylocksx/monitor ingress was modified")
    except Exception as error:
        rollback_errors: list[str] = []
        for kind, name, created in (
            ("ingress", INGRESS, ingress_created),
            ("service", WORKLOAD, service_created),
            ("deployment", WORKLOAD, deployment_created),
        ):
            if not created:
                continue
            try:
                delete_resource(kind, name)
            except Exception as rollback_error:  # noqa: BLE001
                rollback_errors.append(str(rollback_error))
        raise RunbookError(
            "PayLockX site deploy failed; "
            f"cause={type(error).__name__}: {error}; "
            f"rollback errors={rollback_errors}"
        ) from error

    emit(
        "HIGH",
        "PayLockX site deploy completed",
        mode="EXECUTE",
        operatorIdentity=parameters["operatorIdentity"],
        reason=parameters["reason"],
        image=image,
        endpointCount=endpoints,
        ingressOwners=owners,
        validationResult=validation,
    )
    return 0


def main() -> int:
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID mismatch")
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")
    return execute(load_parameters())


if __name__ == "__main__":
    raise SystemExit(main())
