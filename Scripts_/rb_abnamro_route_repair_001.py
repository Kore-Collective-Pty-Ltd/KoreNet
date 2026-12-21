#!/usr/bin/env python3
"""Governed ABN AMRO public-route repair with exact rollback."""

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

RUNBOOK_ID = "RB-ABNAMRO-ROUTE-REPAIR-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "korenet"
INGRESS_NAME = "abnamro-tenant"
HOSTS = ("abn-amro.korenet.cloud", "abnamro.korenet.cloud")
TLS_SECRET = "wildcardcloudcert-fullchain"
API_PATH = "/api/v1/abnamro/iso20022"
UI_PATH = "/iso20022-credentials"
EXPECTED_ROUTES = {
    API_PATH: ("korenet-api-abnamro", 8080),
    "/api/v1/abnamro/account-information": ("korenet-api-abnamro", 8080),
    UI_PATH: ("abnamro-iso20022-credentials-page", 80),
}
MANIFEST = (
    Path(__file__).resolve().parents[1]
    / "Infrastructure"
    / "k8s"
    / "abnamro-ingress.yaml"
)
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
PUBLIC_VERIFY_ATTEMPTS = 12
PUBLIC_VERIFY_DELAY_SECONDS = 5


class RunbookError(RuntimeError):
    """Fail-closed ABN AMRO route repair error."""


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "abnamro.public_route.repair",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "abnamro-route-repair-runbook",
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
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or not intent:
        raise RunbookError("executionIntentObject must be a non-empty object")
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


def load_manifest() -> dict[str, Any]:
    try:
        document = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise RunbookError("ABN AMRO ingress manifest could not be parsed") from error
    if not isinstance(document, dict):
        raise RunbookError("ABN AMRO ingress manifest must contain one object")
    validate_manifest_contract(document)
    return document


def route_map(rule: dict[str, Any]) -> dict[str, tuple[str, int]]:
    result: dict[str, tuple[str, int]] = {}
    for path in rule.get("http", {}).get("paths", []):
        service = path.get("backend", {}).get("service", {})
        path_value = path.get("path")
        name = service.get("name")
        port = service.get("port", {}).get("number")
        if not isinstance(path_value, str) or not isinstance(name, str):
            raise RunbookError("Ingress route contains a malformed service backend")
        if not isinstance(port, int):
            raise RunbookError("Ingress route service port must be numeric")
        result[path_value] = (name, port)
    return result


def validate_manifest_contract(document: dict[str, Any]) -> None:
    metadata = document.get("metadata", {})
    spec = document.get("spec", {})
    if document.get("kind") != "Ingress":
        raise RunbookError("Manifest kind must be Ingress")
    if metadata.get("namespace") != NAMESPACE or metadata.get("name") != INGRESS_NAME:
        raise RunbookError(
            "Manifest identity does not match the fixed ABN AMRO ingress"
        )
    if spec.get("ingressClassName") != "nginx":
        raise RunbookError("ABN AMRO ingress class must be nginx")

    rules = spec.get("rules", [])
    if not isinstance(rules, list):
        raise RunbookError("Ingress rules must be a list")
    by_host = {rule.get("host"): rule for rule in rules if isinstance(rule, dict)}
    if set(by_host) != set(HOSTS):
        raise RunbookError(
            "Ingress must own exactly the canonical and legacy ABN hosts"
        )
    for host in HOSTS:
        if route_map(by_host[host]) != EXPECTED_ROUTES:
            raise RunbookError(
                f"Ingress routes for {host} do not match the fixed contract"
            )

    tls = spec.get("tls", [])
    tls_hosts = {
        host
        for item in tls
        if isinstance(item, dict) and item.get("secretName") == TLS_SECRET
        for host in item.get("hosts", [])
        if isinstance(host, str)
    }
    if tls_hosts != set(HOSTS):
        raise RunbookError("Wildcard TLS secret must cover both ABN AMRO hosts")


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


def get_ingress() -> dict[str, Any] | None:
    result = run(
        ["kubectl", "-n", NAMESPACE, "get", "ingress", INGRESS_NAME, "-o", "json"]
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).lower()
        if "notfound" in detail or "not found" in detail:
            return None
        raise RunbookError(f"Failed to read ABN ingress: {detail[-1000:]}")
    try:
        document = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError("ABN ingress returned malformed JSON") from error
    return document if isinstance(document, dict) else None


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
            f"Unexpected explicit ABN AMRO ingress owners: {sorted(unexpected)}"
        )


def verify_ready_endpoints(service: str, port: int) -> dict[str, Any]:
    document = kubectl_json(
        [
            "-n",
            NAMESPACE,
            "get",
            "endpointslices.discovery.k8s.io",
            "-l",
            f"kubernetes.io/service-name={service}",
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
        item_port.get("port")
        for item in document.get("items", [])
        for item_port in item.get("ports", [])
        if isinstance(item_port, dict)
    }
    if not ready_addresses or port not in ports:
        raise RunbookError(
            f"Service {service}:{port} has no ready EndpointSlice target"
        )
    return {
        "service": service,
        "port": port,
        "readyAddressCount": len(ready_addresses),
    }


def server_side_dry_run() -> None:
    result = run(["kubectl", "apply", "--dry-run=server", "-f", str(MANIFEST)])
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


def write_ingress(document: dict[str, Any], *, exists: bool) -> None:
    action = "replace" if exists else "create"
    result = run(
        ["kubectl", "-n", NAMESPACE, action, "-f", "-"],
        input_text=json.dumps(document),
    )
    if result.returncode != 0:
        raise RunbookError(
            f"Ingress {action} failed: {(result.stderr or result.stdout)[-1000:]}"
        )


def apply_ingress(document: dict[str, Any], previous: dict[str, Any] | None) -> None:
    desired = sanitized_resource(document)
    if previous is not None:
        resource_version = previous.get("metadata", {}).get("resourceVersion")
        if not isinstance(resource_version, str) or not resource_version:
            raise RunbookError("Existing ingress has no resourceVersion")
        desired.setdefault("metadata", {})["resourceVersion"] = resource_version
    write_ingress(desired, exists=previous is not None)


def rollback(previous: dict[str, Any] | None) -> None:
    current = get_ingress()
    if current is None:
        if previous is None:
            return
        raise RunbookError("ABN ingress disappeared before rollback")
    if previous is None:
        uid = current.get("metadata", {}).get("uid")
        if not isinstance(uid, str) or not uid:
            raise RunbookError("Created ingress has no UID for rollback precondition")
        result = run(
            [
                "kubectl",
                "-n",
                NAMESPACE,
                "delete",
                "ingress",
                INGRESS_NAME,
                f"--preconditions=uid={uid}",
            ]
        )
        if result.returncode != 0:
            raise RunbookError(
                f"Created ingress rollback failed: {(result.stderr or result.stdout)[-1000:]}"
            )
        return

    restored = sanitized_resource(previous)
    current_version = current.get("metadata", {}).get("resourceVersion")
    if not isinstance(current_version, str) or not current_version:
        raise RunbookError("Current ingress has no resourceVersion for rollback")
    restored.setdefault("metadata", {})["resourceVersion"] = current_version
    write_ingress(restored, exists=True)


def request_json(url: str) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        method="GET",
        headers={
            "Accept": "application/json",
            "User-Agent": "KoreNet-ABN-Route-Repair/1",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            if response.status != 200:
                raise RunbookError(
                    f"Public verification returned HTTP {response.status}"
                )
            content_type = response.headers.get_content_type()
            if content_type != "application/json":
                raise RunbookError(f"Public verification returned {content_type}")
            value = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:500]
        raise RunbookError(
            f"Public verification returned HTTP {error.code}: {detail}"
        ) from error
    except (urllib.error.URLError, json.JSONDecodeError, OSError) as error:
        raise RunbookError(f"Public verification failed for {url}") from error
    if not isinstance(value, dict) or value.get("success") is not True:
        raise RunbookError(f"Public verification body was not successful for {url}")
    return value


def verify_public() -> dict[str, Any]:
    evidence: dict[str, Any] = {}
    for host in HOSTS:
        root = f"https://{host}{API_PATH}"
        health = request_json(f"{root}/health")
        credentials = request_json(f"{root}/credentials/status")
        integration = request_json(f"{root}/integration")
        if health.get("service") != "abnamro-iso20022":
            raise RunbookError(f"Unexpected health service identity for {host}")
        status = credentials.get("status")
        if not isinstance(status, dict) or not {
            "fullyConfigured",
            "sandboxFullyConfigured",
        }.issubset(status):
            raise RunbookError(f"Credential status contract is incomplete for {host}")
        if integration.get("bank") != "ABN AMRO Bank N.V.":
            raise RunbookError(f"Integration identity is incorrect for {host}")
        evidence[host] = {
            "healthStatus": 200,
            "credentialsStatus": 200,
            "integrationStatus": 200,
            "productionConfigured": health.get("productionConfigured"),
            "sandboxConfigured": health.get("sandboxConfigured"),
        }
    return evidence


def verify_public_with_retry(
    attempts: int = PUBLIC_VERIFY_ATTEMPTS,
    delay_seconds: int = PUBLIC_VERIFY_DELAY_SECONDS,
) -> dict[str, Any]:
    if attempts < 1:
        raise RunbookError("Public verification attempts must be positive")
    last_error: RunbookError | None = None
    for attempt in range(1, attempts + 1):
        try:
            return verify_public()
        except RunbookError as error:
            last_error = error
            if attempt < attempts:
                time.sleep(delay_seconds)
    raise RunbookError(
        f"Public verification failed after {attempts} attempts: {last_error}"
    ) from last_error


def repair(parameters: dict[str, Any]) -> int:
    validate_parameters(parameters)
    desired = load_manifest()
    server_side_dry_run()
    validate_owners(explicit_host_owners())
    endpoint_evidence = [
        verify_ready_endpoints(service, port)
        for service, port in sorted(set(EXPECTED_ROUTES.values()))
    ]
    previous = get_ingress()

    if parameters.get("execute") is not True:
        emit(
            "LOW",
            "ABN AMRO route repair dry-run completed",
            mode="DRY_RUN",
            ingressManifestSha256=manifest_sha256(),
            previousIngressPresent=previous is not None,
            endpointEvidence=endpoint_evidence,
            hosts=list(HOSTS),
        )
        return 0

    rollback_errors: list[str] = []
    try:
        apply_ingress(desired, previous)
        after = get_ingress()
        if after is None:
            raise RunbookError("ABN ingress was not present after apply")
        validate_manifest_contract(after)
        owners = explicit_host_owners()
        if owners != {f"{NAMESPACE}/{INGRESS_NAME}"}:
            raise RunbookError(
                f"Post-apply explicit ingress ownership is invalid: {sorted(owners)}"
            )
        public_evidence = verify_public_with_retry()
    except Exception as error:
        try:
            rollback(previous)
        except Exception as rollback_error:
            rollback_errors.append(str(rollback_error))
        raise RunbookError(
            f"ABN AMRO route repair failed; rollback errors={rollback_errors}"
        ) from error

    emit(
        "LOW",
        "ABN AMRO route repair completed",
        mode="EXECUTE",
        ingressManifestSha256=manifest_sha256(),
        endpointEvidence=endpoint_evidence,
        verification=public_evidence,
        sandboxTestExecuted=False,
    )
    return 0


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")
    return repair(load_parameters())


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("CRITICAL", "ABN AMRO route repair refused", error=str(error))
        raise SystemExit(2) from error
