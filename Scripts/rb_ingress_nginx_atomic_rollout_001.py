# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

"""Fixed-target shared ingress image rollout, for the approved executor only."""

from __future__ import annotations

import json
import os
import re
import subprocess
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

RUNBOOK_ID = "RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001"
NAMESPACE = "ingress-nginx"
DEPLOYMENT = "ingress-nginx-controller"
CONTAINER = "controller"
IMAGE = re.compile(
    r"korenetsacr\.azurecr\.io/ingress-nginx/controller@sha256:[a-f0-9]{64}"
)
BASE_IMAGE = re.compile(
    r"registry\.k8s\.io/ingress-nginx/controller(?::[A-Za-z0-9_.-]+)?(?:@sha256:[a-f0-9]{64})?|korenetsacr\.azurecr\.io/ingress-nginx/controller@sha256:[a-f0-9]{64}"
)
IMAGE_ID = re.compile(
    r"(?:registry\.k8s\.io|korenetsacr\.azurecr\.io)/ingress-nginx/controller@sha256:[a-f0-9]{64}"
)
EXPECTED_INTENT = {
    "runbookId": RUNBOOK_ID,
    "requestedAction": "ROLLOUT_SHARED_INGRESS_ATOMIC_CONFIG",
    "movesMoney": False,
    "setsCustomerVisible": True,
}
RELOAD_ERROR = re.compile(
    r"\[emerg\]|pread\(\) returned only|Error reloading NGINX|"
    r"nginx: configuration file .+ test failed|"
    r"nginx: \[error\].*(?:reload|configuration)",
    re.IGNORECASE,
)


def command(*args: str) -> str:
    try:
        result = subprocess.run(
            ["kubectl", "--request-timeout=20s", *args],
            capture_output=True,
            text=True,
            timeout=660,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError(
            "Ingress Kubernetes operation timed out; reconcile server state"
        ) from None
    if result.returncode != 0:
        raise RuntimeError(
            "Ingress Kubernetes operation failed; reconcile server state"
        )
    return result.stdout


def deployment() -> dict[str, Any]:
    return json.loads(
        command("get", "deployment", DEPLOYMENT, "-n", NAMESPACE, "-o", "json")
    )


def assert_permissions() -> None:
    # `can-i get pods/log` would check a pod NAMED "log"; subresources need --subresource.
    required = (
        ("get", f"deployments.apps/{DEPLOYMENT}"),
        ("watch", f"deployments.apps/{DEPLOYMENT}"),
        ("patch", f"deployments.apps/{DEPLOYMENT}"),
        ("list", "replicasets.apps"),
        ("list", "pods"),
        ("get", "pods"),
        ("get", "pods", "--subresource=log"),
        ("get", "pods", "--subresource=proxy"),
    )
    for verb, resource, *subresource in required:
        try:
            result = command(
                "auth", "can-i", verb, resource, *subresource, "-n", NAMESPACE
            )
        except RuntimeError:
            raise ValueError(
                f"Ingress permission not established: {verb} {resource} {' '.join(subresource)}; platform review required"
            ) from None
        if result.strip().lower() != "yes":
            raise ValueError(
                f"Ingress permission denied: {verb} {resource} {' '.join(subresource)}; platform review required"
            )


def container_index(item: dict[str, Any]) -> int:
    matches = [
        i
        for i, value in enumerate(item["spec"]["template"]["spec"]["containers"])
        if value["name"] == CONTAINER
    ]
    if len(matches) != 1:
        raise ValueError("Expected exactly one named ingress controller container")
    return matches[0]


def image_of(item: dict[str, Any]) -> str:
    return item["spec"]["template"]["spec"]["containers"][container_index(item)][
        "image"
    ]


def validate(parameters: dict[str, Any]) -> None:
    required = {
        "image",
        "expectedCurrentImage",
        "rollbackImage",
        "expectedDeploymentUid",
        "expectedGeneration",
        "verificationReceiptSha256",
        "executionIntentObject",
    }
    if not isinstance(parameters, dict) or not required <= parameters.keys():
        raise ValueError("Required fixed-target ingress rollout parameters missing")
    if parameters.keys() - (required | {"execute"}):
        raise ValueError("Unsupported ingress rollout parameter")
    for name, pattern in (
        ("image", IMAGE),
        ("expectedCurrentImage", BASE_IMAGE),
        ("rollbackImage", IMAGE_ID),
        ("verificationReceiptSha256", re.compile(r"[a-f0-9]{64}")),
    ):
        if not isinstance(parameters[name], str) or not pattern.fullmatch(
            parameters[name]
        ):
            raise ValueError(f"Invalid {name}")
    if not isinstance(parameters["expectedDeploymentUid"], str):
        raise ValueError("Deployment UID must be supplied")
    UUID(parameters["expectedDeploymentUid"])
    if (
        type(parameters["expectedGeneration"]) is not int
        or parameters["expectedGeneration"] < 1
    ):
        raise ValueError("Positive deployment generation required")
    if type(parameters.get("execute", False)) is not bool:
        raise ValueError("execute must be a boolean")
    intent = parameters["executionIntentObject"]
    if not isinstance(intent, dict) or set(intent) != set(EXPECTED_INTENT):
        raise ValueError("Explicit shared ingress-only intent required")
    for key, expected in EXPECTED_INTENT.items():
        if type(intent[key]) is not type(expected) or intent[key] != expected:
            raise ValueError("Shared ingress execution intent mismatch")


def assert_identity(item: dict[str, Any], parameters: dict[str, Any]) -> None:
    metadata = item["metadata"]
    if (
        metadata["namespace"] != NAMESPACE
        or metadata["name"] != DEPLOYMENT
        or metadata["uid"] != parameters["expectedDeploymentUid"]
    ):
        raise ValueError("Ingress deployment identity changed")
    if metadata.get("labels", {}).get("argocd.argoproj.io/instance") or metadata.get(
        "annotations", {}
    ).get("argocd.argoproj.io/tracking-id"):
        raise ValueError("GitOps-managed ingress requires the approved GitOps path")
    container_index(item)


def assert_healthy(item: dict[str, Any]) -> None:
    desired = item["spec"].get("replicas")
    if type(desired) is not int or desired < 2:
        raise ValueError("Shared ingress requires at least two active replicas")
    status = item.get("status", {})
    if status.get("observedGeneration") != item["metadata"]["generation"]:
        raise ValueError("Ingress deployment generation is not observed")
    if any(
        status.get(key) != desired
        for key in ("replicas", "readyReplicas", "updatedReplicas", "availableReplicas")
    ):
        raise ValueError("Shared ingress replicas are not fully healthy")


def owned_ready_pods(item: dict[str, Any], expected: str) -> list[dict[str, Any]]:
    sets = json.loads(command("get", "replicasets", "-n", NAMESPACE, "-o", "json"))
    owners = {
        entry["metadata"]["uid"]
        for entry in sets["items"]
        if any(
            owner.get("kind") == "Deployment"
            and owner.get("controller") is True
            and owner.get("uid") == item["metadata"]["uid"]
            for owner in entry["metadata"].get("ownerReferences", [])
        )
    }
    pods = json.loads(command("get", "pods", "-n", NAMESPACE, "-o", "json"))
    owned = [
        pod
        for pod in pods["items"]
        if not pod["metadata"].get("deletionTimestamp")
        and any(
            owner.get("kind") == "ReplicaSet"
            and owner.get("controller") is True
            and owner.get("uid") in owners
            for owner in pod["metadata"].get("ownerReferences", [])
        )
    ]
    if len(owned) != item["spec"]["replicas"]:
        raise ValueError("Owned ingress pod count differs from desired replicas")
    for pod in owned:
        if not any(
            c.get("type") == "Ready" and c.get("status") == "True"
            for c in pod.get("status", {}).get("conditions", [])
        ):
            raise ValueError("Owned ingress pod is not Ready")
        statuses = [
            c
            for c in pod["status"].get("containerStatuses", [])
            if c["name"] == CONTAINER
        ]
        if len(statuses) != 1:
            raise ValueError("Ingress pod container status is ambiguous")
        status = statuses[0]
        actual = status.get("imageID", "").removeprefix("docker-pullable://")
        if status.get("ready") is not True or actual != expected:
            raise ValueError(
                "Ingress owned Ready pod digest does not match approved image"
            )
    return owned


def verify_pod_health(pods: list[dict[str, Any]], since: str) -> None:
    for pod in pods:
        name = pod["metadata"]["name"]
        # API pod proxy is read-only; no exec/shell or secret retrieval.
        body = command(
            "get",
            "--raw",
            f"/api/v1/namespaces/{NAMESPACE}/pods/{name}:10254/proxy/healthz",
        )
        if body.strip().lower() != "ok":
            raise ValueError("Ingress replica health endpoint did not return ok")
        logs = command(
            "logs",
            name,
            "-n",
            NAMESPACE,
            "--container",
            CONTAINER,
            f"--since-time={since}",
        )
        if RELOAD_ERROR.search(logs):
            raise ValueError("NGINX parse/reload errors observed on an owned replica")


def image_patch(item: dict[str, Any], target: str) -> list[dict[str, Any]]:
    metadata = item["metadata"]
    index = container_index(item)
    return [
        *(
            {"op": "test", "path": f"/metadata/{field}", "value": metadata[field]}
            for field in ("uid", "resourceVersion", "generation")
        ),
        {"op": "test", "path": "/spec/template", "value": item["spec"]["template"]},
        {"op": "test", "path": "/spec", "value": item["spec"]},
        {
            "op": "replace",
            "path": f"/spec/template/spec/containers/{index}/image",
            "value": target,
        },
    ]


def apply_image(item: dict[str, Any], target: str) -> None:
    command(
        "patch",
        "deployment",
        DEPLOYMENT,
        "-n",
        NAMESPACE,
        "--type=json",
        "-p",
        json.dumps(image_patch(item, target)),
    )


def wait_rollout(
    parameters: dict[str, Any],
    expected_template: dict[str, Any],
    image: str,
    since: str,
) -> dict[str, Any]:
    command(
        "rollout",
        "status",
        f"deployment/{DEPLOYMENT}",
        "-n",
        NAMESPACE,
        "--timeout=600s",
    )
    current = deployment()
    assert_identity(current, parameters)
    if current["spec"]["template"] != expected_template:
        raise ValueError("Ingress template changed during verification")
    assert_healthy(current)
    pods = owned_ready_pods(current, image)
    verify_pod_health(pods, since)
    return {
        "generation": current["metadata"]["generation"],
        "podUids": [p["metadata"]["uid"] for p in pods],
        "image": image,
        "replicas": current["spec"]["replicas"],
    }


def execute(parameters: dict[str, Any]) -> dict[str, Any]:
    validate(parameters)
    assert_permissions()
    original = deployment()
    assert_identity(original, parameters)
    assert_healthy(original)
    if (
        image_of(original) != parameters["expectedCurrentImage"]
        or original["metadata"]["generation"] != parameters["expectedGeneration"]
    ):
        raise ValueError("Shared ingress baseline changed")
    owned_ready_pods(original, parameters["rollbackImage"])
    if not parameters.get("execute", False):
        return {
            "status": "PREPARED",
            "productionChanged": False,
            "namespace": NAMESPACE,
            "deployment": DEPLOYMENT,
            "targetImage": parameters["image"],
        }
    since = datetime.now(timezone.utc).isoformat()
    expected_template = deepcopy(original["spec"]["template"])
    expected_template["spec"]["containers"][container_index(original)]["image"] = (
        parameters["image"]
    )
    expected_spec = deepcopy(original["spec"])
    expected_spec["template"] = expected_template
    try:
        apply_image(original, parameters["image"])
        evidence = wait_rollout(
            parameters, expected_template, parameters["image"], since
        )
    except Exception as failure:
        rollback = "NOT_ATTEMPTED"
        try:
            current = deployment()
            assert_identity(current, parameters)
            if current["spec"] == original["spec"]:
                assert_healthy(current)
                owned_ready_pods(current, parameters["rollbackImage"])
                rollback = "ORIGINAL_VERIFIED"
            elif current["spec"] == expected_spec:
                apply_image(current, parameters["rollbackImage"])
                restored_template = deepcopy(original["spec"]["template"])
                restored_template["spec"]["containers"][container_index(original)][
                    "image"
                ] = parameters["rollbackImage"]
                wait_rollout(
                    parameters, restored_template, parameters["rollbackImage"], since
                )
                rollback = "VERIFIED"
            else:
                rollback = "REFUSED_CONCURRENT_CHANGE"
        except Exception as recovery:
            return {
                "status": "FAILED",
                "errorType": type(failure).__name__,
                "rollback": "FAILED",
                "recoveryErrorType": type(recovery).__name__,
            }
        return {
            "status": "FAILED",
            "errorType": type(failure).__name__,
            "rollback": rollback,
        }
    return {
        "status": "COMPLETED_LOCAL",
        "rollout": evidence,
        "routeRepairExecuted": False,
        "productionConfigAcceptanceFullyEstablished": False,
        "acceptanceLimitation": "Health and absence of sampled errors do not prove a new route reload; separate correlated callback acceptance is required",
    }


def main() -> int:
    correlation = os.environ.get("KORENET_CORRELATION_ID", "")
    result: dict[str, Any]
    try:
        UUID(correlation)
        if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise ValueError("Runbook identity mismatch")
        if (
            os.environ.get("KORENET_CONFIRMATION_PHRASE")
            != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
        ):
            raise ValueError("Exact operator confirmation required")
        # Deployment and registration of this adapter are separate reviewed operations.
        if os.environ.get("RUNBOOK_ENABLE_INGRESS_NGINX_ATOMIC_ROLLOUT") != "true":
            raise ValueError(
                "Shared ingress adapter is disabled pending reviewed registration"
            )
        result = execute(json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")))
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
                "eventType": "ingress.atomic.rollout",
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
