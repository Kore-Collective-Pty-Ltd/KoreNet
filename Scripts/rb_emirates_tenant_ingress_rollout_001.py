#!/usr/bin/env python3
"""Governed rollout of Emirates hosts on the existing KoreNet portal ingress."""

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
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

RUNBOOK_ID = "RB-EMIRATES-TENANT-INGRESS-ROLLOUT-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "ROLL_OUT_EMIRATES_TENANT_INGRESS_OWNERSHIP"
NAMESPACE = "korenet"
INGRESS_NAME = "korenet-portal"
SERVICE_NAME = "korenet-portal"
SERVICE_PORT = 80
ENDPOINT_PORT = 8080
HOSTS = ("nbd.korenet.cloud", "eib.korenet.cloud")
TLS_SECRET = "wildcardcloudcert-fullchain"
PUBLIC_PATHS = ("/api/sentinel/events", "/api/portal/favorites")
FORBIDDEN_PUBLIC_TERMS = (
    "welcome pack",
    "payment rail",
    "rails posture",
    "credential",
    "client_secret",
    "private_key",
    "vault",
)
MANIFEST = (
    Path(__file__).resolve().parents[1]
    / "Infrastructure"
    / "k8s"
    / "korenet-portal"
    / "ingress.yaml"
)
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
# The production ingress controller took 86 seconds to complete a reload during
# the first governed rollout. Keep this bounded at 120 seconds between probes.
PUBLIC_VERIFY_ATTEMPTS = 25
PUBLIC_VERIFY_DELAY_SECONDS = 5


class RunbookError(RuntimeError):
    """Fail-closed Emirates ingress rollout error."""


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "emirates.tenant_ingress.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "emirates-tenant-ingress-rollout-runbook",
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "runbookId": RUNBOOK_ID,
                "severity": severity,
                "movesMoney": False,
                "setsCustomerVisible": True,
                "message": message,
                **data,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def run(
    args: list[str], *, input_text: str | None = None, timeout: int = 120
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        input=input_text,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def load_parameters() -> dict[str, Any]:
    try:
        value = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is not valid JSON") from error
    if not isinstance(value, dict):
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return value


def manifest_sha256() -> str:
    if not MANIFEST.is_file():
        raise RunbookError(f"Ingress manifest is missing: {MANIFEST}")
    return hashlib.sha256(MANIFEST.read_bytes()).hexdigest()


def validate_parameters(parameters: dict[str, Any]) -> None:
    allowed = {"ingressManifestSha256", "executionIntentObject", "execute"}
    unknown = sorted(set(parameters) - allowed)
    if unknown:
        raise RunbookError(f"Unknown parameters are forbidden: {', '.join(unknown)}")
    expected_hash = parameters.get("ingressManifestSha256")
    if not isinstance(expected_hash, str) or not SHA256_RE.fullmatch(expected_hash):
        raise RunbookError("ingressManifestSha256 must be a lowercase SHA-256")
    actual_hash = manifest_sha256()
    if expected_hash != actual_hash:
        raise RunbookError(
            f"Ingress manifest hash mismatch: expected={expected_hash} actual={actual_hash}"
        )
    execute = parameters.get("execute", False)
    if not isinstance(execute, bool):
        raise RunbookError("execute must be a boolean")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise RunbookError("executionIntentObject must be an object")
    expected_intent = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "movesMoney": False,
        "financialExecution": False,
        "enablesPaymentRails": False,
        "linksVaults": False,
    }
    for key, expected in expected_intent.items():
        if intent.get(key) != expected:
            raise RunbookError(f"executionIntentObject.{key} must be {expected!r}")


def load_manifest() -> dict[str, Any]:
    try:
        document = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise RunbookError(
            "KoreNet portal ingress manifest could not be parsed"
        ) from error
    if not isinstance(document, dict):
        raise RunbookError("KoreNet portal ingress manifest must contain one object")
    validate_manifest_contract(document)
    return document


def validate_manifest_contract(document: dict[str, Any]) -> None:
    metadata = document.get("metadata", {})
    spec = document.get("spec", {})
    if document.get("kind") != "Ingress":
        raise RunbookError("Manifest kind must be Ingress")
    if metadata.get("namespace") != NAMESPACE or metadata.get("name") != INGRESS_NAME:
        raise RunbookError("Manifest identity must be korenet/korenet-portal")
    if spec.get("ingressClassName") != "nginx":
        raise RunbookError("KoreNet portal ingress class must be nginx")
    rules = spec.get("rules")
    if not isinstance(rules, list):
        raise RunbookError("Ingress rules must be a list")
    for host in HOSTS:
        matching = [
            rule
            for rule in rules
            if isinstance(rule, dict) and rule.get("host") == host
        ]
        if len(matching) != 1:
            raise RunbookError(f"Ingress must contain exactly one rule for {host}")
        paths = matching[0].get("http", {}).get("paths", [])
        if len(paths) != 1:
            raise RunbookError(f"Ingress {host} must contain exactly one path")
        path = paths[0]
        service = path.get("backend", {}).get("service", {})
        if (
            path.get("path") != "/"
            or path.get("pathType") != "Prefix"
            or service.get("name") != SERVICE_NAME
            or service.get("port", {}).get("number") != SERVICE_PORT
        ):
            raise RunbookError(
                f"Ingress route for {host} does not match the fixed contract"
            )
    tls_entries = [
        item
        for item in spec.get("tls", [])
        if isinstance(item, dict) and item.get("secretName") == TLS_SECRET
    ]
    if not tls_entries or any(
        not any(host in item.get("hosts", []) for item in tls_entries) for host in HOSTS
    ):
        raise RunbookError("wildcardcloudcert-fullchain must cover both Emirates hosts")


def build_additive_desired(
    previous: dict[str, Any], reviewed_manifest: dict[str, Any]
) -> dict[str, Any]:
    desired = copy.deepcopy(previous)
    previous_spec = desired.setdefault("spec", {})
    previous_rules = previous_spec.get("rules")
    if not isinstance(previous_rules, list):
        raise RunbookError("Existing ingress rules must be a list")
    reviewed_rules = reviewed_manifest.get("spec", {}).get("rules", [])

    for host in HOSTS:
        template = next(
            (
                copy.deepcopy(rule)
                for rule in reviewed_rules
                if isinstance(rule, dict) and rule.get("host") == host
            ),
            None,
        )
        if template is None:
            raise RunbookError(f"Reviewed manifest has no rule for {host}")
        existing = [
            rule
            for rule in previous_rules
            if isinstance(rule, dict) and rule.get("host") == host
        ]
        if len(existing) > 1:
            raise RunbookError(f"Existing ingress contains duplicate rules for {host}")
        if existing and existing[0] != template:
            raise RunbookError(
                f"Existing ingress rule for {host} conflicts with the reviewed manifest"
            )
        if not existing:
            previous_rules.append(template)

    tls_entries = previous_spec.get("tls")
    if not isinstance(tls_entries, list):
        raise RunbookError("Existing ingress TLS entries must be a list")
    matching_tls = [
        entry
        for entry in tls_entries
        if isinstance(entry, dict) and entry.get("secretName") == TLS_SECRET
    ]
    if len(matching_tls) != 1 or not isinstance(matching_tls[0].get("hosts"), list):
        raise RunbookError(
            f"Existing ingress must have exactly one {TLS_SECRET} TLS entry"
        )
    tls_hosts = matching_tls[0]["hosts"]
    for host in HOSTS:
        if host not in tls_hosts:
            tls_hosts.append(host)

    validate_manifest_contract(desired)
    return desired


def kubectl_json(args: list[str]) -> dict[str, Any]:
    result = run(["kubectl", *args])
    if result.returncode != 0:
        raise RunbookError(
            f"kubectl {' '.join(args)} failed: {(result.stderr or result.stdout)[-1000:]}"
        )
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError("kubectl returned malformed JSON") from error
    if not isinstance(value, dict):
        raise RunbookError("kubectl returned an unexpected JSON value")
    return value


def get_ingress() -> dict[str, Any]:
    return kubectl_json(["-n", NAMESPACE, "get", "ingress", INGRESS_NAME, "-o", "json"])


def explicit_host_owners() -> set[str]:
    document = kubectl_json(["get", "ingress", "-A", "-o", "json"])
    owners: set[str] = set()
    for item in document.get("items", []):
        if not isinstance(item, dict):
            continue
        rules = item.get("spec", {}).get("rules", [])
        if any(rule.get("host") in HOSTS for rule in rules if isinstance(rule, dict)):
            metadata = item.get("metadata", {})
            owners.add(f"{metadata.get('namespace')}/{metadata.get('name')}")
    return owners


def validate_owners(owners: set[str]) -> None:
    unexpected = owners - {f"{NAMESPACE}/{INGRESS_NAME}"}
    if unexpected:
        raise RunbookError(
            f"Unexpected explicit Emirates ingress owners: {sorted(unexpected)}"
        )


def verify_ready_endpoints() -> dict[str, Any]:
    document = kubectl_json(
        [
            "-n",
            NAMESPACE,
            "get",
            "endpointslices.discovery.k8s.io",
            "-l",
            f"kubernetes.io/service-name={SERVICE_NAME}",
            "-o",
            "json",
        ]
    )
    ready_addresses = {
        address
        for item in document.get("items", [])
        for endpoint in item.get("endpoints", [])
        if endpoint.get("conditions", {}).get("ready") is True
        for address in endpoint.get("addresses", [])
        if isinstance(address, str) and address
    }
    ports = {
        port.get("port")
        for item in document.get("items", [])
        for port in item.get("ports", [])
        if isinstance(port, dict)
    }
    if not ready_addresses or ENDPOINT_PORT not in ports:
        raise RunbookError(
            f"Service {SERVICE_NAME}:{SERVICE_PORT} has no ready EndpointSlice "
            f"target on port {ENDPOINT_PORT}"
        )
    return {
        "service": SERVICE_NAME,
        "servicePort": SERVICE_PORT,
        "endpointPort": ENDPOINT_PORT,
        "readyAddressCount": len(ready_addresses),
    }


def server_side_dry_run(document: dict[str, Any], resource_version: str) -> None:
    desired = sanitized_resource(document)
    desired["metadata"]["resourceVersion"] = resource_version
    result = run(
        ["kubectl", "-n", NAMESPACE, "replace", "--dry-run=server", "-f", "-"],
        input_text=json.dumps(desired),
    )
    if result.returncode != 0:
        raise RunbookError(
            f"Ingress server-side dry-run failed: {(result.stderr or result.stdout)[-1000:]}"
        )


def sanitized_resource(document: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(document)
    result.pop("status", None)
    metadata = result.setdefault("metadata", {})
    for field in ("creationTimestamp", "generation", "managedFields", "uid"):
        metadata.pop(field, None)
    return result


def comparable_resource(document: dict[str, Any]) -> dict[str, Any]:
    result = sanitized_resource(document)
    metadata = result.get("metadata", {})
    metadata.pop("resourceVersion", None)
    annotations = metadata.get("annotations", {})
    if isinstance(annotations, dict):
        annotations.pop("kubectl.kubernetes.io/last-applied-configuration", None)
    return result


def content_hash(document: dict[str, Any]) -> str:
    encoded = json.dumps(
        comparable_resource(document), sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def replace_ingress(document: dict[str, Any], resource_version: str) -> None:
    desired = sanitized_resource(document)
    desired["metadata"]["resourceVersion"] = resource_version
    result = run(
        ["kubectl", "-n", NAMESPACE, "replace", "-f", "-"],
        input_text=json.dumps(desired),
    )
    if result.returncode != 0:
        raise RunbookError(
            f"Ingress replace failed: {(result.stderr or result.stdout)[-1000:]}"
        )


def rollback(previous: dict[str, Any]) -> list[dict[str, Any]]:
    evidence: list[dict[str, Any]] = []
    expected_hash = content_hash(previous)
    try:
        current = get_ingress()
        resource_version = current.get("metadata", {}).get("resourceVersion")
        if not isinstance(resource_version, str) or not resource_version:
            raise RunbookError("Current ingress has no resourceVersion for rollback")
        replace_ingress(previous, resource_version)
        restored = get_ingress()
        restored_hash = content_hash(restored)
        verified = restored_hash == expected_hash
        evidence.append(
            {
                "action": "restoreIngress",
                "verified": verified,
                "expectedHash": expected_hash,
                "restoredHash": restored_hash,
            }
        )
        if not verified:
            evidence.append(
                {
                    "action": "verifyRollback",
                    "verified": False,
                    "error": "restored content hash mismatch",
                }
            )
    except (
        Exception
    ) as error:  # noqa: BLE001 - rollback evidence must preserve the original failure
        evidence.append(
            {"action": "restoreIngress", "verified": False, "error": str(error)}
        )
    return evidence


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):  # noqa: ANN001, ANN201
        return None


def http_get(host: str, path: str) -> tuple[int, str, str]:
    request = urllib.request.Request(
        f"https://{host}{path}",
        headers={
            "Accept": "application/json",
            "User-Agent": "KoreNet-Emirates-Ingress-Rollout/1",
        },
    )
    try:
        with urllib.request.build_opener(NoRedirect).open(
            request, timeout=20
        ) as response:
            return (
                int(response.status),
                response.read().decode("utf-8", errors="replace"),
                response.headers.get("Location", ""),
            )
    except urllib.error.HTTPError as error:
        return (
            int(error.code),
            error.read().decode("utf-8", errors="replace"),
            error.headers.get("Location", ""),
        )


def verify_public() -> dict[str, dict[str, int]]:
    evidence: dict[str, dict[str, int]] = {}
    for host in HOSTS:
        host_evidence: dict[str, int] = {}
        for path in PUBLIC_PATHS:
            status, body, location = http_get(host, path)
            if status != 401 or location:
                raise RunbookError(
                    f"{host}{path} must return HTTP 401 without redirect; observed {status} location={location!r}"
                )
            lowered = body.lower()
            leaked = [term for term in FORBIDDEN_PUBLIC_TERMS if term in lowered]
            if leaked:
                raise RunbookError(
                    f"{host}{path} disclosed protected payload markers: {leaked}"
                )
            host_evidence[path] = status
        evidence[host] = host_evidence
    return evidence


def verify_public_with_retry(
    attempts: int = PUBLIC_VERIFY_ATTEMPTS,
    delay_seconds: int = PUBLIC_VERIFY_DELAY_SECONDS,
) -> dict[str, dict[str, int]]:
    if attempts < 1:
        raise RunbookError("Public verification attempts must be positive")
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            return verify_public()
        except (RunbookError, OSError, urllib.error.URLError) as error:
            last_error = error
            if attempt < attempts:
                time.sleep(delay_seconds)
    raise RunbookError(
        f"Public verification failed after {attempts} attempts: {last_error}"
    ) from last_error


def rollout(parameters: dict[str, Any]) -> int:
    validate_parameters(parameters)
    reviewed_manifest = load_manifest()
    previous = get_ingress()
    desired = build_additive_desired(previous, reviewed_manifest)
    resource_version = previous.get("metadata", {}).get("resourceVersion")
    if not isinstance(resource_version, str) or not resource_version:
        raise RunbookError("Existing korenet-portal ingress has no resourceVersion")
    validate_owners(explicit_host_owners())
    endpoint_evidence = verify_ready_endpoints()
    server_side_dry_run(desired, resource_version)

    if parameters.get("execute") is not True:
        emit(
            "LOW",
            "Emirates tenant ingress rollout dry-run completed",
            mode="DRY_RUN",
            ingressManifestSha256=manifest_sha256(),
            priorIngressHash=content_hash(previous),
            endpointEvidence=endpoint_evidence,
            hosts=list(HOSTS),
        )
        return 0

    mutated = False
    try:
        replace_ingress(desired, resource_version)
        mutated = True
        after = get_ingress()
        validate_manifest_contract(after)
        if comparable_resource(after) != comparable_resource(desired):
            raise RunbookError(
                "Post-replace ingress content does not match the reviewed manifest"
            )
        post_endpoint_evidence = verify_ready_endpoints()
        owners = explicit_host_owners()
        if owners != {f"{NAMESPACE}/{INGRESS_NAME}"}:
            raise RunbookError(
                f"Post-replace explicit ingress ownership is invalid: {sorted(owners)}"
            )
        public_evidence = verify_public_with_retry()
    except Exception as error:
        rollback_evidence = rollback(previous) if mutated else []
        raise RunbookError(
            f"Emirates tenant ingress rollout failed: {error}; rollbackEvidence={json.dumps(rollback_evidence, sort_keys=True)}"
        ) from error

    emit(
        "LOW",
        "Emirates tenant ingress rollout completed",
        mode="EXECUTE",
        ingressManifestSha256=manifest_sha256(),
        priorIngressHash=content_hash(previous),
        appliedIngressHash=content_hash(desired),
        endpointEvidence=endpoint_evidence,
        postEndpointEvidence=post_endpoint_evidence,
        verification=public_evidence,
    )
    return 0


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")
    return rollout(load_parameters())


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("CRITICAL", "Emirates tenant ingress rollout refused", error=str(error))
        raise SystemExit(2) from error
