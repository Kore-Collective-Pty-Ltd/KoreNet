"""Validate exact crypto ingress ownership changes without executing them."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import re
from typing import Any

REVISION = "c0d0a95f8d29f2bacac6f62ab0a03c3108831504"
APPLICATION_UID = "f941d587-3024-4fe9-9067-a4d07d2aedd6"
CHART_SHA256 = "76ece8a4958ffc8d256834a4d0cef95eea201a05b9de4ba07c628959a65bfbf6"
COMPONENTS = ("crypto", "cryptohost", "cryptohostservice")
VALUE_FILES = [
    "values.yaml", "values-prod.yaml", "values-prod-tls.yaml",
    "values-prod-endpoints.yaml", "values-eastus.yaml",
]
ARGO_TARGETS = {f"korenet-akskoreneet-{name}" for name in COMPONENTS}


class PlanError(ValueError):
    pass


def fingerprint(value: Any) -> str:
    return hashlib.sha256(json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")).hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise PlanError(message)


def disabled_application(application: dict[str, Any]) -> dict[str, Any]:
    metadata = application.get("metadata", {})
    require(metadata.get("name") == "korenet-akskoreneet" and
            metadata.get("namespace") == "argocd" and
            metadata.get("uid") == APPLICATION_UID and
            bool(metadata.get("resourceVersion")) and
            not metadata.get("deletionTimestamp"), "Application identity mismatch")
    spec = application.get("spec", {})
    require(not spec.get("sources"), "Multi-source application is outside scope")
    require(not application.get("operation") and application.get("status", {}).get(
        "operationState", {}).get("phase") not in ("Running", "Terminating"),
        "Argo operation is in progress")
    source = spec.get("source", {})
    require(source.get("repoURL") == "https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git"
            and source.get("targetRevision") == REVISION and
            source.get("path") == "Infrastructure/helm/korenet-umbrella",
            "Argo source changed")
    require(spec.get("destination") == {
        "namespace": "korenet", "server": "https://kubernetes.default.svc",
    }, "Argo destination changed")
    require(application.get("status", {}).get("sync", {}).get("revision") == REVISION,
            "Argo observed revision mismatch")
    require(application.get("status", {}).get("sync", {}).get("status") == "Synced" and
            application.get("status", {}).get("health", {}).get("status") == "Healthy",
            "Argo must be healthy and converged before changing its source")
    resources = application.get("status", {}).get("resources")
    require(isinstance(resources, list) and bool(resources) and all(
        isinstance(item, dict) and item.get("status") == "Synced" and
        not item.get("requiresPruning") for item in resources
    ), "Unrelated or unknown Argo resource drift prevents a scoped change")
    helm = source.get("helm", {})
    require(helm.get("valueFiles") == VALUE_FILES and not helm.get("values") and
            not helm.get("valuesObject") and not helm.get("fileParameters"),
            "Unreviewed Helm value source")
    require(helm.get("releaseName", "korenet-akskoreneet") == "korenet-akskoreneet",
            "Argo release name changed")
    parameters = helm.get("parameters", [])
    require(isinstance(parameters, list) and all(isinstance(item, dict) and
            isinstance(item.get("name"), str) for item in parameters),
            "Malformed Helm parameters")
    names = [item["name"] for item in parameters]
    require(len(names) == len(set(names)), "Duplicate Helm parameters")
    targets = {f"{name}.ingress.enabled" for name in COMPONENTS}
    require(not targets.intersection(names), "Crypto overrides already exist; refresh plan")
    desired = deepcopy(application)
    desired["spec"]["source"]["helm"]["parameters"] = [
        *deepcopy(parameters),
        *({"name": f"{name}.ingress.enabled", "value": "false"} for name in COMPONENTS),
    ]
    return desired


def manifest_map(documents: list[dict[str, Any]]) -> dict[tuple[str, str, str, str], dict[str, Any]]:
    result = {}
    for document in documents:
        require(isinstance(document, dict), "Malformed manifest")
        metadata = document.get("metadata", {})
        identity = (document.get("apiVersion"), document.get("kind"),
                    metadata.get("namespace", "korenet"), metadata.get("name"))
        require(all(isinstance(value, str) and value for value in identity),
                "Manifest identity missing")
        require(identity not in result, "Duplicate rendered resource")
        result[identity] = document
    require(bool(result), "Empty baseline or candidate render")
    return result


def verify_omissions(before: list[dict[str, Any]], after: list[dict[str, Any]],
                     names: set[str]) -> None:
    baseline, candidate = manifest_map(before), manifest_map(after)
    expected = {("networking.k8s.io/v1", "Ingress", "korenet", name) for name in names}
    require(set(baseline) - set(candidate) == expected, "Unexpected render omissions")
    require(not set(candidate) - set(baseline), "Unexpected render additions")
    require(all(baseline[identity] == document for identity, document in candidate.items()),
            "Retained rendered resource changed")


def build_plan(application: dict[str, Any], argo_before: list[dict[str, Any]],
               argo_after: list[dict[str, Any]], release: dict[str, Any],
               release_manifest: list[dict[str, Any]], helm_before: list[dict[str, Any]],
               helm_after: list[dict[str, Any]], chart: bytes,
               expected_chart_sha256: str) -> dict[str, Any]:
    desired = disabled_application(application)
    verify_omissions(argo_before, argo_after, ARGO_TARGETS)
    require(release.get("name") == "cryptohostservice" and
            release.get("namespace") == "korenet" and release.get("revision") == 2 and
            release.get("status") == "deployed" and
            release.get("chart") == "cryptohostservice" and
            release.get("version") == "7.7.7", "Standalone Helm release changed")
    require(isinstance(expected_chart_sha256, str) and
            re.fullmatch(r"[a-f0-9]{64}", expected_chart_sha256) is not None and
            expected_chart_sha256 == CHART_SHA256 and
            bool(chart) and hashlib.sha256(chart).hexdigest() == expected_chart_sha256,
            "Reviewed chart artifact hash mismatch")
    require(manifest_map(release_manifest) == manifest_map(helm_before),
            "Chart baseline does not reproduce installed release manifest")
    verify_omissions(helm_before, helm_after, {"cryptohostservice"})
    metadata = application["metadata"]
    return {
        "status": "VALIDATED_PLAN_ONLY",
        "executionAuthorityGranted": False,
        "snapshotSha256": fingerprint({"application": application, "release": release,
                                       "releaseManifest": release_manifest}),
        "argoPatch": [
            {"op": "test", "path": "/metadata/uid", "value": metadata["uid"]},
            {"op": "test", "path": "/metadata/resourceVersion", "value": metadata["resourceVersion"]},
            {"op": "test", "path": "/spec", "value": application["spec"]},
            {"op": "add", "path": "/spec/source/helm/parameters",
             "value": desired["spec"]["source"]["helm"]["parameters"]},
        ],
        "helmChartSha256": expected_chart_sha256,
        "helmOverride": {"ingress": {"enabled": False}},
        "retireArgoIngresses": sorted(ARGO_TARGETS),
        "retireHelmIngress": "cryptohostservice",
    }