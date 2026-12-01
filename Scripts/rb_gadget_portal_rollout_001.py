"""Fixed-target Gadget web cutover candidate. Invoke only via the approved executor."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any

RUNBOOK_ID = "RB-GADGET-PORTAL-ROLLOUT-001"
ACTION = "ROLLOUT_GADGET_PORTAL_AND_HTTP_INGRESS"
NAMESPACE = "default"
DEPLOYMENT = CONTAINER = SERVICE = "gadget-portal"
INGRESS = "inspectorgadget"
HOST = "gadget.korenet.cloud"
ORIGIN = f"https://{HOST}"
APP_ROOT = "nginx.ingress.kubernetes.io/app-root"
APPROVED_IMAGE = (
    "korenetsacr.azurecr.io/gadget-portal@sha256:"
    "7e703fa08b94437067ba63c7898fd0f0f3f831fe3beb977ffd509b20a8d9ef26"
)
HASH_PATTERN = re.compile(r"[a-f0-9]{64}")
ROLLBACK_IMAGE_PATTERN = re.compile(
    r"korenetsacr\.azurecr\.io/gadget-portal(?::[A-Za-z0-9_.-]+)?@sha256:[a-f0-9]{64}"
)


class RunbookError(RuntimeError):
    pass


def fingerprint(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode()
    ).hexdigest()


def ingress_snapshot(resource: dict[str, Any]) -> dict[str, Any]:
    return {
        "spec": resource["spec"],
        "annotations": resource["metadata"].get("annotations", {}),
        "labels": resource["metadata"].get("labels", {}),
    }


def command(*arguments: str) -> str:
    context = os.environ.get("KORENET_KUBE_CONTEXT", "").strip()
    if context not in ("", "akskoreneet", "akskoreneet-admin"):
        raise RunbookError(
            "Executor Kubernetes context is outside the approved production target"
        )
    prefix = ["kubectl", "--context", context] if context else ["kubectl"]
    result = subprocess.run(
        [*prefix, *arguments], capture_output=True, text=True, timeout=360, check=False
    )
    if result.returncode:
        raise RunbookError(f"Kubernetes {arguments[0]} operation failed")
    return result.stdout


def resource(kind: str, name: str) -> dict[str, Any]:
    document = json.loads(command("get", kind, name, "-n", NAMESPACE, "-o", "json"))
    if (
        not isinstance(document, dict)
        or not isinstance(document.get("metadata"), dict)
        or not isinstance(document.get("spec"), dict)
        or not all(document["metadata"].get(key) for key in ("uid", "resourceVersion"))
    ):
        raise RunbookError(f"Invalid Kubernetes resource: {kind}/{name}")
    return document


def unmanaged(document: dict[str, Any]) -> None:
    metadata = document["metadata"]
    if (
        metadata.get("labels", {}).get("argocd.argoproj.io/instance")
        or metadata.get("annotations", {}).get("argocd.argoproj.io/tracking-id")
        or metadata.get("labels", {}).get("app.kubernetes.io/managed-by") == "Helm"
        or metadata.get("annotations", {}).get("meta.helm.sh/release-name")
    ):
        raise RunbookError(
            "GitOps/Helm-managed target requires its approved release path"
        )


def container_index(document: dict[str, Any]) -> int:
    containers = document["spec"]["template"]["spec"]["containers"]
    indexes = [i for i, item in enumerate(containers) if item.get("name") == CONTAINER]
    if len(indexes) != 1:
        raise RunbookError("Expected exactly one Gadget portal container")
    return indexes[0]


def image(document: dict[str, Any]) -> str:
    return document["spec"]["template"]["spec"]["containers"][
        container_index(document)
    ]["image"]


def ready(document: dict[str, Any]) -> None:
    desired = document["spec"].get("replicas", 1)
    status = document.get("status", {})
    if (
        desired < 1
        or any(
            status.get(key, 0) != desired
            for key in ("readyReplicas", "updatedReplicas", "availableReplicas")
        )
        or status.get("observedGeneration", 0) < document["metadata"]["generation"]
    ):
        raise RunbookError("Portal replicas or observed generation are not healthy")


def validate(parameters: dict[str, Any]) -> None:
    required = {
        "image",
        "expectedCurrentImage",
        "expectedDeploymentUid",
        "expectedDeploymentSpecSha256",
        "expectedIngressUid",
        "expectedIngressSnapshotSha256",
        "expectedProductFabricSha256",
        "executionIntentObject",
    }
    if not isinstance(parameters, dict) or not required <= parameters.keys():
        raise RunbookError("Required rollout parameters are missing")
    if parameters.keys() - (required | {"execute"}):
        raise RunbookError("Unsupported rollout parameters")
    if parameters["image"] != APPROVED_IMAGE:
        raise RunbookError(
            "Only the tested, approved Gadget candidate digest is permitted"
        )
    if not isinstance(
        parameters["expectedCurrentImage"], str
    ) or not ROLLBACK_IMAGE_PATTERN.fullmatch(parameters["expectedCurrentImage"]):
        raise RunbookError("The exact immutable Gadget rollback image is required")
    for key in ("expectedDeploymentUid", "expectedIngressUid"):
        if not isinstance(parameters[key], str):
            raise RunbookError(f"{key} must be a UUID")
        uuid.UUID(parameters[key])
    for key in (
        "expectedDeploymentSpecSha256",
        "expectedIngressSnapshotSha256",
        "expectedProductFabricSha256",
    ):
        if not isinstance(parameters[key], str) or not HASH_PATTERN.fullmatch(
            parameters[key]
        ):
            raise RunbookError(f"{key} must be a SHA-256 digest")
    if type(parameters.get("execute", False)) is not bool:
        raise RunbookError("execute must be a boolean")
    intent = parameters["executionIntentObject"]
    if (
        not isinstance(intent, dict)
        or intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != ACTION
    ):
        raise RunbookError("Execution intent identity or action mismatch")
    if (
        intent.get("movesMoney") is not False
        or intent.get("setsCustomerVisible") is not True
    ):
        raise RunbookError("Execution intent effect mismatch")


def target_ingress(document: dict[str, Any]) -> dict[str, Any]:
    target = copy.deepcopy(document)
    spec = target["spec"]
    rules = spec.get("rules", [])
    if (
        len(rules) != 1
        or rules[0].get("host") != HOST
        or spec.get("ingressClassName") != "nginx"
    ):
        raise RunbookError("Unexpected Gadget HTTP ingress host or class")
    roots = [
        path
        for path in rules[0].get("http", {}).get("paths", [])
        if path.get("path") == "/"
    ]
    if len(roots) != 1 or roots[0].get("pathType") != "Prefix":
        raise RunbookError("Expected one existing Prefix root route")
    backend = roots[0].get("backend", {}).get("service")
    if backend not in (
        {"name": "inspectorgadget", "port": {"number": 8080}},
        {"name": SERVICE, "port": {"number": 80}},
    ):
        raise RunbookError("Gadget ingress backend changed outside this rollout")
    if not any(
        HOST in entry.get("hosts", [])
        and entry.get("secretName") == "wildcardcloudcert-fullchain"
        for entry in spec.get("tls", [])
    ):
        raise RunbookError("Expected existing Gadget wildcard TLS reference")
    roots[0]["backend"]["service"] = {"name": SERVICE, "port": {"number": 80}}
    target["metadata"].setdefault("annotations", {}).pop(APP_ROOT, None)
    return target


def verify_service(deployment: dict[str, Any]) -> dict[str, Any]:
    service = resource("service", SERVICE)
    selector = service.get("spec", {}).get("selector", {})
    labels = deployment["spec"]["template"]["metadata"].get("labels", {})
    if not selector or any(labels.get(key) != value for key, value in selector.items()):
        raise RunbookError(
            "Portal service selector does not select the approved deployment"
        )
    if service["spec"].get("type") == "ExternalName" or not any(
        port.get("port") == 80 and port.get("targetPort") in (8080, "http")
        for port in service["spec"].get("ports", [])
    ):
        raise RunbookError("Unexpected portal service routing")
    return service


def unique_host_owner() -> None:
    document = json.loads(command("get", "ingress", "-A", "-o", "json"))
    if not isinstance(document, dict) or not isinstance(document.get("items"), list):
        raise RunbookError("Invalid ingress inventory")
    for item in document["items"]:
        for rule in item.get("spec", {}).get("rules", []):
            if (
                rule.get("host") == HOST
                and any(
                    path.get("path") == "/"
                    for path in rule.get("http", {}).get("paths", [])
                )
                and (item["metadata"]["namespace"], item["metadata"]["name"])
                != (NAMESPACE, INGRESS)
            ):
                raise RunbookError(
                    "Another ingress owns the Gadget root; no duplicate cleanup is authorized"
                )


def http_bytes(url: str, payload: dict[str, Any] | None = None) -> bytes:
    headers = {
        "accept": "application/json",
        "x-correlation-id": os.environ.get("KORENET_CORRELATION_ID", ""),
    }
    data = None
    if payload is not None:
        headers["content-type"] = "application/json"
        data = json.dumps(payload).encode()
    request = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            if response.geturl() != url:
                raise RunbookError("Unexpected redirect during rollout verification")
            return response.read()
    except urllib.error.HTTPError as error:
        raise RunbookError(f"HTTP verification failed ({error.code})") from error
    except urllib.error.URLError as error:
        raise RunbookError("HTTP verification transport failed") from error


def http_json(url: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    document = json.loads(http_bytes(url, payload))
    if not isinstance(document, dict):
        raise RunbookError("Expected a JSON object from verification source")
    return document


def verify_dependencies() -> None:
    omega = http_json("http://omegaprime.default.svc.cluster.local/health")
    prime = http_json("http://korenet-prime.default.svc.cluster.local/health")
    if (
        omega.get("service") != "omegaprime"
        or omega.get("status") != "healthy"
        or omega.get("durable") is not True
        or omega.get("mssqlConnected") is not True
    ):
        raise RunbookError("OmegaPrime durable persistence is not verified")
    if omega.get("eventBus") != "service-bus":
        raise RunbookError("OmegaPrime production Service Bus sink is not configured")
    backends = prime.get("memoryBackends")
    if (
        prime.get("service") != "korenet-prime"
        or prime.get("status") != "healthy"
        or prime.get("trust") != "configured-keys"
    ):
        raise RunbookError(
            "Agent OS service identity or durable signing configuration is not verified"
        )
    registry = prime.get("registryBackend")
    sinks = prime.get("eventSinks")
    if (
        not isinstance(sinks, list)
        or "servicebus" not in sinks
        or not isinstance(registry, str)
        or registry in ("", "InMemoryBackend")
    ):
        raise RunbookError(
            "Agent OS event delivery or durable registry is not configured"
        )
    if (
        not isinstance(backends, dict)
        or any(
            not isinstance(backends.get(scope), str)
            or backends[scope] in ("", "InMemoryBackend")
            for scope in ("agent", "org")
        )
        or backends.get("session")
        not in ("InMemoryBackend", "RedisBackend", "SqlBackend")
        or prime.get("memoryDegraded")
    ):
        raise RunbookError("Agent OS memory persistence is degraded")
    for service in ("omegaprime", "korenet-prime"):
        readiness = http_json(f"http://{service}.default.svc.cluster.local/readyz")
        if readiness.get("service") != service or readiness.get("ready") is not True:
            raise RunbookError(f"{service} real production readiness is not confirmed")


def verify_delivery(correlation_id: str) -> None:
    event = {
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "eventType": "gadget.rollout.preflight",
        "severity": "LOW",
        "component": RUNBOOK_ID,
        "source": RUNBOOK_ID,
        "topic": "korenet-infrastructure-errors",
        "errorCode": "GADGET_ROLLOUT_PREFLIGHT",
        "message": "Fixed-target Gadget rollout preflight; no financial state change.",
    }
    failures = []
    base = "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000"
    for kind, path, payload in (
        ("EventBus", "/api/v1/events/error", event),
        (
            "Teams",
            "/api/v1/teams/send-message",
            {
                "channel_name": "Infrastructure Errors",
                "message": json.dumps(event),
            },
        ),
    ):
        try:
            receipt = http_json(base + path, payload)
            confirmed = (
                bool(receipt.get("messageId"))
                and "service-bus" in str(receipt.get("publisher", ""))
                if kind == "EventBus"
                else receipt.get("status") == "SENT"
                and isinstance(receipt.get("message"), dict)
                and receipt["message"].get("delivered") is True
            )
            if not confirmed:
                raise RunbookError(f"{kind} delivery was not confirmed")
        except (RunbookError, ValueError, OSError) as error:
            failures.append(f"{kind}: {error}")
    if failures:
        raise RunbookError("Audit delivery preflight failed: " + "; ".join(failures))


def patch_resource(
    kind: str, name: str, before: dict[str, Any], after: dict[str, Any]
) -> None:
    patch = [
        {"op": "test", "path": "/metadata/uid", "value": before["metadata"]["uid"]},
        {
            "op": "test",
            "path": "/metadata/resourceVersion",
            "value": before["metadata"]["resourceVersion"],
        },
        {"op": "test", "path": "/spec", "value": before["spec"]},
        {"op": "replace", "path": "/spec", "value": after["spec"]},
    ]
    if kind == "ingress":
        patch.append(
            {
                "op": "add",
                "path": "/metadata/annotations",
                "value": after["metadata"].get("annotations", {}),
            }
        )
    command(
        "patch",
        kind,
        name,
        "-n",
        NAMESPACE,
        "--type=json",
        "-p",
        json.dumps(patch, separators=(",", ":")),
    )


class Scripts(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.assets: list[str] = []

    def handle_starttag(
        self, tag: str, attributes: list[tuple[str, str | None]]
    ) -> None:
        attrs = dict(attributes)
        source = attrs.get("src")
        if (
            tag == "script"
            and attrs.get("type") == "module"
            and source
            and re.fullmatch(r"/assets/[A-Za-z0-9_-]+\.js", source)
        ):
            self.assets.append(source)


def verify_public_once(parameters: dict[str, Any]) -> None:
    page = http_bytes(ORIGIN + "/").decode("utf-8")
    if (
        "Inspector Gadget" not in page
        or "OmegaFinal Global Audit" not in page
        or "Swagger UI" in page
    ):
        raise RunbookError("Gadget root is not the approved audit web application")
    parser = Scripts()
    parser.feed(page)
    if len(parser.assets) != 1:
        raise RunbookError("Gadget sign-in application bundle is missing")
    bundle = http_bytes(ORIGIN + parser.assets[0])
    if not (b"Operator sign-in" in bundle or b"Sign in" in bundle):
        raise RunbookError("Gadget sign-in application bundle is missing")
    fabric = http_bytes(ORIGIN + "/product-fabric.json")
    if hashlib.sha256(fabric).hexdigest() != parameters["expectedProductFabricSha256"]:
        raise RunbookError(
            "Served OmegaFinal product fabric does not match the approved source"
        )
    contract = json.loads(fabric)
    if (
        not isinstance(contract, dict)
        or contract.get("schema") != "korenet.omegafinal-product-fabric/v1"
    ):
        raise RunbookError("Served OmegaFinal product fabric schema is invalid")
    for path in ("/omega/health", "/omega/api/v1/missions", "/api/v1/gadget/overview"):
        try:
            http_bytes(ORIGIN + path)
        except RunbookError as error:
            if not isinstance(
                error.__cause__, urllib.error.HTTPError
            ) or error.__cause__.code not in (401, 403):
                raise
        else:
            raise RunbookError("Anonymous access to audit evidence was not denied")


def verify_public(parameters: dict[str, Any]) -> None:
    for attempt in range(18):
        try:
            verify_public_once(parameters)
            return
        except (RunbookError, ValueError, OSError) as error:
            if attempt == 17:
                raise
            correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
            print(
                json.dumps(
                    {
                        "eventType": "gadget.portal.verification.retry",
                        "correlationId": correlation_id,
                        "causationId": correlation_id,
                        "timestampUtc": datetime.now(timezone.utc).isoformat(),
                        "source": RUNBOOK_ID,
                        "severity": "MEDIUM",
                        "topic": "korenet-infrastructure-errors",
                        "attempt": attempt + 1,
                        "reason": str(error),
                    }
                ),
                flush=True,
            )
            time.sleep(10)


def verify_deployment(expected: dict[str, Any]) -> None:
    command(
        "rollout",
        "status",
        f"deployment/{DEPLOYMENT}",
        "-n",
        NAMESPACE,
        "--timeout=300s",
    )
    current = resource("deployment", DEPLOYMENT)
    if (
        current["metadata"]["uid"] != expected["metadata"]["uid"]
        or current["spec"] != expected["spec"]
    ):
        raise RunbookError(
            "Deployment identity or full spec changed during verification"
        )
    ready(current)


def restore(
    kind: str, name: str, original: dict[str, Any], proposed: dict[str, Any]
) -> None:
    current = resource(kind, name)
    if current["metadata"]["uid"] != original["metadata"]["uid"]:
        raise RunbookError(f"Refusing rollback of replacement {kind}")
    current_state = ingress_snapshot(current) if kind == "ingress" else current["spec"]
    original_state = (
        ingress_snapshot(original) if kind == "ingress" else original["spec"]
    )
    proposed_state = (
        ingress_snapshot(proposed) if kind == "ingress" else proposed["spec"]
    )
    if current_state != original_state:
        if current_state != proposed_state:
            raise RunbookError(f"Refusing rollback over concurrent {kind} changes")
        patch_resource(kind, name, current, original)
    restored = resource(kind, name)
    restored_state = (
        ingress_snapshot(restored) if kind == "ingress" else restored["spec"]
    )
    if (
        restored["metadata"]["uid"] != original["metadata"]["uid"]
        or restored_state != original_state
    ):
        raise RunbookError(f"Rollback of {kind} was not verified")
    if kind == "deployment":
        verify_deployment(original)


def rollout(parameters: dict[str, Any], correlation_id: str) -> dict[str, Any]:
    validate(parameters)
    deployment = resource("deployment", DEPLOYMENT)
    ingress = resource("ingress", INGRESS)
    for document, key in (
        (deployment, "expectedDeploymentUid"),
        (ingress, "expectedIngressUid"),
    ):
        if document["metadata"]["uid"] != parameters[key]:
            raise RunbookError("Approved target resource identity changed")
        unmanaged(document)
    ready(deployment)
    proposed_ingress = target_ingress(ingress)
    service = verify_service(deployment)
    unique_host_owner()
    verify_dependencies()
    if (
        image(deployment) != parameters["expectedCurrentImage"]
        or fingerprint(deployment["spec"]) != parameters["expectedDeploymentSpecSha256"]
    ):
        raise RunbookError("Approved deployment baseline changed")
    if (
        fingerprint(ingress_snapshot(ingress))
        != parameters["expectedIngressSnapshotSha256"]
    ):
        raise RunbookError("Approved ingress baseline changed")
    if image(deployment) == parameters["image"] and ingress_snapshot(
        ingress
    ) == ingress_snapshot(proposed_ingress):
        verify_public(parameters)
        return {"status": "ALREADY_APPLIED", "executed": False}
    if not parameters.get("execute", False):
        return {"status": "DRY_RUN_VALIDATED", "executed": False}
    verify_delivery(correlation_id)
    proposed_deployment = copy.deepcopy(deployment)
    proposed_deployment["spec"]["template"]["spec"]["containers"][
        container_index(deployment)
    ]["image"] = parameters["image"]
    try:
        patch_resource("deployment", DEPLOYMENT, deployment, proposed_deployment)
        verify_deployment(proposed_deployment)
        unique_host_owner()
        current_service = resource("service", SERVICE)
        if current_service["metadata"]["uid"] != service["metadata"][
            "uid"
        ] or fingerprint(current_service["spec"]) != fingerprint(service["spec"]):
            raise RunbookError("Portal service changed before host cutover")
        patch_resource("ingress", INGRESS, ingress, proposed_ingress)
        current = resource("ingress", INGRESS)
        if current["metadata"]["uid"] != ingress["metadata"]["uid"] or ingress_snapshot(
            current
        ) != ingress_snapshot(proposed_ingress):
            raise RunbookError("Ingress cutover was not verified")
        verify_public(parameters)
    except (RunbookError, ValueError, OSError, subprocess.SubprocessError) as failure:
        failures = []
        for kind, name, original, proposed in (
            ("ingress", INGRESS, ingress, proposed_ingress),
            ("deployment", DEPLOYMENT, deployment, proposed_deployment),
        ):
            try:
                restore(kind, name, original, proposed)
            except (
                RunbookError,
                ValueError,
                OSError,
                subprocess.SubprocessError,
            ) as error:
                failures.append(str(error))
        if failures:
            raise RunbookError(
                "Rollout failed; rollback requires review: " + "; ".join(failures)
            ) from failure
        raise RunbookError(
            "Rollout failed; original deployment and ingress restored"
        ) from failure
    return {
        "status": "ROLLED_OUT",
        "executed": True,
        "image": parameters["image"],
        "host": HOST,
    }


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        uuid.UUID(correlation_id)
        if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise RunbookError("Approved executor runbook identity is required")
        if (
            os.environ.get("KORENET_CONFIRMATION_PHRASE")
            != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
        ):
            raise RunbookError("Exact operator confirmation is required")
        result = rollout(
            json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")),
            correlation_id,
        )
    except (RunbookError, ValueError, OSError, subprocess.SubprocessError) as error:
        result = {"status": "FAILED", "reason": str(error)}
    print(
        json.dumps(
            {
                "eventType": "gadget.portal.rollout",
                "runbookId": RUNBOOK_ID,
                "source": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "severity": "HIGH" if result["status"] == "FAILED" else "LOW",
                "topic": "korenet-infrastructure-errors",
                **result,
            }
        ),
        flush=True,
    )
    return 1 if result["status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
