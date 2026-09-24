#!/usr/bin/env python3
"""RB-GLOBALPIPELINES-ROLLOUT-001: immutable, health-gated AKS rollout."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

RUNBOOK_ID = "RB-GLOBALPIPELINES-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "korenet-copilot"
DEPLOYMENT = "globalpipelines"
SERVICE = "globalpipelines"
MANIFEST = Path("deploy/k8s/globalpipelines/deployment.yaml")
IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/korenet/globalpipelines@sha256:[a-f0-9]{64}$"
)
RESOURCES = (
    ("secretproviderclass", "globalpipelines-keyvault"),
    ("deployment", DEPLOYMENT),
    ("service", SERVICE),
)


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "globalpipelines.rollout",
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


def _failure_detail(result: subprocess.CompletedProcess[str]) -> str:
    if result.returncode == 0:
        return ""
    stderr = (result.stderr or result.stdout or "").strip()
    return f" stderr={stderr[-500:]}"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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


def sanitise_snapshot(document: str) -> str:
    """Strip server-managed fields so a snapshot is a valid `kubectl apply` source.

    `kubectl get -o json` includes resourceVersion/uid/status. Applying that dump
    verbatim writes those fields into last-applied-configuration, after which every
    later apply fails with `metadata.resourceVersion: Invalid value: 0x0`.
    """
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
                "-o",
                "json",
            ]
        )
        key = (resource_type, name)
        existed[key] = result.returncode == 0
        if result.returncode == 0:
            (directory / f"{resource_type}-{name}.json").write_text(
                sanitise_snapshot(result.stdout), encoding="utf-8"
            )
    return existed


def rollback(directory: Path, existed: dict[tuple[str, str], bool]) -> list[str]:
    outcomes: list[str] = []
    for resource_type, name in reversed(RESOURCES):
        key = (resource_type, name)
        if existed[key]:
            result = run(
                [
                    "kubectl",
                    "apply",
                    "-f",
                    str(directory / f"{resource_type}-{name}.json"),
                ]
            )
            outcomes.append(
                f"restore {resource_type}/{name}: {result.returncode}"
                f"{_failure_detail(result)}"
            )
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
            outcomes.append(
                f"delete {resource_type}/{name}: {result.returncode}"
                f"{_failure_detail(result)}"
            )
    return outcomes


def verify_ready() -> dict[str, Any]:
    proc = subprocess.Popen(
        [
            "kubectl",
            "port-forward",
            f"service/{SERVICE}",
            "18081:80",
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
            if proc.poll() is not None:
                stderr = proc.stderr.read() if proc.stderr else ""
                raise RuntimeError(f"port-forward exited: {stderr[-1000:]}")
            try:
                with urllib.request.urlopen(
                    "http://127.0.0.1:18081/readyz", timeout=3
                ) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                if response.status == 200 and payload.get("ready") is True:
                    return payload
                last_error = json.dumps(payload)
            except Exception as exc:
                last_error = str(exc)
            time.sleep(1)
        raise RuntimeError(f"/readyz did not become ready: {last_error}")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def render_manifest(text: str, image: str) -> tuple[str, list[str]]:
    tokens = (
        "korenetsacr.azurecr.io/korenet/globalpipelines@sha256:REPLACE_WITH_APPROVED_DIGEST",
        "GLOBALPIPELINES_IMAGE_PLACEHOLDER",
    )
    markers = ("REPLACE_WITH_APPROVED_DIGEST", "PLACEHOLDER", "${")
    try:
        documents = list(yaml.safe_load_all(text))
        targets = []
        deployment_count = 0
        for document in documents:
            if not isinstance(document, dict) or document.get("kind") != "Deployment":
                continue
            metadata = document.get("metadata", {})
            if (
                metadata.get("name") != DEPLOYMENT
                or metadata.get("namespace") != NAMESPACE
            ):
                continue
            deployment_count += 1
            containers = document["spec"]["template"]["spec"]["containers"]
            if not isinstance(containers, list):
                return text, ["INVALID_CONTAINERS"]
            targets.extend(
                container
                for container in containers
                if isinstance(container, dict) and container.get("name") == DEPLOYMENT
            )
    except (yaml.YAMLError, KeyError, TypeError, AttributeError):
        return text, ["INVALID_MANIFEST"]
    if deployment_count != 1 or len(targets) != 1:
        return text, ["GLOBALPIPELINES_CONTAINER_COUNT"]
    current_image = targets[0].get("image")
    if not isinstance(current_image, str) or not current_image:
        return text, ["INVALID_IMAGE"]
    residual = [marker for marker in markers if marker in current_image]
    if residual and current_image not in tokens:
        return text, residual
    targets[0]["image"] = image
    rendered = yaml.safe_dump_all(documents, sort_keys=False)
    return rendered, [marker for marker in markers if marker in rendered]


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
    manifest_hash = params.get("manifestSha256")
    execute = params.get("execute") is True
    if not isinstance(image, str) or not IMAGE_RE.fullmatch(image):
        emit(
            "REJECTED",
            correlation_id,
            "image must be the approved immutable ACR digest",
        )
        return 5
    repo_root = Path(os.environ.get("REPO_ROOT", Path.cwd()))
    manifest_path = repo_root / MANIFEST
    if not manifest_path.is_file():
        emit("REJECTED", correlation_id, f"Reviewed manifest missing: {MANIFEST}")
        return 6
    actual_hash = sha256(manifest_path)
    if not isinstance(manifest_hash, str) or manifest_hash != actual_hash:
        emit(
            "REJECTED",
            correlation_id,
            "Manifest SHA-256 mismatch",
            actualManifestSha256=actual_hash,
        )
        return 7

    rendered, residual = render_manifest(
        manifest_path.read_text(encoding="utf-8"), image
    )
    if residual:
        emit(
            "REJECTED",
            correlation_id,
            "Deployment image rendering failed",
            errors=residual,
        )
        return 8

    plan = {
        "namespace": NAMESPACE,
        "deployment": DEPLOYMENT,
        "service": SERVICE,
        "image": image,
        "manifestSha256": actual_hash,
    }
    if not execute:
        emit(
            "COMPLETED",
            correlation_id,
            "Rollout dry-run completed",
            mode="DRY_RUN",
            plan=plan,
        )
        return 0

    with tempfile.TemporaryDirectory(prefix="globalpipelines-rollout-") as tmp:
        directory = Path(tmp)
        manifest_file = directory / "rendered.yaml"
        manifest_file.write_text(rendered, encoding="utf-8")
        existed = snapshot_resources(directory)
        dry_run = run(
            [
                "kubectl",
                "apply",
                "--dry-run=server",
                "-f",
                str(manifest_file),
                "-o",
                "name",
            ]
        )
        if dry_run.returncode != 0:
            emit(
                "REJECTED",
                correlation_id,
                "Server-side dry-run failed",
                stderr=dry_run.stderr[-3000:],
            )
            return 9

        applied = run(["kubectl", "apply", "-f", str(manifest_file)])
        if applied.returncode == 0:
            rolled = run(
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
        else:
            rolled = applied
        try:
            if rolled.returncode != 0:
                raise RuntimeError((rolled.stderr or rolled.stdout)[-3000:])
            readiness = verify_ready()
        except Exception as exc:
            rollback_outcomes = rollback(directory, existed)
            emit(
                "FAILED",
                correlation_id,
                "Rollout failed; prior resources restored",
                error=str(exc),
                rollback=rollback_outcomes,
            )
            return 10

    emit(
        "COMPLETED",
        correlation_id,
        "GlobalPipelines rollout completed",
        mode="EXECUTE",
        plan=plan,
        readiness=readiness,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
