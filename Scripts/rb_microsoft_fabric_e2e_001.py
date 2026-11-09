#!/usr/bin/env python3
"""Governed Microsoft Fabric identity, authorization, and application rollout."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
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
LEDGER_SQL_HOST = "korenet-sql-san-prod.database.windows.net"
LEDGER_SQL_DATABASE = "KoreNetProd"
NAMESPACE = "default"
DEPLOYMENT = "microsoftfabric-integration"
SERVICE = "microsoftfabric-integration"
SERVICE_ACCOUNT = "microsoftfabric-integration-sa"
CONTAINER = "microsoftfabric-integration"
BICEP_PARAMETERS = Path("infra/microsoft-fabric-integration/main.bicepparam")
ARM_TEMPLATE = Path("infra/microsoft-fabric-integration/main.json")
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
            ARM_TEMPLATE,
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


def access_token(scope: str) -> str:
    try:
        from azure.identity import DefaultAzureCredential
    except ImportError as error:
        raise RunbookError("azure-identity is required") from error
    token = DefaultAzureCredential().get_token(scope)
    if not token.token:
        raise RunbookError(f"Token acquisition returned an empty token for {scope}")
    return token.token


def rest_json(
    method: str,
    url: str,
    scope: str,
    body: dict[str, Any] | None = None,
) -> Any:
    payload = None if body is None else json.dumps(body, separators=(",", ":")).encode()
    request = urllib.request.Request(url, data=payload, method=method)
    request.add_header("Authorization", f"Bearer {access_token(scope)}")
    request.add_header("Accept", "application/json")
    if payload is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            data = response.read()
            return json.loads(data) if data else None
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[-2000:]
        raise RunbookError(
            f"{method} {url} returned HTTP {error.code}: {detail}"
        ) from error


def fabric_request(method: str, path: str, body: dict[str, Any] | None = None) -> Any:
    return rest_json(
        method,
        f"https://api.fabric.microsoft.com/v1/{path.lstrip('/')}",
        "https://api.fabric.microsoft.com/.default",
        body,
    )


def arm_deploy(root: Path, what_if: bool) -> dict[str, Any]:
    subscription_id = os.getenv("AZURE_SUBSCRIPTION_ID")
    if not subscription_id:
        raise RunbookError("AZURE_SUBSCRIPTION_ID is required")
    template = json.loads((root / ARM_TEMPLATE).read_text(encoding="utf-8-sig"))
    parameters = {
        "location": {"value": "eastus"},
        "identityName": {"value": "uami-msfabric-integration-korenet-prod"},
        "oidcIssuer": {
            "value": "https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/"
        },
        "serviceAccountNamespace": {"value": NAMESPACE},
        "serviceAccountName": {"value": SERVICE_ACCOUNT},
    }
    suffix = "whatIf" if what_if else ""
    url = (
        f"https://management.azure.com/subscriptions/{subscription_id}/resourceGroups/{RESOURCE_GROUP}"
        f"/providers/Microsoft.Resources/deployments/{RUNBOOK_ID.lower()}{('/' + suffix) if suffix else ''}"
        "?api-version=2025-04-01"
    )
    body = {
        "properties": {
            "mode": "Incremental",
            "template": template,
            "parameters": parameters,
        }
    }
    result = rest_json(
        "POST" if what_if else "PUT", url, "https://management.azure.com/.default", body
    )
    if what_if:
        return result

    get_url = (
        f"https://management.azure.com/subscriptions/{subscription_id}/resourceGroups/{RESOURCE_GROUP}"
        f"/providers/Microsoft.Resources/deployments/{RUNBOOK_ID.lower()}"
        "?api-version=2025-04-01"
    )
    deadline = time.monotonic() + 300
    state = (result or {}).get("properties", {}).get("provisioningState")
    while state not in ("Succeeded", "Failed", "Canceled"):
        if time.monotonic() > deadline:
            raise RunbookError(
                f"ARM deployment {RUNBOOK_ID.lower()} did not reach a terminal state within 300s "
                f"(last provisioningState={state})"
            )
        time.sleep(5)
        result = rest_json("GET", get_url, "https://management.azure.com/.default")
        state = (result or {}).get("properties", {}).get("provisioningState")
    if state != "Succeeded":
        raise RunbookError(
            f"ARM deployment {RUNBOOK_ID.lower()} finished with provisioningState={state}"
        )
    return result


def preflight_authority() -> None:
    subscription_id = os.getenv("AZURE_SUBSCRIPTION_ID")
    if not subscription_id:
        raise RunbookError("AZURE_SUBSCRIPTION_ID is required")
    identity_url = (
        f"https://management.azure.com/subscriptions/{subscription_id}/resourceGroups/{RESOURCE_GROUP}"
        "/providers/Microsoft.ManagedIdentity/userAssignedIdentities/"
        "uami-msfabric-integration-korenet-prod?api-version=2023-01-31"
    )
    try:
        rest_json("GET", identity_url, "https://management.azure.com/.default")
    except RunbookError as error:
        if "HTTP 404" not in str(error):
            raise RunbookError(
                "Executor lacks ARM access to the target managed identity scope. "
                "Bootstrap requires Managed Identity Contributor on resource group korenetprod."
            ) from error

    try:
        fabric_request("GET", f"workspaces/{WORKSPACE_ID}/roleAssignments")
    except RunbookError as error:
        raise RunbookError(
            "Executor cannot manage Fabric workspace roles. Bootstrap requires workspace Admin "
            "or a pre-created Viewer assignment for the integration identity."
        ) from error


def verify_sql_ledger_secret() -> dict[str, Any]:
    result = run(
        [
            "kubectl",
            "get",
            "secret",
            "korenet-secrets",
            "-n",
            NAMESPACE,
            "-o",
            "json",
        ]
    )
    secret = json.loads(require(result, "SQL ledger secret preflight"))
    encoded = secret.get("data", {}).get("database-connection-string")
    if not isinstance(encoded, str) or not encoded:
        raise RunbookError("database-connection-string is required")
    try:
        connection_string = base64.b64decode(encoded, validate=True).decode("utf-8")
    except (ValueError, UnicodeDecodeError) as error:
        raise RunbookError("database-connection-string is malformed") from error
    properties = {
        key.strip().lower(): value.strip()
        for item in connection_string.split(";")
        if "=" in item
        for key, value in [item.split("=", 1)]
    }
    raw_host = properties.get("host") or properties.get("server") or ""
    # ADO/ODBC form: "tcp:server.database.windows.net,1433"
    host = raw_host.lower().removeprefix("tcp:").split(",", 1)[0].strip()
    database = properties.get("database") or properties.get("initial catalog")
    if host != LEDGER_SQL_HOST or database != LEDGER_SQL_DATABASE:
        raise RunbookError(
            "SQL ledger secret must target the approved Azure SQL database"
        )
    return {
        "provider": "AzureSQL",
        "server": host,
        "database": database,
        "secretKey": "database-connection-string",
    }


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


def verify_ledger() -> dict[str, Any]:
    process = subprocess.Popen(
        [
            "kubectl",
            "port-forward",
            f"service/{SERVICE}",
            "18086:8080",
            "-n",
            NAMESPACE,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 150
        last_error = ""
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(
                    "http://127.0.0.1:18086/health/ledger", timeout=10
                ) as response:
                    ledger = json.loads(response.read())
                if response.status == 200 and ledger.get("verified") is True:
                    return ledger
                last_error = json.dumps(ledger)
            except Exception as error:
                last_error = str(error)
            time.sleep(3)
        raise RunbookError(f"Fabric ledger verification failed: {last_error}")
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
            "ledgerServer": LEDGER_SQL_HOST,
            "ledgerDatabase": LEDGER_SQL_DATABASE,
            "ledgerAccess": "secret-backed read-only reconciliation",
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

        preflight_authority()
        ledger_database_evidence = verify_sql_ledger_secret()
        arm_deploy(root, what_if=True)
        deployment = arm_deploy(root, what_if=False)
        outputs = deployment["properties"]["outputs"]
        client_id = outputs["clientId"]["value"]
        principal_id = outputs["principalId"]["value"]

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
                ledger_evidence = verify_ledger()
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
            ledgerDatabaseEvidence=ledger_database_evidence,
            ledgerEvidence=ledger_evidence,
        )
        return 0
    except Exception as error:
        emit("FAILED", correlation_id, str(error))
        return 10


if __name__ == "__main__":
    raise SystemExit(main())
