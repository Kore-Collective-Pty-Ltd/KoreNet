"""Fixed-target Go-Live MCP rollout; invoked only through the governed executor."""

from __future__ import annotations

import json
import os
import re
import subprocess
import urllib.request
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

RUNBOOK_ID = "RB-MCP-GOLIVE-ROLLOUT-001"
NAMESPACE = "korenet-copilot"
DEPLOYMENT = "mcp-golive"
CONTAINER = "mcp-golive"
ORIGIN = "https://mcp-golive.korenet.cloud"
IMAGE = re.compile(r"korenetsacr\.azurecr\.io/mcp/golive@sha256:[a-f0-9]{64}")
BASELINE_IMAGE = re.compile(
    r"korenetsacr\.azurecr\.io/mcp/golive(?::[A-Za-z0-9_.-]+)?@sha256:[a-f0-9]{64}"
)
REQUIRED_TOOLS = {
    "golive.getGoLiveReadiness",
    "golive.getDeploymentStatus",
    "golive.getRolloutHealth",
    "golive.proposeRolloutRunbook",
}


def command(*arguments: str) -> str:
    context = os.environ.get("KORENET_KUBE_CONTEXT", "").strip()
    prefix = ["kubectl", "--context", context] if context else ["kubectl"]
    result = subprocess.run(
        [*prefix, *arguments], capture_output=True, text=True, timeout=360
    )
    if result.returncode:
        raise RuntimeError(
            "Go-Live MCP Kubernetes operation failed; reconcile deployment state"
        )
    return result.stdout


def current_deployment() -> dict[str, Any]:
    return json.loads(
        command("get", "deployment", DEPLOYMENT, "-n", NAMESPACE, "-o", "json")
    )


def container_index(deployment: dict[str, Any]) -> int:
    containers = deployment["spec"]["template"]["spec"]["containers"]
    matches = [
        index
        for index, container in enumerate(containers)
        if container["name"] == CONTAINER
    ]
    if len(matches) != 1:
        raise ValueError("Expected exactly one Go-Live MCP container")
    return matches[0]


def container_image(deployment: dict[str, Any]) -> str:
    return deployment["spec"]["template"]["spec"]["containers"][
        container_index(deployment)
    ]["image"]


def validate(parameters: dict[str, Any]) -> None:
    required = {
        "image",
        "sourceSha",
        "verificationReceiptSha256",
        "expectedCurrentImage",
        "expectedDeploymentUid",
        "expectedGeneration",
        "executionIntentObject",
    }
    if not isinstance(parameters, dict) or not required <= parameters.keys():
        raise ValueError("Required Go-Live MCP rollout parameters are missing")
    if parameters.keys() - (required | {"execute"}):
        raise ValueError("Unsupported Go-Live MCP rollout parameters")
    for field, pattern in (
        ("image", IMAGE),
        ("expectedCurrentImage", BASELINE_IMAGE),
        ("sourceSha", re.compile(r"[a-f0-9]{40}")),
        ("verificationReceiptSha256", re.compile(r"[a-f0-9]{64}")),
    ):
        if not isinstance(parameters[field], str) or not pattern.fullmatch(
            parameters[field]
        ):
            raise ValueError(f"Invalid {field}")
    if not isinstance(parameters["expectedDeploymentUid"], str):
        raise ValueError("Deployment UID is required")
    if UUID(parameters["expectedDeploymentUid"]).version != 4:
        raise ValueError("Deployment UID must be UUID v4")
    if (
        type(parameters["expectedGeneration"]) is not int
        or parameters["expectedGeneration"] < 1
    ):
        raise ValueError("Positive deployment generation is required")
    if type(parameters.get("execute", False)) is not bool:
        raise ValueError("execute must be a boolean")
    intent = parameters["executionIntentObject"]
    expected = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": "ROLLOUT_MCP_GOLIVE_IMAGE",
        "movesMoney": False,
        "setsCustomerVisible": True,
    }
    if not isinstance(intent, dict) or set(intent) != set(expected):
        raise ValueError("Explicit Go-Live MCP-only execution intent required")
    if (
        intent["runbookId"] != RUNBOOK_ID
        or intent["requestedAction"] != expected["requestedAction"]
        or intent["movesMoney"] is not False
        or intent["setsCustomerVisible"] is not True
    ):
        raise ValueError("Go-Live MCP rollout execution intent mismatch")


def assert_identity(parameters: dict[str, Any], deployment: dict[str, Any]) -> None:
    metadata = deployment["metadata"]
    if (
        metadata["name"] != DEPLOYMENT
        or metadata["namespace"] != NAMESPACE
        or metadata["uid"] != parameters["expectedDeploymentUid"]
    ):
        raise ValueError("Go-Live MCP deployment identity changed")
    if metadata.get("labels", {}).get("argocd.argoproj.io/instance") or metadata.get(
        "annotations", {}
    ).get("argocd.argoproj.io/tracking-id"):
        raise ValueError(
            "GitOps-managed Go-Live MCP requires an approved GitOps rollout"
        )
    container_index(deployment)


def assert_healthy(deployment: dict[str, Any]) -> None:
    desired = deployment["spec"].get("replicas", 1)
    status = deployment.get("status", {})
    if type(desired) is not int or desired < 1:
        raise ValueError("Go-Live MCP deployment has no active replicas")
    if status.get("observedGeneration") != deployment["metadata"]["generation"]:
        raise ValueError("Go-Live MCP deployment generation is not observed")
    if any(
        status.get(field) != desired
        for field in (
            "replicas",
            "readyReplicas",
            "updatedReplicas",
            "availableReplicas",
        )
    ):
        raise ValueError("Go-Live MCP replicas are not fully healthy")


def patch_image(deployment: dict[str, Any], image: str) -> None:
    metadata = deployment["metadata"]
    index = container_index(deployment)
    image_path = f"/spec/template/spec/containers/{index}/image"
    patch = [
        {"op": "test", "path": f"/metadata/{field}", "value": metadata[field]}
        for field in ("uid", "resourceVersion", "generation")
    ]
    patch.extend(
        [
            {
                "op": "test",
                "path": f"/spec/template/spec/containers/{index}/name",
                "value": CONTAINER,
            },
            {"op": "test", "path": image_path, "value": container_image(deployment)},
            {"op": "replace", "path": image_path, "value": image},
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
        json.dumps(patch),
    )


def verify_rollout(parameters: dict[str, Any], image: str, generation: int) -> None:
    command(
        "rollout",
        "status",
        f"deployment/{DEPLOYMENT}",
        "-n",
        NAMESPACE,
        "--timeout=300s",
    )
    deployment = current_deployment()
    assert_identity(parameters, deployment)
    if (
        container_image(deployment) != image
        or deployment["metadata"]["generation"] != generation
    ):
        raise ValueError("Go-Live MCP deployment changed during verification")
    assert_healthy(deployment)


def read_http(path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    headers = {
        "Accept": "application/json, text/event-stream",
        "x-correlation-id": os.environ.get("KORENET_CORRELATION_ID", ""),
    }
    request = urllib.request.Request(ORIGIN + path, headers=headers)
    if body is not None:
        request.data = json.dumps(body).encode("utf-8")
        request.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(request, timeout=20) as response:
        if response.status != 200 or response.headers.get("Mcp-Session-Id"):
            raise RuntimeError("Go-Live MCP public health/protocol response mismatch")
        raw = response.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise RuntimeError("Go-Live MCP health/protocol response exceeded limit")
        if "text/event-stream" in response.headers.get("Content-Type", ""):
            messages = [
                json.loads(line[5:].strip())
                for line in raw.decode("utf-8").splitlines()
                if line.startswith("data:")
            ]
            if len(messages) != 1:
                raise RuntimeError("Go-Live MCP protocol response count mismatch")
            result = messages[0]
        else:
            result = json.loads(raw)
        if not isinstance(result, dict):
            raise RuntimeError("Go-Live MCP health/protocol response is not an object")
        return result


def verify_public() -> None:
    if read_http("/health").get("status") != "healthy":
        raise RuntimeError("Go-Live MCP public liveness failed")
    if read_http("/readyz").get("status") != "ready":
        raise RuntimeError("Go-Live MCP public readiness failed")
    initialized = read_http(
        "/mcp",
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": RUNBOOK_ID, "version": "1.0.0"},
            },
        },
    )
    if (
        initialized.get("id") != 1
        or initialized.get("result", {}).get("serverInfo", {}).get("name")
        != "mcp-golive-server"
    ):
        raise RuntimeError("Go-Live MCP initialization failed")
    catalog = read_http(
        "/mcp", {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
    )
    tools = catalog.get("result", {}).get("tools", [])
    if (
        catalog.get("id") != 2
        or not isinstance(tools, list)
        or not REQUIRED_TOOLS <= {tool.get("name") for tool in tools}
    ):
        raise RuntimeError("Go-Live MCP stateless tool discovery failed")


def rollout(parameters: dict[str, Any]) -> dict[str, Any]:
    validate(parameters)
    baseline = current_deployment()
    assert_identity(parameters, baseline)
    assert_healthy(baseline)
    generation = parameters["expectedGeneration"]
    already_applied = (
        container_image(baseline) == parameters["image"]
        and baseline["metadata"]["generation"] == generation + 1
    )
    if not already_applied and (
        container_image(baseline) != parameters["expectedCurrentImage"]
        or baseline["metadata"]["generation"] != generation
    ):
        raise ValueError("Go-Live MCP baseline image or generation changed")
    if not parameters.get("execute", False):
        return {"status": "DRY_RUN_VALIDATED", "executed": False}
    if already_applied or parameters["image"] == parameters["expectedCurrentImage"]:
        verify_public()
        return {"status": "ALREADY_CURRENT", "executed": False}
    try:
        patch_image(baseline, parameters["image"])
        verify_rollout(parameters, parameters["image"], generation + 1)
        verify_public()
    except Exception as failure:
        restored = False
        try:
            observed = current_deployment()
            assert_identity(parameters, observed)
            if (
                container_image(observed) == parameters["expectedCurrentImage"]
                and observed["metadata"]["generation"] == generation
            ):
                assert_healthy(observed)
            else:
                if (
                    container_image(observed) != parameters["image"]
                    or observed["metadata"]["generation"] != generation + 1
                ):
                    raise ValueError("Concurrent Go-Live MCP change prevents rollback")
                patch_image(observed, parameters["expectedCurrentImage"])
                verify_rollout(
                    parameters, parameters["expectedCurrentImage"], generation + 2
                )
                restored = True
        except Exception as rollback_failure:
            raise RuntimeError(
                "Go-Live MCP rollout failed; reconcile rollback state before retry"
            ) from rollback_failure
        outcome = "previous image restored" if restored else "baseline unchanged"
        raise RuntimeError(f"Go-Live MCP rollout failed; {outcome}") from failure
    return {
        "status": "ROLLED_OUT",
        "executed": True,
        "statelessDiscoveryVerified": True,
    }


def main() -> int:
    correlation = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        if UUID(correlation).version != 4:
            raise ValueError("UUID v4 correlation required")
        if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise ValueError("Go-Live MCP runbook identity mismatch")
        if (
            os.environ.get("KORENET_CONFIRMATION_PHRASE")
            != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
        ):
            raise ValueError("Go-Live MCP confirmation phrase mismatch")
        result = rollout(json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")))
    except Exception as failure:
        result = {
            "status": "FAILED",
            "errorCode": "GOLIVE_MCP_ROLLOUT_FAILED",
            "errorType": type(failure).__name__,
            "requiresStateReconciliation": True,
            "reason": (
                str(failure)
                if isinstance(failure, (ValueError, RuntimeError))
                else "Go-Live MCP rollout failed; inspect correlated diagnostics"
            ),
        }
    print(
        json.dumps(
            {
                "eventType": "mcp.golive.rollout",
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation,
                "causationId": correlation,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": RUNBOOK_ID,
                "severity": "HIGH" if result["status"] == "FAILED" else "LOW",
                "errorTopic": "korenet-infrastructure-errors",
                "movesMoney": False,
                **result,
            }
        )
    )
    return 1 if result["status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
