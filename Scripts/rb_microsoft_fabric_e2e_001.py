#!/usr/bin/env python3
"""Governed Microsoft Fabric identity, authorization, and application rollout."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-MICROSOFT-FABRIC-E2E-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
RESOURCE_GROUP = "korenetprod"
WORKSPACE_ID = "f57e12c3-9665-42da-8de8-e3b19bf3dd35"
CAPACITY_ID = "b580ed50-b31f-4401-8ab6-a14510f65b4c"
LAKEHOUSE_ID = "751692aa-538d-4d4d-83da-84c00e47f016"
SQL_ENDPOINT_ID = "a7bccf30-9293-4fd4-a21f-346dbf1a1d97"
NAMESPACE = "default"
DEPLOYMENT = "microsoftfabric-integration"
SERVICE = "microsoftfabric-integration"
SERVICE_ACCOUNT = "microsoftfabric-integration-sa"
CONTAINER = "microsoftfabric-integration"
BICEP_PARAMETERS = Path("infra/microsoft-fabric-integration/main.bicepparam")
MANIFEST = Path("MicrosoftFabric.Integration.Module/k8s.yaml")
IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/(?:korenet/)?microsoftfabric-integration@sha256:[a-f0-9]{64}$"
)


class RunbookError(RuntimeError):
    pass


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "microsoftfabric.e2e.rollout",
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
        ),
        flush=True,
    )


def run(command: list[str], timeout: int = 600) -> subprocess.CompletedProcess[str]:
    executable = command[0]
    if executable == "az":
        executable = shutil.which("az") or shutil.which("az.cmd") or "az"
    return subprocess.run(
        [executable, *command[1:]],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def require(result: subprocess.CompletedProcess[str], operation: str) -> str:
    if result.returncode != 0:
        raise RunbookError(
            f"{operation} failed: {(result.stderr or result.stdout)[-2000:]}"
        )
    return result.stdout


def manifest_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for relative in sorted(
        (
            BICEP_PARAMETERS,
            Path("infra/microsoft-fabric-integration/main.bicep"),
            MANIFEST,
        ),
        key=str,
    ):
        path = root / relative
        if not path.is_file():
            raise RunbookError(f"Required artifact missing: {relative}")
        digest.update(str(relative).replace("\\", "/").encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def fabric_request(method: str, path: str, body: dict[str, Any] | None = None) -> Any:
    command = [
        "az",
        "rest",
        "--method",
        method,
        "--resource",
        "https://api.fabric.microsoft.com",
        "--url",
        f"https://api.fabric.microsoft.com/v1/{path.lstrip('/')}",
        "--only-show-errors",
        "-o",
        "json",
    ]
    if body is not None:
        command.extend(
            ["--headers", "Content-Type=application/json", "--body", json.dumps(body)]
        )
    output = require(run(command, 180), f"Fabric {method} {path}")
    return json.loads(output) if output.strip() else None


def role_assignment(principal_id: str) -> dict[str, Any] | None:
    assignments = fabric_request(
        "GET", f"workspaces/{WORKSPACE_ID}/roleAssignments"
    ).get("value", [])
    return next(
        (
            item
            for item in assignments
            if item.get("principal", {}).get("id") == principal_id
        ),
        None,
    )


def snapshot_resource(kind: str, name: str, target: Path) -> bool:
    result = run(["kubectl", "get", kind, name, "-n", NAMESPACE, "-o", "json"])
    if result.returncode != 0:
        return False
    document = json.loads(result.stdout)
    document.pop("status", None)
    metadata = document.get("metadata", {})
    for key in (
        "resourceVersion",
        "uid",
        "creationTimestamp",
        "generation",
        "managedFields",
    ):
        metadata.pop(key, None)
    target.write_text(json.dumps(document), encoding="utf-8")
    return True


def verify_application() -> dict[str, Any]:
    process = subprocess.Popen(
        [
            "kubectl",
            "port-forward",
            f"service/{SERVICE}",
            "18085:8080",
            "-n",
            NAMESPACE,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 90
        last_error = ""
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(
                    "http://127.0.0.1:18085/health/ready", timeout=5
                ) as response:
                    health = json.loads(response.read())
                if (
                    response.status == 200
                    and health.get("isHealthy") is True
                    and health.get("workspaceId") == WORKSPACE_ID
                    and health.get("capacityId") == CAPACITY_ID
                    and health.get("capacityState") == "Active"
                    and health.get("itemCount", 0) >= 2
                ):
                    return health
                last_error = json.dumps(health)
            except Exception as error:
                last_error = str(error)
            time.sleep(2)
        raise RunbookError(
            f"Fabric application health verification failed: {last_error}"
        )
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    try:
        if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise RunbookError("Runbook ID mismatch")
        if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
            raise RunbookError("Confirmation phrase mismatch")
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
        root = Path(os.getenv("REPO_ROOT", Path.cwd()))
        image = parameters.get("image")
        if not isinstance(image, str) or not IMAGE_RE.fullmatch(image):
            raise RunbookError(
                "image must be an immutable Microsoft Fabric integration digest"
            )
        expected_hash = manifest_hash(root)
        if parameters.get("manifestSha256") != expected_hash:
            raise RunbookError(f"Manifest SHA-256 mismatch; expected {expected_hash}")
        intent = parameters.get("executionIntentObject")
        if (
            not isinstance(intent, dict)
            or intent.get("runbookId") != RUNBOOK_ID
            or intent.get("movesMoney") is not False
        ):
            raise RunbookError(
                "Matching non-financial executionIntentObject is required"
            )

        plan = {
            "workspaceId": WORKSPACE_ID,
            "capacityId": CAPACITY_ID,
            "image": image,
            "workspaceRole": "Viewer",
        }
        if parameters.get("execute") is not True:
            emit(
                "COMPLETED",
                correlation_id,
                "Microsoft Fabric E2E dry-run completed",
                mode="DRY_RUN",
                plan=plan,
            )
            return 0

        what_if = run(
            [
                "az",
                "deployment",
                "group",
                "what-if",
                "--resource-group",
                RESOURCE_GROUP,
                "--parameters",
                str(root / BICEP_PARAMETERS),
                "--only-show-errors",
            ],
            600,
        )
        require(what_if, "Bicep what-if")
        deployment = json.loads(
            require(
                run(
                    [
                        "az",
                        "deployment",
                        "group",
                        "create",
                        "--resource-group",
                        RESOURCE_GROUP,
                        "--parameters",
                        str(root / BICEP_PARAMETERS),
                        "--query",
                        "properties.outputs",
                        "-o",
                        "json",
                        "--only-show-errors",
                    ],
                    900,
                ),
                "Bicep deployment",
            )
        )
        client_id = deployment["clientId"]["value"]
        principal_id = deployment["principalId"]["value"]

        existing_assignment = role_assignment(principal_id)
        assignment_added = existing_assignment is None
        if assignment_added:
            fabric_request(
                "POST",
                f"workspaces/{WORKSPACE_ID}/roleAssignments",
                {
                    "principal": {"id": principal_id, "type": "ServicePrincipal"},
                    "role": "Viewer",
                },
            )

        with tempfile.TemporaryDirectory(prefix="microsoft-fabric-e2e-") as directory:
            temp = Path(directory)
            resources = [
                ("serviceaccount", SERVICE_ACCOUNT),
                ("deployment", DEPLOYMENT),
                ("service", SERVICE),
            ]
            snapshots = [
                (
                    kind,
                    name,
                    temp / f"{kind}-{name}.json",
                    snapshot_resource(kind, name, temp / f"{kind}-{name}.json"),
                )
                for kind, name in resources
            ]
            rendered = (root / MANIFEST).read_text(encoding="utf-8")
            rendered = rendered.replace(
                "${MICROSOFT_FABRIC_WORKLOAD_IDENTITY_CLIENT_ID}", client_id
            )
            rendered = rendered.replace(
                "korenetsacr.azurecr.io/microsoftfabric-integration:latest", image
            )
            manifest = temp / "rendered.yaml"
            manifest.write_text(rendered, encoding="utf-8")
            try:
                require(
                    run(["kubectl", "apply", "--dry-run=server", "-f", str(manifest)]),
                    "Kubernetes server dry-run",
                )
                require(
                    run(["kubectl", "apply", "-f", str(manifest)]), "Kubernetes apply"
                )
                require(
                    run(
                        [
                            "kubectl",
                            "rollout",
                            "status",
                            f"deployment/{DEPLOYMENT}",
                            "-n",
                            NAMESPACE,
                            "--timeout=600s",
                        ],
                        660,
                    ),
                    "Fabric rollout",
                )
                evidence = verify_application()
            except Exception as rollout_error:
                for kind, name, snapshot, existed in reversed(snapshots):
                    if existed:
                        run(["kubectl", "apply", "-f", str(snapshot)])
                    else:
                        run(
                            [
                                "kubectl",
                                "delete",
                                kind,
                                name,
                                "-n",
                                NAMESPACE,
                                "--ignore-not-found=true",
                            ]
                        )
                if assignment_added:
                    assignment = role_assignment(principal_id)
                    if assignment:
                        fabric_request(
                            "DELETE",
                            f"workspaces/{WORKSPACE_ID}/roleAssignments/{assignment['id']}",
                        )
                raise RunbookError(
                    f"Rollout failed and was rolled back: {rollout_error}"
                ) from rollout_error

        emit(
            "COMPLETED",
            correlation_id,
            "Microsoft Fabric E2E rollout completed",
            mode="EXECUTE",
            plan=plan,
            evidence=evidence,
        )
        return 0
    except Exception as error:
        emit("FAILED", correlation_id, str(error))
        return 10


if __name__ == "__main__":
    raise SystemExit(main())
