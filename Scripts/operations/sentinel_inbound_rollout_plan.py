"""Offline exact-target image planning; no execution or registration surface."""

from __future__ import annotations

import copy
import hashlib
import json
import re
from typing import Any

NAMESPACE = "korenet"
CONTEXT = "akskoreneet"
DEPLOYMENT = "korenet-akskoreneet-sentinel-inbound-worker"
CONTAINER = "sentinel-inbound-worker"
IMAGE_PATTERN = re.compile(
    r"korenetsacr\.azurecr\.io/sentinel-inbound-worker@sha256:[a-f0-9]{64}"
)


def spec_digest(spec: dict[str, Any]) -> str:
    encoded = json.dumps(
        spec, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _baseline(deployment: dict[str, Any]) -> tuple[str, str, dict[str, Any], int]:
    metadata = deployment.get("metadata", {})
    if (
        deployment.get("apiVersion") != "apps/v1"
        or deployment.get("kind") != "Deployment"
        or metadata.get("name") != DEPLOYMENT
        or metadata.get("namespace") != NAMESPACE
        or metadata.get("deletionTimestamp")
    ):
        raise ValueError("Unexpected deployment identity or deleting target")
    uid = metadata.get("uid")
    version = metadata.get("resourceVersion")
    if (
        not isinstance(uid, str)
        or not uid
        or not isinstance(version, str)
        or not version
    ):
        raise ValueError("Deployment UID and resourceVersion are required")
    spec = deployment["spec"]
    replicas = spec.get("replicas")
    if type(replicas) is not int or replicas <= 0 or spec.get("paused", False):
        raise ValueError("Target must be active, unpaused and already scaled")
    containers = spec["template"]["spec"]["containers"]
    names = [container["name"] for container in containers]
    if len(set(names)) != len(names) or names.count(CONTAINER) != 1:
        raise ValueError("Target container must be unique")
    index = names.index(CONTAINER)
    if (
        not isinstance(containers[index].get("image"), str)
        or not containers[index]["image"]
    ):
        raise ValueError("Baseline image is required")
    return uid, version, spec, index


def build_plan(
    deployment: dict[str, Any],
    *,
    image: str,
    expected_uid: str,
    expected_spec_sha256: str,
    source_commit: str,
    correlation_id: str,
) -> dict[str, Any]:
    uid, version, spec, index = _baseline(deployment)
    if not isinstance(image, str) or not IMAGE_PATTERN.fullmatch(image):
        raise ValueError("Only an immutable Sentinel inbound image is permitted")
    if not re.fullmatch(r"[a-f0-9]{40}", source_commit):
        raise ValueError("An immutable source commit is required")
    if not re.fullmatch(
        r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}", correlation_id
    ):
        raise ValueError("A correlation UUID is required")
    if uid != expected_uid or spec_digest(spec) != expected_spec_sha256:
        raise ValueError("Expected baseline does not match the observed deployment")
    container = spec["template"]["spec"]["containers"][index]
    probe = container.get("readinessProbe")
    handlers = ("exec", "httpGet", "tcpSocket", "grpc")
    if (
        not isinstance(probe, dict)
        or sum(handler in probe for handler in handlers) != 1
        or not all(
            isinstance(probe[handler], dict) and probe[handler]
            for handler in handlers
            if handler in probe
        )
    ):
        raise ValueError("Meaningful worker readiness must be independently provided")
    candidate_spec = copy.deepcopy(spec)
    candidate_spec["template"]["spec"]["containers"][index]["image"] = image
    image_path = f"/spec/template/spec/containers/{index}/image"
    patch = [
        {"op": "test", "path": "/metadata/uid", "value": uid},
        {"op": "test", "path": "/metadata/resourceVersion", "value": version},
        {"op": "test", "path": "/spec", "value": copy.deepcopy(spec)},
        {"op": "replace", "path": image_path, "value": image},
    ]
    return {
        "status": "REVIEW_REQUIRED",
        "execute": False,
        "executionAuthorityGranted": False,
        "registered": False,
        "runtimeTransportImplemented": False,
        "evidenceIndependentlyVerified": False,
        "context": CONTEXT,
        "correlationId": correlation_id,
        "sourceCommit": source_commit,
        "namespace": NAMESPACE,
        "deployment": DEPLOYMENT,
        "expectedUid": uid,
        "baselineSpecSha256": spec_digest(spec),
        "candidateSpecSha256": spec_digest(candidate_spec),
        "baselineSpec": copy.deepcopy(spec),
        "candidateSpec": candidate_spec,
        "patch": patch,
        "requiredExecutionEvidence": [
            "registered-reviewed-executor-path",
            "exact-human-confirmation-and-parameter-bound-signed-approval",
            "passing-pnr-preflight-and-clear-kill-switch",
            "fresh-executor-authenticated-baseline",
            "approved-argo-maintenance-with-no-active-reconciliation",
            "independently-reviewed-worker-readiness-and-image-provenance",
            "durable-audit-before-mutation-and-correlated-error-alerts",
            "owned-replicaset-pod-digest-and-readiness-verification",
            "reviewed-desired-state-before-separately-approved-argo-restoration",
        ],
    }


def rollback_patch(
    plan: dict[str, Any], current: dict[str, Any]
) -> list[dict[str, Any]]:
    uid, version, spec, index = _baseline(current)
    baseline = plan["baselineSpec"]
    candidate = plan["candidateSpec"]
    if (
        plan.get("context") != CONTEXT
        or plan.get("namespace") != NAMESPACE
        or plan.get("deployment") != DEPLOYMENT
        or uid != plan["expectedUid"]
        or spec_digest(baseline) != plan["baselineSpecSha256"]
        or spec_digest(candidate) != plan["candidateSpecSha256"]
        or spec != candidate
    ):
        raise ValueError("Rollback blocked by changed identity, plan or live spec")
    restored = copy.deepcopy(candidate)
    old_image = baseline["template"]["spec"]["containers"][index]["image"]
    restored["template"]["spec"]["containers"][index]["image"] = old_image
    if restored != baseline:
        raise ValueError("Rollback would change fields other than the target image")
    return [
        {"op": "test", "path": "/metadata/uid", "value": uid},
        {"op": "test", "path": "/metadata/resourceVersion", "value": version},
        {"op": "test", "path": "/spec", "value": copy.deepcopy(candidate)},
        {
            "op": "replace",
            "path": f"/spec/template/spec/containers/{index}/image",
            "value": old_image,
        },
    ]
