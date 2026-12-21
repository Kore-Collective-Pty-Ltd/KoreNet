# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Fixed existing-Bob CSI projection operation, invoked only by the executor."""

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from uuid import UUID

import yaml

RUNBOOK_ID = "RB-BOB-EXECUTOR-KEYVAULT-MOUNT-001"
NAMESPACE = "korenet-copilot"
DEPLOYMENT = "mcp-bob"
CONTAINER = "mcp-bob"
SPC_NAME = "mcp-bob-executor-keyvault"
SERVICE_ACCOUNT = "mcp-korenet-sa"
CLIENT_ID = "fa3e9230-7400-47f2-8026-4588331f4689"
ARTIFACTS = {
    "spcSha256": (
        "deploy/k8s/mcp-bob/executor-keyvault.proposal.yaml",
        "4da41cbff080f0c80a30430e8d24f2722db866a945494b34d27b261e074c213d",
    ),
    "patchSha256": (
        "deploy/k8s/mcp-bob/executor-keyvault.deployment.proposal.yaml",
        "2f20c55c44796e51f35fdee72c6f8b4ff717f9632bda94ff7b8199da6be8f507",
    ),
}
INTENT = {
    "runbookId": RUNBOOK_ID,
    "requestedAction": "MOUNT_EXISTING_BOB_EXECUTOR_KEYVAULT_IDENTITY",
    "movesMoney": False,
    "setsCustomerVisible": False,
}


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def command(*args, input_text=None):
    try:
        result = subprocess.run(
            ["kubectl", "--request-timeout=20s", *args],
            input=input_text,
            text=True,
            capture_output=True,
            timeout=660,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError(
            "Bob configuration operation timed out; reconcile server state"
        ) from None
    if result.returncode:
        raise RuntimeError(
            "Bob configuration Kubernetes operation failed; output withheld"
        )
    return result.stdout


def current_deployment():
    return json.loads(
        command("get", "deployment", DEPLOYMENT, "-n", NAMESPACE, "-o", "json")
    )


def validate(parameters, root):
    required = {
        "expectedDeploymentUid",
        "expectedGeneration",
        "expectedSpecSha256",
        "expectedCurrentImage",
        "spcSha256",
        "patchSha256",
        "executionIntentObject",
    }
    if (
        not isinstance(parameters, dict)
        or not required <= parameters.keys()
        or parameters.keys() - (required | {"execute"})
    ):
        raise ValueError("Exact Bob mount parameter contract required")
    UUID(parameters["expectedDeploymentUid"])
    if (
        type(parameters["expectedGeneration"]) is not int
        or parameters["expectedGeneration"] < 1
    ):
        raise ValueError("Positive expected generation required")
    if not isinstance(parameters["expectedSpecSha256"], str) or not re.fullmatch(
        r"[a-f0-9]{64}", parameters["expectedSpecSha256"]
    ):
        raise ValueError("Expected full deployment spec hash required")
    if not isinstance(parameters["expectedCurrentImage"], str) or not re.fullmatch(
        r"korenetsacr\.azurecr\.io/mcp/bob@sha256:[a-f0-9]{64}",
        parameters["expectedCurrentImage"],
    ):
        raise ValueError("Immutable Bob baseline image required")
    if type(parameters.get("execute", False)) is not bool:
        raise ValueError("execute must be boolean")
    intent = parameters["executionIntentObject"]
    if not isinstance(intent, dict) or set(intent) != set(INTENT):
        raise ValueError("Exact non-financial mount intent required")
    if any(type(intent[k]) is not type(v) or intent[k] != v for k, v in INTENT.items()):
        raise ValueError("Mount intent mismatch")
    documents = []
    for field, (relative, approved_hash) in ARTIFACTS.items():
        raw = (root / relative).read_bytes()
        if (
            parameters[field] != approved_hash
            or hashlib.sha256(raw).hexdigest() != approved_hash
        ):
            raise ValueError("Reviewed Bob projection artifact checksum mismatch")
        documents.append(yaml.safe_load(raw))
    return documents


def assert_identity(item, parameters):
    metadata = item["metadata"]
    if (
        metadata["name"] != DEPLOYMENT
        or metadata["namespace"] != NAMESPACE
        or metadata["uid"] != parameters["expectedDeploymentUid"]
    ):
        raise ValueError("Bob deployment identity changed")
    if metadata.get("labels", {}).get("argocd.argoproj.io/instance") or metadata.get(
        "annotations", {}
    ).get("argocd.argoproj.io/tracking-id"):
        raise ValueError(
            "GitOps-managed Bob requires approved GitOps configuration path"
        )
    pod = item["spec"]["template"]["spec"]
    if pod.get("serviceAccountName") != SERVICE_ACCOUNT:
        raise ValueError("Existing Bob Workload Identity binding differs")
    matches = [
        i
        for i, container in enumerate(pod["containers"])
        if container["name"] == CONTAINER
    ]
    if len(matches) != 1:
        raise ValueError("Expected exactly one Bob container")
    return matches[0]


def assert_healthy(item):
    desired = item["spec"].get("replicas")
    status = item.get("status", {})
    if (
        type(desired) is not int
        or desired < 1
        or status.get("observedGeneration") != item["metadata"]["generation"]
    ):
        raise ValueError("Bob baseline is not observed and active")
    if any(
        status.get(field) != desired
        for field in (
            "replicas",
            "updatedReplicas",
            "readyReplicas",
            "availableReplicas",
        )
    ):
        raise ValueError("Bob replicas are not fully converged")


def merge_named(existing, updates):
    names = [entry["name"] for entry in existing]
    if len(set(names)) != len(names):
        raise ValueError("Duplicate named Bob configuration")
    updates_by_name = {entry["name"]: entry for entry in updates}
    return [
        deepcopy(updates_by_name.pop(entry["name"], entry)) for entry in existing
    ] + list(deepcopy(updates_by_name).values())


def desired_spec(original, patch, index):
    spec = deepcopy(original["spec"])
    template = spec["template"]
    template.setdefault("metadata", {}).setdefault("labels", {}).update(
        patch["spec"]["template"]["metadata"]["labels"]
    )
    pod = template["spec"]
    additions = patch["spec"]["template"]["spec"]
    for field in ("volumes",):
        for entry in pod.get(field, []):
            candidate = next(
                (new for new in additions[field] if new["name"] == entry["name"]), None
            )
            if candidate is not None and candidate != entry:
                raise ValueError(
                    "Existing credential volume differs; overwrite refused"
                )
        pod[field] = merge_named(pod.get(field, []), additions[field])
    container = pod["containers"][index]
    updates = additions["containers"][0]
    for mount in container.get("volumeMounts", []):
        candidate = next(
            (new for new in updates["volumeMounts"] if new["name"] == mount["name"]),
            None,
        )
        if candidate is not None and candidate != mount:
            raise ValueError("Existing credential mount differs; overwrite refused")
    container["env"] = merge_named(container.get("env", []), updates["env"])
    container["volumeMounts"] = merge_named(
        container.get("volumeMounts", []), updates["volumeMounts"]
    )
    return spec


def patch_spec(item, spec):
    operations = [
        {"op": "test", "path": f"/metadata/{field}", "value": item["metadata"][field]}
        for field in ("uid", "resourceVersion", "generation")
    ]
    operations.extend(
        [
            {"op": "test", "path": "/spec", "value": item["spec"]},
            {"op": "replace", "path": "/spec", "value": spec},
        ]
    )
    command(
        "patch",
        "deployment",
        DEPLOYMENT,
        "-n",
        NAMESPACE,
        "--type=json",
        "-p",
        json.dumps(operations),
    )


def verify_spc(actual, expected):
    if (
        actual.get("kind") != "SecretProviderClass"
        or actual.get("apiVersion") != expected["apiVersion"]
    ):
        raise ValueError("Unexpected credential provider resource")
    if (
        actual["metadata"]["name"] != SPC_NAME
        or actual["metadata"]["namespace"] != NAMESPACE
        or actual["spec"] != expected["spec"]
    ):
        raise ValueError("Existing SecretProviderClass differs; overwrite refused")
    if actual["metadata"].get("deletionTimestamp"):
        raise ValueError("Credential provider is being deleted")


def verify_mount(parameters, expected_spec):
    command(
        "rollout",
        "status",
        f"deployment/{DEPLOYMENT}",
        "-n",
        NAMESPACE,
        "--timeout=600s",
    )
    current = current_deployment()
    assert_identity(current, parameters)
    assert_healthy(current)
    if current["spec"] != expected_spec:
        raise ValueError("Bob configuration changed during mount verification")
    return current


def execute(parameters, root):
    spc, patch = validate(parameters, root)
    original = current_deployment()
    index = assert_identity(original, parameters)
    assert_healthy(original)
    if (
        original["metadata"]["generation"] != parameters["expectedGeneration"]
        or digest(original["spec"]) != parameters["expectedSpecSha256"]
        or original["spec"]["template"]["spec"]["containers"][index]["image"]
        != parameters["expectedCurrentImage"]
    ):
        raise ValueError("Signed Bob baseline changed")
    account = json.loads(
        command("get", "serviceaccount", SERVICE_ACCOUNT, "-n", NAMESPACE, "-o", "json")
    )
    if (
        account["metadata"]
        .get("annotations", {})
        .get("azure.workload.identity/client-id")
        != CLIENT_ID
    ):
        raise ValueError("Workload Identity client ID changed")
    expected = desired_spec(original, patch, index)
    raw = command(
        "get",
        "secretproviderclass",
        SPC_NAME,
        "-n",
        NAMESPACE,
        "--ignore-not-found",
        "-o",
        "json",
    )
    if raw.strip():
        verify_spc(json.loads(raw), spc)
    if not parameters.get("execute", False):
        return {
            "status": "PREPARED",
            "productionChanged": False,
            "credentialValuesRead": False,
        }
    created = False
    try:
        if not raw.strip():
            command("create", "-f", "-", input_text=json.dumps(spc))
            created = True
        actual = json.loads(
            command(
                "get", "secretproviderclass", SPC_NAME, "-n", NAMESPACE, "-o", "json"
            )
        )
        verify_spc(actual, spc)
        if expected != original["spec"]:
            patch_spec(original, expected)
        verified = verify_mount(parameters, expected)
    except Exception as error:
        rollback = "NOT_ATTEMPTED"
        try:
            current = current_deployment()
            assert_identity(current, parameters)
            if current["spec"] == original["spec"]:
                assert_healthy(current)
                rollback = "ORIGINAL_VERIFIED"
            elif current["spec"] == expected:
                patch_spec(current, original["spec"])
                verify_mount(parameters, original["spec"])
                rollback = "VERIFIED"
            else:
                rollback = "REFUSED_CONCURRENT_CHANGE"
        except Exception as recovery:
            return {
                "status": "FAILED",
                "errorType": type(error).__name__,
                "rollback": "FAILED",
                "recoveryErrorType": type(recovery).__name__,
                "providerCreatedAndRetained": created,
            }
        return {
            "status": "FAILED",
            "errorType": type(error).__name__,
            "rollback": rollback,
            "providerCreatedAndRetained": created,
        }
    return {
        "status": "NOT_EVIDENCED",
        "configurationAppliedAndReplicasReady": True,
        "generation": verified["metadata"]["generation"],
        "providerCreated": created,
        "trustVerified": False,
        "credentialValuesRead": False,
        "nextRequiredVerification": "Independent Bob operationsReadiness for certificate/key validity, mTLS trust and bearer authorization; do not claim live trust from pod readiness",
    }


def main():
    correlation = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        UUID(correlation)
        if (
            os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID
            or os.environ.get("KORENET_CONFIRMATION_PHRASE")
            != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
        ):
            raise ValueError("Exact runbook identity and human confirmation required")
        if os.environ.get("RUNBOOK_ENABLE_BOB_EXECUTOR_KEYVAULT_MOUNT") != "true":
            raise ValueError(
                "Bob credential configuration adapter disabled pending reviewed registration"
            )
        result = execute(
            json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")),
            Path(os.environ.get("REPO_ROOT", "/app")),
        )
    except Exception as error:
        result = {
            "status": "FAILED",
            "errorType": type(error).__name__,
            "reason": str(error),
        }
    print(
        json.dumps(
            {
                "source": "runbook-executor",
                "eventType": "bob.executor.keyvault.mount",
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation,
                "causationId": correlation,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "severity": "HIGH",
                **result,
            }
        ),
        flush=True,
    )
    return 1 if result["status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
