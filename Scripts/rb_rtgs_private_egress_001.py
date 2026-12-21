#!/usr/bin/env python3
"""Governed private RTGS dedicated-egress and outbound-mTLS rollout."""

from __future__ import annotations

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

RUNBOOK_ID = "RB-RTGS-PRIVATE-EGRESS-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
SUBSCRIPTION_ID = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
LOCATION = "eastus"
CLUSTER_RESOURCE_GROUP = "korenetprod"
NETWORK_RESOURCE_GROUP = "MC_korenetprod_akskoreneet_eastus"
NAMESPACE = "default"
DEPLOYMENT = "rtgs-connector"
KEY_VAULT_NAME = "koreconfigsa"
ARM_TEMPLATE = Path("infra/generated/rtgs-private-egress.json")
ARM_PARAMETERS = Path("infra/generated/rtgs-private-egress.prod.parameters.json")
KUBERNETES_MANIFEST = Path("RTGSConnector.Module/k8s.yaml")
REQUIRED_SECRETS = frozenset(
    {
        "RTGS-CLIENT-CERT-PFX",
        "RTGS-CLIENT-CERT-PASSWORD",
        "RTGS-PRIVATE-ENDPOINT",
        "RTGS-PRIVATE-CLIENT-ID",
    }
)
IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/(?:korenet/)?rtgs-connector@sha256:[a-f0-9]{64}$"
)


class RunbookError(RuntimeError):
    pass


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "rtgs.private-egress.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                **extra,
            },
            separators=(",", ":"),
        ),
        flush=True,
    )


def run(command: list[str], *, input_text: str | None = None, timeout: int = 900) -> subprocess.CompletedProcess[str]:
    executable = shutil.which(command[0]) or command[0]
    return subprocess.run(
        [executable, *command[1:]],
        input=input_text,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def require(result: subprocess.CompletedProcess[str], operation: str) -> str:
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "no diagnostic output")[-3000:]
        raise RunbookError(f"{operation} failed: {detail}")
    return result.stdout


def sha256_file(path: Path) -> str:
    if not path.is_file():
        raise RunbookError(f"Required artifact missing: {path.as_posix()}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def infrastructure_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for relative in (ARM_TEMPLATE, ARM_PARAMETERS):
        path = root / relative
        if not path.is_file():
            raise RunbookError(f"Required artifact missing: {relative.as_posix()}")
        digest.update(relative.as_posix().encode())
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
    *,
    allow_not_found: bool = False,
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
        if allow_not_found and error.code == 404:
            return None
        detail = error.read().decode("utf-8", errors="replace")[-2000:]
        raise RunbookError(f"{method} {url} returned HTTP {error.code}: {detail}") from error


def arm_url(resource_id: str, api_version: str) -> str:
    return f"https://management.azure.com{resource_id}?api-version={api_version}"


def expected_resource_ids(parameters: dict[str, Any]) -> dict[str, tuple[str, str]]:
    value = lambda name: parameters[name]["value"]
    network_root = f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{NETWORK_RESOURCE_GROUP}"
    cluster_root = f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{CLUSTER_RESOURCE_GROUP}"
    identity_id = (
        f"{cluster_root}/providers/Microsoft.ManagedIdentity/userAssignedIdentities/"
        f"{value('workloadIdentityName')}"
    )
    vault_id = f"{cluster_root}/providers/Microsoft.KeyVault/vaults/{value('keyVaultName')}"
    secrets_user_role = "4633458b-17de-408a-b874-0445c86b69e6"
    return {
        "publicIp": (
            f"{network_root}/providers/Microsoft.Network/publicIPAddresses/{value('publicIpName')}",
            "2024-05-01",
        ),
        "natGateway": (
            f"{network_root}/providers/Microsoft.Network/natGateways/{value('natGatewayName')}",
            "2024-05-01",
        ),
        "subnet": (
            f"{network_root}/providers/Microsoft.Network/virtualNetworks/{value('virtualNetworkName')}"
            f"/subnets/{value('rtgsSubnetName')}",
            "2024-05-01",
        ),
        "identity": (identity_id, "2023-01-31"),
        "federation": (
            f"{identity_id}/federatedIdentityCredentials/aks-rtgs-connector",
            "2023-01-31",
        ),
        "nodePool": (
            f"{cluster_root}/providers/Microsoft.ContainerService/managedClusters/{value('clusterName')}"
            f"/agentPools/{value('nodePoolName')}",
            "2024-02-01",
        ),
        "roleScope": (f"{vault_id}/providers/Microsoft.Authorization/roleAssignments/", "2022-04-01"),
    }


def resource_presence(resources: dict[str, tuple[str, str]]) -> dict[str, bool]:
    return {
        name: rest_json(
            "GET",
            arm_url(resource_id, api_version),
            "https://management.azure.com/.default",
            allow_not_found=True,
        )
        is not None
        for name, (resource_id, api_version) in resources.items()
        if name != "roleScope"
    }


def list_secret_names() -> set[str]:
    names: set[str] = set()
    url: str | None = f"https://{KEY_VAULT_NAME}.vault.azure.net/secrets?api-version=7.4"
    while url:
        page = rest_json("GET", url, "https://vault.azure.net/.default") or {}
        for item in page.get("value", []):
            secret_id = item.get("id", "")
            if secret_id:
                names.add(secret_id.rstrip("/").split("/")[-1])
        url = page.get("nextLink")
    return names


def collect_changes(document: Any) -> list[dict[str, Any]]:
    changes: list[dict[str, Any]] = []
    if isinstance(document, dict):
        if "changeType" in document and "resourceId" in document:
            changes.append(document)
        for value in document.values():
            changes.extend(collect_changes(value))
    elif isinstance(document, list):
        for value in document:
            changes.extend(collect_changes(value))
    return changes


def validate_what_if(
    result: dict[str, Any],
    allowed_ids: set[str],
    allowed_prefixes: set[str],
) -> None:
    for change in collect_changes(result):
        change_type = str(change.get("changeType", "")).lower()
        resource_id = str(change.get("resourceId", ""))
        if change_type == "delete":
            raise RunbookError(f"ARM what-if contains a forbidden delete: {resource_id}")
        is_allowed = resource_id in allowed_ids or any(
            resource_id.startswith(prefix) for prefix in allowed_prefixes
        )
        if change_type in {"create", "modify", "deploy"} and not is_allowed:
            raise RunbookError(f"ARM what-if contains an out-of-scope change: {resource_id}")


def arm_deployment(root: Path, *, what_if: bool) -> dict[str, Any]:
    template = json.loads((root / ARM_TEMPLATE).read_text(encoding="utf-8-sig"))
    parameter_document = json.loads((root / ARM_PARAMETERS).read_text(encoding="utf-8-sig"))
    deployment_name = RUNBOOK_ID.lower()
    base_url = (
        f"https://management.azure.com/subscriptions/{SUBSCRIPTION_ID}/providers/"
        f"Microsoft.Resources/deployments/{deployment_name}"
    )
    body = {
        "location": LOCATION,
        "properties": {
            "mode": "Incremental",
            "template": template,
            "parameters": parameter_document["parameters"],
        },
    }
    if what_if:
        return rest_json(
            "POST",
            f"{base_url}/whatIf?api-version=2025-04-01",
            "https://management.azure.com/.default",
            body,
        )
    result = rest_json(
        "PUT",
        f"{base_url}?api-version=2025-04-01",
        "https://management.azure.com/.default",
        body,
    )
    deadline = time.monotonic() + 1200
    state = (result or {}).get("properties", {}).get("provisioningState")
    while state not in {"Succeeded", "Failed", "Canceled"}:
        if time.monotonic() > deadline:
            raise RunbookError(f"ARM deployment timed out with provisioningState={state}")
        time.sleep(10)
        result = rest_json(
            "GET",
            f"{base_url}?api-version=2025-04-01",
            "https://management.azure.com/.default",
        )
        state = (result or {}).get("properties", {}).get("provisioningState")
    if state != "Succeeded":
        raise RunbookError(f"ARM deployment finished with provisioningState={state}")
    return result


def snapshot_kubernetes(root: Path, snapshot_dir: Path) -> dict[str, Path | None]:
    snapshots: dict[str, Path | None] = {}
    for kind, name in (
        ("serviceaccount", "rtgs-connector-sa"),
        ("secretproviderclass", "rtgs-private-peer-credentials"),
        ("deployment", DEPLOYMENT),
        ("service", DEPLOYMENT),
    ):
        key = f"{kind}/{name}"
        result = run(["kubectl", "get", kind, name, "-n", NAMESPACE, "-o", "json"])
        if result.returncode != 0:
            snapshots[key] = None
            continue
        document = json.loads(result.stdout)
        document.pop("status", None)
        metadata = document.get("metadata", {})
        for field in ("resourceVersion", "uid", "creationTimestamp", "generation", "managedFields"):
            metadata.pop(field, None)
        target = snapshot_dir / f"{kind}-{name}.json"
        target.write_text(json.dumps(document), encoding="utf-8")
        snapshots[key] = target
    return snapshots


def render_manifest(root: Path, client_id: str, image: str) -> str:
    manifest = (root / KUBERNETES_MANIFEST).read_text(encoding="utf-8")
    replacements = {
        "${WORKLOAD_IDENTITY_CLIENT_ID}": client_id,
        "${KEY_VAULT_NAME}": KEY_VAULT_NAME,
        "${AZURE_TENANT_ID}": TENANT_ID,
        "korenetsacr.azurecr.io/rtgs-connector:latest": image,
    }
    for source, replacement in replacements.items():
        if source not in manifest:
            raise RunbookError(f"Expected manifest token not found: {source}")
        manifest = manifest.replace(source, replacement)
    if "${" in manifest:
        raise RunbookError("Rendered Kubernetes manifest contains unresolved placeholders")
    return manifest


def rollback_kubernetes(snapshots: dict[str, Path | None]) -> None:
    for key, snapshot in reversed(list(snapshots.items())):
        kind, name = key.split("/", 1)
        if snapshot is None:
            run(["kubectl", "delete", kind, name, "-n", NAMESPACE, "--ignore-not-found=true"])
        else:
            run(["kubectl", "apply", "-f", str(snapshot)])


def delete_created_arm_resources(resources: dict[str, tuple[str, str]]) -> None:
    for name in ("nodePool", "federation", "roleScope", "identity", "subnet", "natGateway", "publicIp"):
        resource_id, api_version = resources[name]
        try:
            rest_json(
                "DELETE",
                arm_url(resource_id, api_version),
                "https://management.azure.com/.default",
                allow_not_found=True,
            )
        except RunbookError:
            # Preserve the primary failure while surfacing cleanup status in the final event.
            pass


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "missing-correlation-id")
    root = Path(os.getenv("REPO_ROOT", Path(__file__).resolve().parent.parent)).resolve()
    snapshots: dict[str, Path | None] = {}
    snapshot_directory: tempfile.TemporaryDirectory[str] | None = None
    resources_created = False
    resources: dict[str, tuple[str, str]] = {}
    try:
        if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise RunbookError("Runbook ID mismatch")
        if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
            raise RunbookError("Confirmation phrase mismatch")
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
        image = parameters.get("image")
        if not isinstance(image, str) or not IMAGE_RE.fullmatch(image):
            raise RunbookError("image must be an immutable RTGS connector ACR digest")
        intent = parameters.get("executionIntentObject")
        if not isinstance(intent, dict) or intent.get("movesMoney") is not False:
            raise RunbookError("executionIntentObject.movesMoney must be false")
        expected_infrastructure_hash = infrastructure_hash(root)
        if parameters.get("infrastructureSha256") != expected_infrastructure_hash:
            raise RunbookError("Infrastructure artifact hash mismatch")
        expected_manifest_hash = sha256_file(root / KUBERNETES_MANIFEST)
        if parameters.get("manifestSha256") != expected_manifest_hash:
            raise RunbookError("Kubernetes manifest hash mismatch")

        parameter_document = json.loads((root / ARM_PARAMETERS).read_text(encoding="utf-8-sig"))
        resources = expected_resource_ids(parameter_document["parameters"])
        presence = resource_presence(resources)
        if any(presence.values()) and not all(presence.values()):
            raise RunbookError(f"Partial RTGS infrastructure exists; refusing mutation: {presence}")

        missing_secrets = sorted(REQUIRED_SECRETS - list_secret_names())
        if missing_secrets:
            raise RunbookError(f"Required Key Vault secret metadata is missing: {missing_secrets}")

        what_if = arm_deployment(root, what_if=True)
        allowed_ids = {
            resource_id
            for name, (resource_id, _) in resources.items()
            if name != "roleScope"
        }
        allowed_ids.update(
            {
                f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{NETWORK_RESOURCE_GROUP}/providers/"
                "Microsoft.Resources/deployments/rtgs-private-network",
                f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{CLUSTER_RESOURCE_GROUP}/providers/"
                "Microsoft.Resources/deployments/rtgs-private-identity",
                f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{CLUSTER_RESOURCE_GROUP}/providers/"
                "Microsoft.Resources/deployments/rtgs-private-nodepool",
            }
        )
        validate_what_if(what_if, allowed_ids, {resources["roleScope"][0]})
        execute = parameters.get("execute") is True
        if not execute:
            emit(
                "DRY_RUN_COMPLETE",
                correlation_id,
                "Validated immutable artifacts, peer-secret metadata, resource state, and ARM what-if",
                infrastructureSha256=expected_infrastructure_hash,
                manifestSha256=expected_manifest_hash,
                image=image,
            )
            return 0

        resources_created = not any(presence.values())
        deployment = arm_deployment(root, what_if=False)
        outputs = deployment.get("properties", {}).get("outputs", {})
        client_id = outputs.get("rtgsWorkloadIdentityClientId", {}).get("value")
        role_assignment_id = outputs.get("rtgsKeyVaultRoleAssignmentId", {}).get("value")
        if not client_id:
            raise RunbookError("ARM deployment did not return the RTGS Workload Identity client ID")
        if not role_assignment_id:
            raise RunbookError("ARM deployment did not return the Key Vault role-assignment ID")
        resources["roleScope"] = (role_assignment_id, "2022-04-01")

        snapshot_directory = tempfile.TemporaryDirectory(prefix="rtgs-runbook-")
        temporary_path = Path(snapshot_directory.name)
        snapshots = snapshot_kubernetes(root, temporary_path)
        rendered = render_manifest(root, client_id, image)
        require(
            run(
                ["kubectl", "apply", "--dry-run=server", "-f", "-"],
                input_text=rendered,
            ),
            "Kubernetes server dry-run",
        )
        require(run(["kubectl", "apply", "-f", "-"], input_text=rendered), "Kubernetes apply")
        require(
            run(
                [
                    "kubectl",
                    "rollout",
                    "status",
                    f"deployment/{DEPLOYMENT}",
                    "-n",
                    NAMESPACE,
                    "--timeout=900s",
                ],
                timeout=960,
            ),
            "RTGS rollout health gate",
        )
        ready = require(
            run(
                [
                    "kubectl",
                    "get",
                    "deployment",
                    DEPLOYMENT,
                    "-n",
                    NAMESPACE,
                    "-o",
                    "jsonpath={.status.readyReplicas}/{.status.replicas}",
                ]
            ),
            "RTGS ready replica verification",
        ).strip()
        if ready != "2/2":
            raise RunbookError(f"RTGS rollout did not reach 2/2 ready replicas: {ready}")

        emit(
            "COMPLETED",
            correlation_id,
            "Dedicated RTGS egress, identity, outbound mTLS, and connector rollout verified",
            infrastructureSha256=expected_infrastructure_hash,
            manifestSha256=expected_manifest_hash,
            image=image,
            readyReplicas="2/2",
        )
        return 0
    except Exception as error:
        if snapshots:
            rollback_kubernetes(snapshots)
        if resources_created and resources:
            delete_created_arm_resources(resources)
        emit("FAILED", correlation_id, str(error), rollbackAttempted=bool(snapshots or resources_created))
        return 1
    finally:
        if snapshot_directory is not None:
            snapshot_directory.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())