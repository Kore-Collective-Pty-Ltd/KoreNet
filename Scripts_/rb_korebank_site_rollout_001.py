#!/usr/bin/env python3
"""Governed KoreBank site rollout: image, canonical ingress, and validation."""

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

RUNBOOK_ID = "RB-KOREBANK-SITE-ROLLOUT-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "DEPLOY_KOREBANK_SITE"
NAMESPACE = "default"
DEPLOYMENT = "banking-portal"
CONTAINER = "banking-portal"
CANONICAL_INGRESS = ("default", "banking-portal")
OTHER_INGRESSES = (
    ("default", "banking"),
    ("korenet", "korenet-akskoreneet-banking"),
)
HOST = "korebank.korenet.cloud"
PIPELINE_MAP = Path("config/pipeline-project-domain-map.yaml")
FLEET_INVENTORY = Path("config/fleet/service-inventory.option3.yaml")
IMAGE_PATTERN = re.compile(
    r"^korenetsacr\.azurecr\.io/korebank-portal@sha256:[a-f0-9]{64}$"
)
SHA256 = re.compile(r"^[a-f0-9]{64}$")


class RunbookError(RuntimeError):
    """Fail-closed KoreBank rollout error."""


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "korebank.site.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "korebank-site-rollout-runbook",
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


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_parameters() -> dict[str, Any]:
    try:
        value = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is invalid JSON") from error
    if not isinstance(value, dict):
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS must be an object")
    return value


def validate_parameters(parameters: dict[str, Any]) -> None:
    image = parameters.get("bankingImage")
    if not isinstance(image, str) or not IMAGE_PATTERN.fullmatch(image):
        raise RunbookError(
            "bankingImage must be an immutable korebank-portal ACR digest"
        )
    for name, path in (
        ("pipelineMapSha256", PIPELINE_MAP),
        ("fleetInventorySha256", FLEET_INVENTORY),
    ):
        value = parameters.get(name)
        if not isinstance(value, str) or not SHA256.fullmatch(value):
            raise RunbookError(f"{name} must be a lowercase SHA-256 digest")
        if value != file_sha256(path):
            raise RunbookError(f"{name} does not match the packaged source")
    operator = parameters.get("operatorIdentity")
    reason = parameters.get("reason")
    if not isinstance(operator, str) or not (3 <= len(operator.strip()) <= 160):
        raise RunbookError("operatorIdentity must be 3-160 characters")
    if not isinstance(reason, str) or not (10 <= len(reason.strip()) <= 500):
        raise RunbookError("reason must be 10-500 characters")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise RunbookError("executionIntentObject is required")
    if intent.get("runbookId") != RUNBOOK_ID:
        raise RunbookError("executionIntentObject.runbookId mismatch")
    if intent.get("requestedAction") != REQUESTED_ACTION:
        raise RunbookError(
            f"executionIntentObject.requestedAction must be {REQUESTED_ACTION}"
        )
    if intent.get("verificationOnly") is not False:
        raise RunbookError("executionIntentObject.verificationOnly must be false")


def validate_mapping_contracts() -> dict[str, Any]:
    pipeline = yaml.safe_load(PIPELINE_MAP.read_text(encoding="utf-8"))
    fleet = yaml.safe_load(FLEET_INVENTORY.read_text(encoding="utf-8"))
    banking_domains = pipeline.get("ownership", {}).get("KoreBank")
    expected_domains = ["CRM", "KCM1", "KCM2", "Trading", "NCD"]
    if banking_domains != expected_domains:
        raise RunbookError(
            "Pipeline Project must map KoreBank to CRM, KCM1, KCM2, Trading, and NCD"
        )
    if pipeline.get("ownership", {}).get("Cards") != ["CRM"]:
        raise RunbookError("Pipeline Project must map Cards to CRM")
    korebank_package = (
        pipeline.get("packages", {})
        .get("payroll_website_korebank_cloud", {})
        .get("owningDomains")
    )
    if korebank_package != expected_domains:
        raise RunbookError(
            "Pipeline Project KoreBank package must include CRM, KCM1, KCM2, Trading, and NCD"
        )

    def contains_host(value: Any) -> bool:
        if isinstance(value, dict):
            return value.get("host") == HOST or any(
                contains_host(item) for item in value.values()
            )
        if isinstance(value, list):
            return any(contains_host(item) for item in value)
        return False

    if not contains_host(fleet):
        raise RunbookError("Fleet inventory does not register korebank.korenet.cloud")
    return {
        "pipelineMapSha256": file_sha256(PIPELINE_MAP),
        "fleetInventorySha256": file_sha256(FLEET_INVENTORY),
        "bankingOwner": "CRM",
        "bankingIntegrations": ["KCM1", "KCM2", "Trading", "NCD"],
        "cardsOwner": "CRM",
        "host": HOST,
    }


def kubectl(
    args: list[str], *, stdin: str | None = None, timeout: int = 180
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["kubectl", *args],
        input=stdin,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def kube_json(namespace: str, kind: str, name: str) -> dict[str, Any]:
    result = kubectl(["-n", namespace, "get", kind, name, "-o", "json"])
    if result.returncode != 0:
        raise RunbookError(
            f"Failed to read {namespace}/{kind}/{name}: "
            f"{(result.stderr or result.stdout)[-1000:]}"
        )
    try:
        document = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError(
            f"{namespace}/{kind}/{name} returned malformed JSON"
        ) from error
    if not isinstance(document, dict):
        raise RunbookError(f"{namespace}/{kind}/{name} was not an object")
    return document


def current_image() -> str:
    deployment = kube_json(NAMESPACE, "deployment", DEPLOYMENT)
    for container in deployment["spec"]["template"]["spec"]["containers"]:
        if container.get("name") == CONTAINER:
            return str(container.get("image", ""))
    raise RunbookError("banking-portal container is missing")


def set_image(image: str) -> None:
    updated = kubectl(
        [
            "-n",
            NAMESPACE,
            "set",
            "image",
            f"deployment/{DEPLOYMENT}",
            f"{CONTAINER}={image}",
        ]
    )
    if updated.returncode != 0:
        raise RunbookError(f"Image update failed: {updated.stderr[-1000:]}")
    rollout = kubectl(
        [
            "-n",
            NAMESPACE,
            "rollout",
            "status",
            f"deployment/{DEPLOYMENT}",
            "--timeout=300s",
        ],
        timeout=330,
    )
    if rollout.returncode != 0:
        raise RunbookError(f"Banking rollout failed: {rollout.stderr[-1000:]}")


def canonical_ingress(document: dict[str, Any]) -> dict[str, Any]:
    desired = copy.deepcopy(document)
    rules = desired.get("spec", {}).get("rules", [])
    if len(rules) != 1:
        raise RunbookError("Canonical banking ingress must have exactly one rule")
    rules[0]["host"] = HOST
    tls = desired.get("spec", {}).get("tls", [])
    if len(tls) != 1:
        raise RunbookError("Canonical banking ingress must have exactly one TLS entry")
    tls[0]["hosts"] = [HOST]
    return desired


def without_canonical_host(document: dict[str, Any]) -> dict[str, Any]:
    desired = copy.deepcopy(document)
    desired["spec"]["rules"] = [
        rule for rule in desired["spec"].get("rules", []) if rule.get("host") != HOST
    ]
    for tls in desired["spec"].get("tls", []):
        tls["hosts"] = [host for host in tls.get("hosts", []) if host != HOST]
    return desired


def replace_ingress(snapshot: dict[str, Any]) -> None:
    desired = copy.deepcopy(snapshot)
    metadata = desired["metadata"]
    namespace = metadata["namespace"]
    name = metadata["name"]
    current = kube_json(namespace, "ingress", name)
    metadata["resourceVersion"] = current["metadata"]["resourceVersion"]
    for field in ("creationTimestamp", "generation", "managedFields", "uid"):
        metadata.pop(field, None)
    desired.pop("status", None)
    result = kubectl(
        ["-n", namespace, "replace", "-f", "-"],
        stdin=json.dumps(desired, separators=(",", ":")),
    )
    if result.returncode != 0:
        raise RunbookError(
            f"Failed to replace {namespace}/ingress/{name}: {result.stderr[-1000:]}"
        )


def http_json(path: str) -> tuple[int, dict[str, Any]]:
    request = urllib.request.Request(f"https://{HOST}{path}", method="GET")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            status = response.status
            content_type = response.headers.get("Content-Type", "")
            body = response.read()
    except urllib.error.HTTPError as error:
        status = error.code
        content_type = error.headers.get("Content-Type", "")
        body = error.read()
    if "application/json" not in content_type.lower():
        raise RunbookError(f"{path} did not return JSON")
    return status, json.loads(body.decode("utf-8"))


def verify_public() -> dict[str, Any]:
    health_status, health = http_json("/health")
    capability_status, capabilities = http_json("/health/site-capabilities")
    if health_status != 200 or health.get("status") != "ok":
        raise RunbookError("KoreBank health contract failed")
    expected_presentation = {"Cards & Vault", "Vaults & Wallets", "Payment Rails"}
    pipeline_project = capabilities.get("pipelineProject")
    if not isinstance(pipeline_project, dict):
        raise RunbookError("KoreBank site capability contract failed")
    # Banking is CRM-owned with KCM1/KCM2 integrations, per the eight-domain map.
    pipeline_ok = (
        pipeline_project.get("owner") == "CRM"
        and pipeline_project.get("capability") == "Banking"
        and list(pipeline_project.get("integrations", [])) == ["KCM1", "KCM2"]
    )
    if (
        capability_status != 200
        or capabilities.get("canonicalHost") != HOST
        or not pipeline_ok
        or set(capabilities.get("presentation", [])) != expected_presentation
        or capabilities.get("financialExecution") is not False
    ):
        raise RunbookError("KoreBank site capability contract failed")
    critical: dict[str, int] = {}
    no_redirect = urllib.request.build_opener(_NoRedirect)
    for path in capabilities.get("criticalRoutes", []):
        try:
            with no_redirect.open(f"https://{HOST}{path}", timeout=20) as response:
                status = response.status
        except urllib.error.HTTPError as error:
            status = error.code
        if status >= 500:
            raise RunbookError(f"Critical route {path} returned HTTP {status}")
        critical[path] = status
    return {"health": health, "capabilities": capabilities, "criticalRoutes": critical}


def verify_public_with_retry(
    attempts: int = 6, delay_seconds: float = 5.0
) -> dict[str, Any]:
    """Allow ingress endpoints to converge after the Deployment is ready."""
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            return verify_public()
        except (
            RunbookError,
            TimeoutError,
            urllib.error.URLError,
            json.JSONDecodeError,
        ) as error:
            last_error = error
            if attempt == attempts:
                break
            emit(
                "MEDIUM",
                "KoreBank public validation pending endpoint convergence",
                attempt=attempt,
                attempts=attempts,
                error=f"{type(error).__name__}: {error}",
            )
            time.sleep(delay_seconds)
    assert last_error is not None
    raise last_error


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        return None


def verify_exclusive_owner() -> list[str]:
    # Compact snapshot: a cluster-wide `-o json` ingress dump blocks the event
    # loop long enough for the executor liveness probe to fail mid-execution.
    result = kubectl(
        [
            "get",
            "ingress",
            "-A",
            "-o",
            "custom-columns=NS:.metadata.namespace,NAME:.metadata.name,HOSTS:.spec.rules[*].host",
            "--no-headers",
        ]
    )
    if result.returncode != 0:
        raise RunbookError("Failed to list ingress ownership")
    owners = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        row = line.split()
        if len(row) != 3:
            raise RunbookError("Ingress ownership output malformed")
        namespace, name, hosts = row
        if HOST in hosts.split(","):
            owners.append(f"{namespace}/{name}")
    owners.sort()
    expected = [f"{CANONICAL_INGRESS[0]}/{CANONICAL_INGRESS[1]}"]
    if owners != expected:
        raise RunbookError(f"KoreBank ingress ownership is not exclusive: {owners}")
    return owners


def execute(parameters: dict[str, Any]) -> int:
    validate_parameters(parameters)
    mapping_evidence = validate_mapping_contracts()
    old_image = current_image()
    canonical_before = kube_json(CANONICAL_INGRESS[0], "ingress", CANONICAL_INGRESS[1])
    other_before = [
        kube_json(namespace, "ingress", name) for namespace, name in OTHER_INGRESSES
    ]
    dry_run = parameters.get("execute") is not True
    if dry_run:
        emit(
            "LOW",
            "KoreBank site rollout dry-run completed",
            mode="DRY_RUN",
            operatorIdentity=parameters["operatorIdentity"],
            reason=parameters["reason"],
            currentImage=old_image,
            requestedImage=parameters["bankingImage"],
            mappingEvidence=mapping_evidence,
        )
        return 0

    image_changed = False
    canonical_changed = False
    changed_other: list[dict[str, Any]] = []
    try:
        image_changed = True
        set_image(parameters["bankingImage"])
        replace_ingress(canonical_ingress(canonical_before))
        canonical_changed = True
        for snapshot in other_before:
            desired = without_canonical_host(snapshot)
            if desired != snapshot:
                replace_ingress(desired)
                changed_other.append(snapshot)
        owners = verify_exclusive_owner()
        validation = verify_public_with_retry()
    except Exception as error:
        rollback_errors: list[str] = []
        for snapshot in reversed(changed_other):
            try:
                replace_ingress(snapshot)
            except Exception as rollback_error:  # noqa: BLE001
                rollback_errors.append(str(rollback_error))
        if canonical_changed:
            try:
                replace_ingress(canonical_before)
            except Exception as rollback_error:  # noqa: BLE001
                rollback_errors.append(str(rollback_error))
        if image_changed:
            try:
                set_image(old_image)
            except Exception as rollback_error:  # noqa: BLE001
                rollback_errors.append(str(rollback_error))
        raise RunbookError(
            "KoreBank site rollout failed; "
            f"cause={type(error).__name__}: {error}; "
            f"rollback errors={rollback_errors}"
        ) from error

    emit(
        "HIGH",
        "KoreBank site rollout completed",
        mode="EXECUTE",
        operatorIdentity=parameters["operatorIdentity"],
        reason=parameters["reason"],
        image=parameters["bankingImage"],
        ingressOwners=owners,
        mappingEvidence=mapping_evidence,
        validationResult=validation,
    )
    return 0


def main() -> int:
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID mismatch")
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")
    return execute(load_parameters())


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("CRITICAL", "KoreBank site rollout refused", error=str(error))
        raise SystemExit(2) from error
