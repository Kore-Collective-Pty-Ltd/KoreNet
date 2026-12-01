"""Candidate Inspector Gadget rollout; invoke only through the approved executor."""

from __future__ import annotations

import json
import os
import re
import subprocess
import urllib.request
import uuid
from datetime import datetime, timezone

RUNBOOK_ID = "RB-INSPECTORGADGET-ROLLOUT-001"
NAMESPACE = "default"
DEPLOYMENT = "inspectorgadget"
CONTAINER = "inspectorgadget"
ORIGIN = "https://gadget.korenet.cloud"
IMAGE_PATTERN = re.compile(r"korenetsacr\.azurecr\.io/inspectorgadget@sha256:[a-f0-9]{64}")
REQUIRED_ROUTES = {
    "/api/v1/integration/benjii-prime/status": "get",
    "/api/v1/integration/benjii-prime/plan": "post",
}


def command(*arguments: str) -> str:
    context = os.environ.get("KORENET_KUBE_CONTEXT", "").strip()
    prefix = ["kubectl", "--context", context] if context else ["kubectl"]
    result = subprocess.run(
        [*prefix, *arguments], capture_output=True, text=True, timeout=360
    )
    if result.returncode:
        raise RuntimeError("Kubernetes operation failed")
    return result.stdout


def current_deployment() -> dict:
    return json.loads(command("get", "deployment", DEPLOYMENT, "-n", NAMESPACE, "-o", "json"))


def container_image(deployment: dict) -> str:
    containers = deployment["spec"]["template"]["spec"]["containers"]
    matches = [item["image"] for item in containers if item["name"] == CONTAINER]
    if len(matches) != 1:
        raise ValueError("Expected exactly one Inspector Gadget container")
    return matches[0]


def validate(parameters: dict) -> None:
    required = {"image", "expectedCurrentImage", "expectedDeploymentUid", "executionIntentObject"}
    if not isinstance(parameters, dict) or not required <= parameters.keys():
        raise ValueError("Required rollout parameters are missing")
    if parameters.keys() - (required | {"execute"}):
        raise ValueError("Unsupported rollout parameters")
    if not isinstance(parameters["image"], str) or not IMAGE_PATTERN.fullmatch(parameters["image"]):
        raise ValueError("An immutable Inspector Gadget ACR digest is required")
    if not isinstance(parameters["expectedCurrentImage"], str) or not parameters["expectedCurrentImage"]:
        raise ValueError("The exact rollback image is required")
    uuid.UUID(parameters["expectedDeploymentUid"])
    if type(parameters.get("execute", False)) is not bool:
        raise ValueError("execute must be a boolean")
    intent = parameters["executionIntentObject"]
    if not isinstance(intent, dict) or intent.get("runbookId") != RUNBOOK_ID:
        raise ValueError("Execution intent runbook mismatch")
    if intent.get("requestedAction") != "ROLLOUT_INSPECTORGADGET_IMAGE":
        raise ValueError("Execution intent action mismatch")
    if intent.get("movesMoney") is not False or intent.get("setsCustomerVisible") is not True:
        raise ValueError("Execution intent effect mismatch")


def preflight(parameters: dict, deployment: dict) -> None:
    if deployment["metadata"]["uid"] != parameters["expectedDeploymentUid"]:
        raise ValueError("Deployment identity changed")
    if container_image(deployment) != parameters["expectedCurrentImage"]:
        raise ValueError("Deployment image changed")
    metadata = deployment["metadata"]
    labels = metadata.get("labels", {})
    annotations = metadata.get("annotations", {})
    if labels.get("argocd.argoproj.io/instance") or annotations.get("argocd.argoproj.io/tracking-id"):
        raise ValueError("GitOps-managed deployment requires an approved GitOps rollout")
    status = deployment.get("status", {})
    desired = deployment["spec"].get("replicas", 1)
    if desired < 1 or any(status.get(field, 0) != desired for field in
                           ("readyReplicas", "updatedReplicas", "availableReplicas")):
        raise ValueError("Baseline replicas are not healthy")
    if status.get("observedGeneration", 0) < metadata["generation"]:
        raise ValueError("Baseline generation has not been observed")


def set_image(image: str) -> None:
    command("set", "image", f"deployment/{DEPLOYMENT}", f"{CONTAINER}={image}", "-n", NAMESPACE)


def verify_replicas(image: str) -> None:
    command("rollout", "status", f"deployment/{DEPLOYMENT}", "-n", NAMESPACE, "--timeout=300s")
    deployment = current_deployment()
    preflight({"expectedDeploymentUid": deployment["metadata"]["uid"], "expectedCurrentImage": image}, deployment)


def verify_routes() -> None:
    with urllib.request.urlopen(f"{ORIGIN}/health", timeout=20) as response:
        if response.status != 200:
            raise RuntimeError("Public health check failed")
    with urllib.request.urlopen(f"{ORIGIN}/swagger/v1/swagger.json", timeout=20) as response:
        schema = json.load(response)
    paths = schema.get("paths", {})
    for path, method in REQUIRED_ROUTES.items():
        if method not in paths.get(path, {}):
            raise RuntimeError("Deployed API is missing a canonical Benjii route")


def rollout(parameters: dict) -> dict:
    validate(parameters)
    preflight(parameters, current_deployment())
    if not parameters.get("execute", False):
        return {"status": "DRY_RUN_VALIDATED", "executed": False}
    preflight(parameters, current_deployment())
    try:
        set_image(parameters["image"])
        verify_replicas(parameters["image"])
        verify_routes()
    except Exception as failure:
        try:
            deployment = current_deployment()
            if deployment["metadata"]["uid"] != parameters["expectedDeploymentUid"]:
                raise RuntimeError("Cannot roll back a replacement deployment")
            if container_image(deployment) not in {parameters["image"], parameters["expectedCurrentImage"]}:
                raise RuntimeError("Cannot overwrite a concurrent image change")
            set_image(parameters["expectedCurrentImage"])
            verify_replicas(parameters["expectedCurrentImage"])
        except Exception as rollback_failure:
            raise RuntimeError("Rollout failed; rollback could not be verified") from rollback_failure
        raise RuntimeError("Rollout failed; previous image restored") from failure
    return {"status": "ROLLED_OUT", "executed": True, "routesVerified": list(REQUIRED_ROUTES)}


def main() -> int:
    correlation = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        uuid.UUID(correlation)
        if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise ValueError("Runbook identity mismatch")
        if os.environ.get("KORENET_CONFIRMATION_PHRASE") != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}":
            raise ValueError("Confirmation phrase mismatch")
        result = rollout(json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")))
    except Exception as failure:
        result = {"status": "FAILED", "reason": str(failure)}
    print(json.dumps({
        "eventType": "inspectorgadget.rollout", "runbookId": RUNBOOK_ID,
        "correlationId": correlation, "causationId": correlation,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "severity": "HIGH" if result["status"] == "FAILED" else "LOW",
        "source": RUNBOOK_ID, "errorTopic": "korenet-infrastructure-errors",
        **result,
    }))
    return 1 if result["status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())