#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Activate the existing Investec PB Key Vault projection without reading values."""

from __future__ import annotations

import base64
import json
import os
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

import yaml
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

RUNBOOK_ID = "RB-INVESTEC-PB-SECRET-PROVISION-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "ACTIVATE_INVESTEC_PB_SECRET_PROJECTION"
NAMESPACE = "default"
DEPLOYMENT = "investec-pb"
CONTAINER = "investec-pb"
SERVICE_ACCOUNT = "investec-pb"
SPC = "investec-pb-spc"
KUBERNETES_SECRET = "investec-pb-secrets"
KEY_VAULT = "koreconfigsa"
TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
IDENTITY_CLIENT_ID = "71ab2b92-a0c1-4c66-a3c7-868df99a822b"
CSI_DRIVER = "secrets-store.csi.k8s.io"
VOLUME = "investec-secrets-store"
MOUNT_PATH = "/mnt/investec-pb-secrets-store"
KEY_VAULT_OBJECTS = (
    "investec-client-id",
    "investec-client-secret",
    "investec-api-key",
)
SECRET_KEYS = ("clientId", "clientSecret", "apiKey")
ALLOWED_PARAMETER_KEYS = {
    "execute",
    "executionIntentObject",
    "operatorIdentity",
    "reason",
}


def verify_quorum() -> None:
    request_path = os.getenv("KORENET_QUORUM_REQUEST_PATH", "")
    if not request_path or not os.path.isfile(request_path):
        raise RunbookError("Signed quorum authority record is unavailable")
    with open(request_path, encoding="utf-8") as handle:
        document = json.load(handle)
    if document.get("runbookId") != RUNBOOK_ID:
        raise RunbookError("Quorum authority record runbookId mismatch")
    policy = document.get("quorumPolicy", {})
    if (
        policy.get("signatureScheme") != "Ed25519-over-canonical-request"
        or policy.get("agentMayNotSign") is not True
        or policy.get("selfApprovalAllowed") is not False
    ):
        raise RunbookError("Quorum authority policy is invalid")
    fields = document.get("canonicalPayloadFields")
    if not isinstance(fields, list) or not fields:
        raise RunbookError("Quorum canonical payload fields are invalid")
    payload = {field: document.get(field) for field in fields}
    message = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    ).encode("utf-8")
    authorized = {
        signer.get("signerId"): signer.get("publicKey")
        for signer in document.get("authorizedSigners", [])
        if isinstance(signer, dict)
    }
    verified: set[str] = set()
    for signature in document.get("signatures", []):
        if not isinstance(signature, dict):
            continue
        signer_id = signature.get("signerId")
        public_key = authorized.get(signer_id)
        if not isinstance(signer_id, str) or not isinstance(public_key, str):
            continue
        try:
            Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key)).verify(
                base64.b64decode(signature.get("signatureB64", "")), message
            )
            verified.add(signer_id)
        except (InvalidSignature, ValueError, TypeError):
            continue
    quorum_size = policy.get("quorumSize")
    if (
        not isinstance(quorum_size, int)
        or quorum_size < 1
        or len(verified) < quorum_size
    ):
        raise RunbookError(
            f"Sovereign quorum is not satisfied: {len(verified)}/{quorum_size} verified"
        )


class RunbookError(RuntimeError):
    """Fail-closed activation error."""


def emit(status: str, reason: str, **extra: object) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "investec.pb.secret_projection",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "investec-pb-secret-provision-runbook",
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "severity": "LOW" if status in {"DRY_RUN", "COMPLETED"} else "CRITICAL",
                "movesMoney": False,
                "financialExecution": False,
                "quorumRequired": True,
                "secretValuesRead": False,
                **extra,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def run(args: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def detail(result: subprocess.CompletedProcess[str]) -> str:
    return (result.stderr or result.stdout or "").strip()[-2000:]


def kubectl_json(resource: str, name: str) -> dict[str, Any]:
    result = run(["kubectl", "get", resource, name, "-n", NAMESPACE, "-o", "json"])
    if result.returncode != 0:
        raise RunbookError(f"Cannot read {resource}/{name}: {detail(result)}")
    payload = json.loads(result.stdout)
    if not isinstance(payload, dict):
        raise RunbookError(f"Invalid Kubernetes response for {resource}/{name}")
    return payload


def validate_parameters(parameters: dict[str, Any]) -> bool:
    unexpected = sorted(set(parameters).difference(ALLOWED_PARAMETER_KEYS))
    if unexpected:
        raise RunbookError(
            "Unsupported parameters cannot override fixed activation metadata: "
            + ", ".join(unexpected)
        )
    operator = parameters.get("operatorIdentity")
    reason = parameters.get("reason")
    if not isinstance(operator, str) or len(operator.strip()) < 3:
        raise RunbookError("operatorIdentity is required")
    if not isinstance(reason, str) or len(reason.strip()) < 10:
        raise RunbookError("reason is required")
    if "execute" in parameters and not isinstance(parameters["execute"], bool):
        raise RunbookError("execute must be a boolean")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise RunbookError("executionIntentObject is required")
    if intent.get("runbookId") != RUNBOOK_ID:
        raise RunbookError("executionIntentObject.runbookId mismatch")
    if intent.get("requestedAction") != REQUESTED_ACTION:
        raise RunbookError(
            f"executionIntentObject.requestedAction must be {REQUESTED_ACTION}"
        )
    if (
        intent.get("movesMoney") is not False
        or intent.get("financialExecution") is not False
    ):
        raise RunbookError(
            "execution intent must explicitly prohibit financial execution"
        )
    if intent.get("quorumRequired") is not True:
        raise RunbookError("executionIntentObject.quorumRequired must be true")
    return parameters.get("execute") is True


def _objects_from_spc(spc: dict[str, Any]) -> tuple[str, ...]:
    raw = spc.get("spec", {}).get("parameters", {}).get("objects")
    if not isinstance(raw, str):
        raise RunbookError("SecretProviderClass parameters.objects is missing")
    parsed = yaml.safe_load(raw)
    entries = parsed.get("array") if isinstance(parsed, dict) else None
    if not isinstance(entries, list):
        raise RunbookError("SecretProviderClass parameters.objects is malformed")
    names: list[str] = []
    for entry in entries:
        candidate = yaml.safe_load(entry) if isinstance(entry, str) else entry
        if not isinstance(candidate, dict) or candidate.get("objectType") != "secret":
            raise RunbookError("SecretProviderClass contains a non-secret object")
        name = candidate.get("objectName")
        if not isinstance(name, str):
            raise RunbookError("SecretProviderClass objectName is missing")
        names.append(name)
    return tuple(names)


def validate_spc(spc: dict[str, Any]) -> None:
    spec = spc.get("spec", {})
    parameters = spec.get("parameters", {})
    expected_parameters = {
        "keyvaultName": KEY_VAULT,
        "tenantId": TENANT_ID,
        "usePodIdentity": "false",
        "useVMManagedIdentity": "true",
        "userAssignedIdentityID": IDENTITY_CLIENT_ID,
    }
    if spec.get("provider") != "azure":
        raise RunbookError("SecretProviderClass provider must be azure")
    for key, expected in expected_parameters.items():
        if parameters.get(key) != expected:
            raise RunbookError(
                f"SecretProviderClass {key} does not match approved metadata"
            )
    if _objects_from_spc(spc) != KEY_VAULT_OBJECTS:
        raise RunbookError(
            "SecretProviderClass Key Vault object names or order drifted"
        )
    secret_objects = spec.get("secretObjects")
    if not isinstance(secret_objects, list) or len(secret_objects) != 1:
        raise RunbookError("SecretProviderClass must define exactly one secretObject")
    secret_object = secret_objects[0]
    if secret_object.get("secretName") != KUBERNETES_SECRET:
        raise RunbookError("SecretProviderClass target Secret drifted")
    mappings = secret_object.get("data")
    expected_mappings = [
        {"key": key, "objectName": name}
        for key, name in zip(SECRET_KEYS, KEY_VAULT_OBJECTS, strict=True)
    ]
    if mappings != expected_mappings:
        raise RunbookError("SecretProviderClass Secret key mapping drifted")


def validate_csi_driver() -> None:
    result = run(["kubectl", "get", "csidriver", CSI_DRIVER, "-o", "name"])
    if (
        result.returncode != 0
        or result.stdout.strip() != f"csidriver.storage.k8s.io/{CSI_DRIVER}"
    ):
        raise RunbookError(f"Required CSI driver {CSI_DRIVER} is not registered")


def key_vault_object_metadata() -> set[str]:
    try:
        from azure.identity import DefaultAzureCredential
    except ImportError as error:
        raise RunbookError(
            "azure-identity is required for metadata-only Key Vault validation"
        ) from error
    token = DefaultAzureCredential().get_token("https://vault.azure.net/.default").token
    names: set[str] = set()
    for object_name in KEY_VAULT_OBJECTS:
        encoded_name = urllib.parse.quote(object_name, safe="")
        url = (
            f"https://{KEY_VAULT}.vault.azure.net/secrets/{encoded_name}/versions"
            "?api-version=7.4&maxresults=1"
        )
        request = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            raise RunbookError(
                f"Key Vault metadata lookup failed for {object_name}: HTTP {error.code}"
            ) from error
        except (urllib.error.URLError, json.JSONDecodeError) as error:
            raise RunbookError(
                f"Key Vault metadata lookup failed for {object_name}: {type(error).__name__}"
            ) from error
        versions = payload.get("value")
        if not isinstance(versions, list) or not versions:
            continue
        latest = versions[0]
        identifier = latest.get("id") if isinstance(latest, dict) else None
        attributes = latest.get("attributes", {}) if isinstance(latest, dict) else {}
        expected_path = f"/secrets/{object_name}/"
        if (
            isinstance(identifier, str)
            and expected_path in urllib.parse.unquote(identifier)
            and isinstance(attributes, dict)
            and attributes.get("enabled", True) is not False
        ):
            names.add(object_name)
    return names


def _container(deployment: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    containers = (
        deployment.get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("containers", [])
    )
    for index, container in enumerate(containers):
        if container.get("name") == CONTAINER:
            return index, container
    raise RunbookError(f"Deployment container {CONTAINER} is missing")


def deployment_mode(deployment: dict[str, Any]) -> str:
    spec = deployment.get("spec", {})
    pod_spec = spec.get("template", {}).get("spec", {})
    _, container = _container(deployment)
    if (
        spec.get("replicas") != 2
        or pod_spec.get("serviceAccountName") != SERVICE_ACCOUNT
    ):
        raise RunbookError("Deployment replica or service-account metadata drifted")
    env = {
        item.get("name"): item.get("valueFrom", {}).get("secretKeyRef", {})
        for item in container.get("env", [])
    }
    for env_name, key in zip(
        ("INVESTEC_CLIENT_ID", "INVESTEC_CLIENT_SECRET", "INVESTEC_API_KEY"),
        SECRET_KEYS,
        strict=True,
    ):
        if env.get(env_name) != {
            "name": KUBERNETES_SECRET,
            "key": key,
            "optional": True,
        }:
            raise RunbookError(f"Deployment {env_name} Secret projection drifted")
    volumes = pod_spec.get("volumes")
    mounts = container.get("volumeMounts")
    strategy = spec.get("strategy", {}).get("rollingUpdate", {})
    if volumes is None and mounts is None:
        if str(strategy.get("maxSurge")) != "0" or str(
            strategy.get("maxUnavailable")
        ) not in {"100", "100%"}:
            raise RunbookError("Dormant deployment strategy drifted")
        return "DORMANT"
    expected_volume = [
        {
            "name": VOLUME,
            "csi": {
                "driver": CSI_DRIVER,
                "readOnly": True,
                "volumeAttributes": {"secretProviderClass": SPC},
            },
        }
    ]
    expected_mount = [{"name": VOLUME, "mountPath": MOUNT_PATH, "readOnly": True}]
    if volumes == expected_volume and mounts == expected_mount:
        if (
            str(strategy.get("maxSurge")) != "1"
            or str(strategy.get("maxUnavailable")) != "0"
        ):
            raise RunbookError("Active deployment strategy drifted")
        return "ACTIVE"
    raise RunbookError("Deployment contains an unapproved partial CSI activation")


def activation_patch(deployment: dict[str, Any]) -> list[dict[str, Any]]:
    container_index, _ = _container(deployment)
    resource_version = deployment.get("metadata", {}).get("resourceVersion")
    if not isinstance(resource_version, str) or not resource_version:
        raise RunbookError("Deployment resourceVersion is missing")
    return [
        {"op": "test", "path": "/metadata/resourceVersion", "value": resource_version},
        {"op": "replace", "path": "/spec/strategy/rollingUpdate/maxSurge", "value": 1},
        {
            "op": "replace",
            "path": "/spec/strategy/rollingUpdate/maxUnavailable",
            "value": 0,
        },
        {
            "op": "add",
            "path": "/spec/template/spec/volumes",
            "value": [
                {
                    "name": VOLUME,
                    "csi": {
                        "driver": CSI_DRIVER,
                        "readOnly": True,
                        "volumeAttributes": {"secretProviderClass": SPC},
                    },
                }
            ],
        },
        {
            "op": "add",
            "path": f"/spec/template/spec/containers/{container_index}/volumeMounts",
            "value": [{"name": VOLUME, "mountPath": MOUNT_PATH, "readOnly": True}],
        },
    ]


def patch_deployment(patch: list[dict[str, Any]], dry_run: bool = False) -> None:
    args = [
        "kubectl",
        "patch",
        "deployment",
        DEPLOYMENT,
        "-n",
        NAMESPACE,
        "--type=json",
        "--field-manager=korenet-investec-runbook",
        "-p",
        json.dumps(patch),
    ]
    if dry_run:
        args.extend(["--dry-run=server", "-o", "name"])
    result = run(args)
    if result.returncode != 0:
        raise RunbookError(
            f"Deployment patch{' dry-run' if dry_run else ''} failed: {detail(result)}"
        )


def rollback_deployment(previous: dict[str, Any]) -> dict[str, object]:
    current = kubectl_json("deployment", DEPLOYMENT)
    if deployment_mode(current) != "ACTIVE":
        raise RunbookError(
            "Refusing rollback because the deployment no longer matches this runbook's active state"
        )
    container_index, _ = _container(current)
    resource_version = current["metadata"]["resourceVersion"]
    previous_strategy = previous["spec"]["strategy"]["rollingUpdate"]
    active_volumes = current["spec"]["template"]["spec"]["volumes"]
    active_mounts = current["spec"]["template"]["spec"]["containers"][container_index][
        "volumeMounts"
    ]
    patch = [
        {"op": "test", "path": "/metadata/resourceVersion", "value": resource_version},
        {
            "op": "test",
            "path": "/spec/strategy/rollingUpdate/maxSurge",
            "value": 1,
        },
        {
            "op": "test",
            "path": "/spec/strategy/rollingUpdate/maxUnavailable",
            "value": 0,
        },
        {
            "op": "test",
            "path": "/spec/template/spec/volumes",
            "value": active_volumes,
        },
        {
            "op": "test",
            "path": f"/spec/template/spec/containers/{container_index}/volumeMounts",
            "value": active_mounts,
        },
        {
            "op": "replace",
            "path": "/spec/strategy/rollingUpdate/maxSurge",
            "value": previous_strategy["maxSurge"],
        },
        {
            "op": "replace",
            "path": "/spec/strategy/rollingUpdate/maxUnavailable",
            "value": previous_strategy["maxUnavailable"],
        },
        {
            "op": "remove",
            "path": f"/spec/template/spec/containers/{container_index}/volumeMounts",
        },
        {"op": "remove", "path": "/spec/template/spec/volumes"},
    ]
    patch_deployment(patch)
    restored = kubectl_json("deployment", DEPLOYMENT)
    if deployment_mode(restored) != "DORMANT":
        raise RunbookError(
            "Rollback verification did not restore dormant deployment state"
        )
    return {"deploymentMode": "DORMANT", "secretAction": "preserved"}


def wait_for_ready(timeout_seconds: int = 360) -> dict[str, int]:
    deadline = time.monotonic() + timeout_seconds
    last_status: dict[str, int] = {}
    while time.monotonic() < deadline:
        deployment = kubectl_json("deployment", DEPLOYMENT)
        status = deployment.get("status", {})
        last_status = {
            "replicas": int(status.get("replicas", 0) or 0),
            "updatedReplicas": int(status.get("updatedReplicas", 0) or 0),
            "readyReplicas": int(status.get("readyReplicas", 0) or 0),
            "availableReplicas": int(status.get("availableReplicas", 0) or 0),
        }
        if deployment_mode(deployment) == "ACTIVE" and last_status == {
            "replicas": 2,
            "updatedReplicas": 2,
            "readyReplicas": 2,
            "availableReplicas": 2,
        }:
            return last_status
        time.sleep(5)
    raise RunbookError(f"Deployment did not reach exact 2/2 readiness: {last_status}")


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")
    verify_quorum()
    try:
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is not valid JSON") from error
    if not isinstance(parameters, dict):
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS must be an object")
    execute = validate_parameters(parameters)

    validate_csi_driver()
    spc = kubectl_json("secretproviderclass", SPC)
    validate_spc(spc)
    deployment = kubectl_json("deployment", DEPLOYMENT)
    mode = deployment_mode(deployment)
    available_objects = key_vault_object_metadata()
    missing_objects = sorted(set(KEY_VAULT_OBJECTS).difference(available_objects))
    if missing_objects:
        raise RunbookError(
            "Required Key Vault object metadata is unresolved: "
            + ", ".join(missing_objects)
        )
    if mode == "ACTIVE":
        readiness = wait_for_ready()
        emit(
            "NOT_EVIDENCED", "Investec PB projection is already active", readiness=readiness
        )
        return 0

    patch = activation_patch(deployment)
    patch_deployment(patch, dry_run=True)
    if not execute:
        emit(
            "DRY_RUN",
            "Investec PB secret projection validation completed",
            deploymentMode=mode,
            keyVaultObjectMetadataVerified=list(KEY_VAULT_OBJECTS),
            rollbackOnFailure=True,
            rollbackScope="deployment-spec-only",
        )
        return 0

    mutated = False
    try:
        patch_deployment(patch)
        mutated = True
        readiness = wait_for_ready()
        emit(
            "NOT_EVIDENCED",
            "Investec PB secret projection activated and verified",
            readiness=readiness,
            projectionVerifiedBy="deployment-exact-2-of-2-readiness",
        )
        return 0
    except Exception as error:
        rollback: dict[str, object] = {"attempted": mutated}
        if mutated:
            try:
                rollback.update(rollback_deployment(deployment))
                rollback["completed"] = True
            except Exception as rollback_error:
                rollback["completed"] = False
                rollback["error"] = str(rollback_error)
        emit("FAILED", str(error), rollback=rollback)
        return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("REJECTED", str(error))
        raise SystemExit(2) from error
