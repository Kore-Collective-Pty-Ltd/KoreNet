#!/usr/bin/env python3
"""RB-KOREVAULTS-ROLLOUT-001: immutable, rollback-safe KoreVaults rollout."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

RUNBOOK_ID = "RB-KOREVAULTS-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "korenet-copilot"
DEPLOYMENT = "mcp-korevaults"
SERVICE = "mcp-korevaults"
CERTIFICATE = "mcp-korevaults-client"
INGRESS = "mcp-korevaults"
INGRESS_HOST = "mcp-korevaults.korenet.cloud"
FIELD_MANAGER = "korevaults-rollout"
IMAGE_RE = re.compile(r"^korenetsacr\.azurecr\.io/mcp/korevaults@sha256:[a-f0-9]{64}$")
MANIFESTS = {
    "certificateSha256": Path("deploy/k8s/mcp-korevaults/certificate.yaml"),
    "deploymentSha256": Path("deploy/k8s/mcp-korevaults/deployment.yaml"),
    "serviceSha256": Path("deploy/k8s/mcp-korevaults/service.yaml"),
    "ingressSha256": Path("deploy/k8s/mcp-korevaults/ingress.yaml"),
}
RESOURCES = (
    ("certificate", CERTIFICATE),
    ("deployment", DEPLOYMENT),
    ("poddisruptionbudget", DEPLOYMENT),
    ("service", SERVICE),
    ("ingress", INGRESS),
)
_SERVER_MANAGED_METADATA = (
    "resourceVersion",
    "uid",
    "creationTimestamp",
    "generation",
    "managedFields",
    "selfLink",
)
_SERVER_MANAGED_ANNOTATIONS = (
    "kubectl.kubernetes.io/last-applied-configuration",
    "deployment.kubernetes.io/revision",
)


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "korevaults.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                **extra,
            },
            indent=2,
        )
    )


def run(args: list[str], timeout: int = 600) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def failure_detail(result: subprocess.CompletedProcess[str]) -> str:
    detail = (result.stderr or result.stdout or "").strip()
    return detail[-3000:]


def sanitise_snapshot(document: str) -> str:
    obj: dict[str, Any] = json.loads(document)
    obj.pop("status", None)
    metadata = obj.get("metadata")
    if isinstance(metadata, dict):
        for field in _SERVER_MANAGED_METADATA:
            metadata.pop(field, None)
        annotations = metadata.get("annotations")
        if isinstance(annotations, dict):
            for key in _SERVER_MANAGED_ANNOTATIONS:
                annotations.pop(key, None)
            if not annotations:
                metadata.pop("annotations", None)
    return json.dumps(obj, indent=2)


def snapshot_resources(directory: Path) -> dict[tuple[str, str], bool]:
    existed: dict[tuple[str, str], bool] = {}
    for resource_type, name in RESOURCES:
        result = run(
            [
                "kubectl",
                "get",
                resource_type,
                name,
                "-n",
                NAMESPACE,
                "--ignore-not-found=true",
                "-o",
                "json",
            ]
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"Snapshot query failed for {resource_type}/{name}: "
                f"{failure_detail(result)}"
            )
        key = (resource_type, name)
        existed[key] = bool(result.stdout.strip())
        if existed[key]:
            (directory / f"{resource_type}-{name}.json").write_text(
                sanitise_snapshot(result.stdout), encoding="utf-8"
            )
    return existed


def rollback(
    directory: Path, existed: dict[tuple[str, str], bool]
) -> tuple[list[str], bool]:
    outcomes: list[str] = []
    succeeded = True
    for resource_type, name in reversed(RESOURCES):
        snapshot = directory / f"{resource_type}-{name}.json"
        if existed[(resource_type, name)]:
            result = run(
                [
                    "kubectl",
                    "apply",
                    "--server-side",
                    "--force-conflicts",
                    f"--field-manager={FIELD_MANAGER}-rollback",
                    "-f",
                    str(snapshot),
                ]
            )
            action = "restore"
        else:
            result = run(
                [
                    "kubectl",
                    "delete",
                    resource_type,
                    name,
                    "-n",
                    NAMESPACE,
                    "--ignore-not-found=true",
                ]
            )
            action = "delete"
        outcomes.append(
            f"{action} {resource_type}/{name}: {result.returncode}"
            + (f" {failure_detail(result)}" if result.returncode else "")
        )
        succeeded = succeeded and result.returncode == 0
    if succeeded and existed[("deployment", DEPLOYMENT)]:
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
        outcomes.append(f"verify deployment rollout: {rollout.returncode}")
        succeeded = rollout.returncode == 0
    for resource_type, name in RESOURCES:
        expected_present = existed[(resource_type, name)]
        result = run(
            [
                "kubectl",
                "get",
                resource_type,
                name,
                "-n",
                NAMESPACE,
                "--ignore-not-found=true",
                "-o",
                "json" if expected_present else "name",
            ]
        )
        present = bool(result.stdout.strip())
        verified = result.returncode == 0 and present is expected_present
        if verified and expected_present:
            snapshot = directory / f"{resource_type}-{name}.json"
            try:
                expected_document = json.loads(snapshot.read_text(encoding="utf-8"))
                live_document = json.loads(sanitise_snapshot(result.stdout))
                verified = live_document == expected_document
            except (json.JSONDecodeError, OSError, TypeError, ValueError):
                verified = False
        outcomes.append(
            f"verify {resource_type}/{name} spec: {'ok' if verified else 'failed'}"
        )
        succeeded = succeeded and verified
    return outcomes, succeeded


def render_deployment(path: Path, image: str) -> str:
    documents = [
        document
        for document in yaml.safe_load_all(path.read_text(encoding="utf-8"))
        if document
    ]
    deployment = next(
        document for document in documents if document.get("kind") == "Deployment"
    )
    if deployment.get("spec", {}).get("replicas") != 2:
        raise ValueError(
            "Reviewed KoreVaults deployment must preserve exactly two replicas"
        )
    containers = deployment["spec"]["template"]["spec"]["containers"]
    container = next(item for item in containers if item.get("name") == DEPLOYMENT)
    container["image"] = image
    rendered = yaml.safe_dump_all(documents, sort_keys=False)
    if "${" in rendered or "REPLACE_WITH" in rendered:
        raise ValueError("Unresolved deployment placeholders remain")
    return rendered


def verify_certificate() -> dict[str, Any]:
    result = run(
        ["kubectl", "get", "certificate", CERTIFICATE, "-n", NAMESPACE, "-o", "json"]
    )
    if result.returncode != 0:
        raise RuntimeError(f"Certificate query failed: {failure_detail(result)}")
    certificate = json.loads(result.stdout)
    ready = next(
        (
            condition
            for condition in certificate.get("status", {}).get("conditions", [])
            if condition.get("type") == "Ready"
        ),
        None,
    )
    if not isinstance(ready, dict) or ready.get("status") != "True":
        raise RuntimeError("KoreVaults client Certificate is not Ready")
    return {"name": CERTIFICATE, "ready": True}


def verify_deployment(expected_image: str) -> dict[str, Any]:
    result = run(
        ["kubectl", "get", "deployment", DEPLOYMENT, "-n", NAMESPACE, "-o", "json"]
    )
    if result.returncode != 0:
        raise RuntimeError(f"Deployment query failed: {failure_detail(result)}")
    deployment = json.loads(result.stdout)
    desired = deployment.get("spec", {}).get("replicas")
    containers = (
        deployment.get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("containers", [])
    )
    live_container = next(
        (container for container in containers if container.get("name") == DEPLOYMENT),
        None,
    )
    if (
        not isinstance(live_container, dict)
        or live_container.get("image") != expected_image
    ):
        raise RuntimeError(
            "KoreVaults deployment image does not match the approved digest"
        )
    status = deployment.get("status", {})
    if desired != 2 or any(
        status.get(field) != 2
        for field in ("readyReplicas", "availableReplicas", "updatedReplicas")
    ):
        raise RuntimeError("KoreVaults deployment did not reach two ready replicas")
    return {"desiredReplicas": desired, "readyReplicas": status["readyReplicas"]}


def verify_endpoints(timeout_seconds: int = 30) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    last_detail = "no ready endpoints observed"
    while time.monotonic() < deadline:
        result = run(
            ["kubectl", "get", "endpoints", SERVICE, "-n", NAMESPACE, "-o", "json"]
        )
        if result.returncode == 0:
            endpoint = json.loads(result.stdout)
            addresses = [
                address
                for subset in endpoint.get("subsets", [])
                for address in subset.get("addresses", [])
                if address.get("ip")
            ]
            if len(addresses) >= 2:
                return {"service": SERVICE, "readyAddresses": len(addresses)}
            last_detail = f"observed {len(addresses)} ready endpoint(s)"
        else:
            last_detail = failure_detail(result)
        time.sleep(1)
    raise RuntimeError(
        f"KoreVaults Service did not expose two ready endpoints: {last_detail}"
    )


def verify_ingress() -> dict[str, Any]:
    result = run(["kubectl", "get", "ingress", INGRESS, "-n", NAMESPACE, "-o", "json"])
    if result.returncode != 0:
        raise RuntimeError(f"Ingress query failed: {failure_detail(result)}")
    ingress = json.loads(result.stdout)
    hosts = [rule.get("host") for rule in ingress.get("spec", {}).get("rules", [])]
    if hosts != [INGRESS_HOST]:
        raise RuntimeError("KoreVaults Ingress host does not match the reviewed host")
    return {"name": INGRESS, "host": INGRESS_HOST}


def verify_readyz() -> dict[str, Any]:
    process = subprocess.Popen(
        [
            "kubectl",
            "port-forward",
            f"service/{SERVICE}",
            "18082:8080",
            "-n",
            NAMESPACE,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 30
        last_error = ""
        while time.monotonic() < deadline:
            if process.poll() is not None:
                stderr = process.stderr.read() if process.stderr else ""
                raise RuntimeError(f"port-forward exited: {stderr[-1000:]}")
            try:
                with urllib.request.urlopen(
                    "http://127.0.0.1:18082/readyz", timeout=3
                ) as response:
                    body = response.read().decode("utf-8")
                    payload = json.loads(body)
                if (
                    response.status == 200
                    and payload.get("status") == "ready"
                    and payload.get("security", {}).get("ready") is True
                ):
                    return payload
                last_error = body
            except Exception as error:
                last_error = str(error)
            time.sleep(1)
        raise RuntimeError(f"KoreVaults /readyz did not become ready: {last_error}")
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
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        emit("REJECTED", correlation_id, f"Invalid parameters JSON: {error}")
        return 4

    image = parameters.get("image")
    if not isinstance(image, str) or not IMAGE_RE.fullmatch(image):
        emit(
            "REJECTED",
            correlation_id,
            "image must be the immutable KoreVaults ACR digest",
        )
        return 5
    intent = parameters.get("executionIntentObject")
    if (
        not isinstance(intent, dict)
        or intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != "ROLLOUT_KOREVAULTS_MCP_IMMUTABLE_DIGEST"
        or intent.get("movesMoney") is not False
    ):
        emit(
            "REJECTED",
            correlation_id,
            "executionIntentObject does not match the KoreVaults rollout contract",
        )
        return 6

    repo_root = Path(os.environ.get("REPO_ROOT", Path.cwd()))
    actual_hashes: dict[str, str] = {}
    for parameter, relative_path in MANIFESTS.items():
        manifest = repo_root / relative_path
        if not manifest.is_file():
            emit(
                "REJECTED",
                correlation_id,
                f"Reviewed manifest missing: {relative_path}",
            )
            return 7
        actual_hashes[parameter] = sha256(manifest)
        if parameters.get(parameter) != actual_hashes[parameter]:
            emit(
                "REJECTED",
                correlation_id,
                f"Manifest SHA-256 mismatch: {relative_path}",
                actualManifestSha256=actual_hashes[parameter],
            )
            return 8

    try:
        rendered_deployment = render_deployment(
            repo_root / MANIFESTS["deploymentSha256"], image
        )
    except (KeyError, StopIteration, TypeError, ValueError, yaml.YAMLError) as error:
        emit(
            "REJECTED", correlation_id, f"Reviewed deployment rendering failed: {error}"
        )
        return 9

    plan = {
        "namespace": NAMESPACE,
        "deployment": DEPLOYMENT,
        "service": SERVICE,
        "image": image,
        "replicas": 2,
        "ingressHost": INGRESS_HOST,
        "manifestSha256": actual_hashes,
    }
    with tempfile.TemporaryDirectory(prefix="korevaults-rollout-") as temp:
        directory = Path(temp)
        rendered_paths: list[Path] = []
        for parameter, relative_path in MANIFESTS.items():
            destination = directory / relative_path.name
            if parameter == "deploymentSha256":
                destination.write_text(rendered_deployment, encoding="utf-8")
            else:
                destination.write_bytes((repo_root / relative_path).read_bytes())
            rendered_paths.append(destination)
        apply_args = [
            "kubectl",
            "apply",
            "--server-side",
            "--force-conflicts",
            f"--field-manager={FIELD_MANAGER}",
        ]
        for rendered_path in rendered_paths:
            apply_args.extend(["-f", str(rendered_path)])
        dry_run = run([*apply_args, "--dry-run=server", "-o", "name"])
        if dry_run.returncode != 0:
            emit(
                "REJECTED",
                correlation_id,
                "Server-side dry-run failed",
                stderr=failure_detail(dry_run),
            )
            return 10
        if parameters.get("execute") is not True:
            emit(
                "COMPLETED",
                correlation_id,
                "Server-validated rollout dry-run completed",
                mode="DRY_RUN",
                plan=plan,
            )
            return 0
        existed = snapshot_resources(directory)
        try:
            applied = run(apply_args)
            if applied.returncode != 0:
                raise RuntimeError(failure_detail(applied))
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
                raise RuntimeError(failure_detail(rollout))
            verification = {
                "certificate": verify_certificate(),
                "deployment": verify_deployment(image),
                "endpoints": verify_endpoints(),
                "ingress": verify_ingress(),
                "readyz": verify_readyz(),
            }
        except Exception as error:
            outcomes, rollback_succeeded = rollback(directory, existed)
            emit(
                "FAILED" if rollback_succeeded else "ROLLBACK_FAILED",
                correlation_id,
                (
                    "Rollout failed; prior resource state restored"
                    if rollback_succeeded
                    else "Rollout failed and rollback verification failed"
                ),
                error=str(error),
                rollback=outcomes,
            )
            return 11 if rollback_succeeded else 12

    emit(
        "COMPLETED",
        correlation_id,
        "KoreVaults rollout completed",
        mode="EXECUTE",
        plan=plan,
        verification=verification,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
