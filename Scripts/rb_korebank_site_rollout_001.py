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
HELM_NAMESPACE = "korenet"
HELM_RELEASE = "korenet-akskoreneet"
HELM_DEPLOYMENT = "korenet-akskoreneet-banking"
HELM_CONTAINER = "banking"
HELM_CHART = Path("Infrastructure/helm/korenet-umbrella")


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
    scope = parameters.get("rolloutScope", "canonical")
    if scope not in ("canonical", "both-sites-images"):
        raise RunbookError("rolloutScope must be canonical or both-sites-images")
    if intent.get("rolloutScope", "canonical") != scope:
        raise RunbookError("executionIntentObject.rolloutScope mismatch")
    if "execute" in parameters and not isinstance(parameters["execute"], bool):
        raise RunbookError("execute must be boolean")
    if scope == "both-sites-images":
        if parameters.get("helmChartSha256") != chart_sha256():
            raise RunbookError("helmChartSha256 does not match the packaged chart")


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


def validate_helm_plan(
    before: dict[str, Any], after: dict[str, Any], image: str
) -> None:
    for release in (before, after):
        if (
            release.get("name") != HELM_RELEASE
            or release.get("namespace") != HELM_NAMESPACE
        ):
            raise RunbookError("Helm release identity mismatch")
    if before.get("hooks", []) != after.get("hooks", []):
        raise RunbookError("Helm plan changes release hooks")

    def resources(release: dict[str, Any]) -> dict[tuple[str, str, str, str], Any]:
        manifest = release.get("manifest")
        if not isinstance(manifest, str) or not manifest.strip():
            raise RunbookError("Helm release manifest is missing")
        objects = {}
        for document in yaml.safe_load_all(manifest):
            if document is None:
                continue
            if not isinstance(document, dict):
                raise RunbookError("Helm manifest contains a non-object")
            metadata = document.get("metadata", {})
            key = (
                document.get("apiVersion"),
                document.get("kind"),
                metadata.get("namespace", HELM_NAMESPACE),
                metadata.get("name"),
            )
            if (
                not all(isinstance(value, str) and value for value in key)
                or key in objects
            ):
                raise RunbookError(
                    "Helm manifest has invalid or duplicate resource identity"
                )
            objects[key] = document
        return objects

    expected = copy.deepcopy(resources(before))
    target = expected.get(("apps/v1", "Deployment", HELM_NAMESPACE, HELM_DEPLOYMENT))
    if target is None:
        raise RunbookError("Helm banking Deployment is missing")
    containers = target["spec"]["template"]["spec"]["containers"]
    matches = [item for item in containers if item.get("name") == HELM_CONTAINER]
    if len(matches) != 1:
        raise RunbookError("Helm banking container is missing or duplicated")
    matches[0]["image"] = image
    if resources(after) != expected:
        raise RunbookError("Helm plan changes resources beyond the fixed banking image")


def chart_sha256() -> str:
    files = sorted(path for path in HELM_CHART.rglob("*") if path.is_file())
    if not files or any(path.is_symlink() for path in HELM_CHART.rglob("*")):
        raise RunbookError("Packaged Helm chart is empty or contains symlinks")
    entries = [
        [path.relative_to(HELM_CHART).as_posix(), file_sha256(path)] for path in files
    ]
    return hashlib.sha256(
        json.dumps(entries, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def helm_run(args: list[str]) -> str:
    result = subprocess.run(
        ["helm", *args], text=True, capture_output=True, timeout=240, check=False
    )
    if result.returncode != 0:
        raise RunbookError(
            f"Helm {args[0]} failed (exit {result.returncode}); output withheld"
        )
    return result.stdout


def helm(args: list[str]) -> dict[str, Any]:
    try:
        document = json.loads(helm_run(args))
    except json.JSONDecodeError as error:
        raise RunbookError("Helm returned invalid JSON; output withheld") from error
    if not isinstance(document, dict):
        raise RunbookError("Helm returned a non-object")
    return document


def helm_snapshot() -> dict[str, Any]:
    return helm(["status", HELM_RELEASE, "-n", HELM_NAMESPACE, "-o", "json"])


def helm_upgrade(image: str, *, dry_run: bool) -> dict[str, Any]:
    repository, digest = image.split("@", 1)
    args = [
        "upgrade",
        HELM_RELEASE,
        str(HELM_CHART),
        "-n",
        HELM_NAMESPACE,
        "--reuse-values",
        "--no-hooks",
        "--skip-crds",
        "--wait",
        "--timeout",
        "180s",
        "--set-string",
        f"banking.image.repository={repository}",
        "--set-string",
        f"banking.image.digest={digest}",
        "-o",
        "json",
    ]
    if dry_run:
        args.append("--dry-run=server")
    return helm(args)


def default_image_patch(snapshot: dict[str, Any], expected: str, desired: str) -> None:
    containers = snapshot["spec"]["template"]["spec"]["containers"]
    indices = [
        index for index, item in enumerate(containers) if item.get("name") == CONTAINER
    ]
    if len(indices) != 1:
        raise RunbookError("Default banking container is missing or duplicated")
    image_path = f"/spec/template/spec/containers/{indices[0]}/image"
    patch = [
        {"op": "test", "path": "/metadata/uid", "value": snapshot["metadata"]["uid"]},
        {"op": "test", "path": image_path, "value": expected},
        {"op": "replace", "path": image_path, "value": desired},
    ]
    result = kubectl(
        [
            "-n",
            NAMESPACE,
            "patch",
            "deployment",
            DEPLOYMENT,
            "--type=json",
            "-p",
            json.dumps(patch, separators=(",", ":")),
        ]
    )
    if result.returncode != 0:
        raise RunbookError("Default banking image compare-and-swap failed")
    result = kubectl(
        [
            "-n",
            NAMESPACE,
            "rollout",
            "status",
            f"deployment/{DEPLOYMENT}",
            "--timeout=180s",
        ],
        timeout=210,
    )
    if result.returncode != 0:
        raise RunbookError("Default banking rollout did not converge")


def verify_banking_hosts() -> dict[str, Any]:
    evidence = {}
    for host in (HOST, "banking.korenet.cloud"):
        statuses = {}
        for path in ("/health", "/health/ready", "/health/site-capabilities"):
            with urllib.request.urlopen(
                f"https://{host}{path}", timeout=20
            ) as response:
                if (
                    response.status != 200
                    or response.geturl() != f"https://{host}{path}"
                ):
                    raise RunbookError(f"{host}{path} failed direct health validation")
                document = json.load(response)
                if not isinstance(document, dict):
                    raise RunbookError(f"{host}{path} returned a non-object")
                if path == "/health" and document.get("status") != "ok":
                    raise RunbookError(f"{host} health contract failed")
                if path == "/health/site-capabilities" and (
                    document.get("canonicalHost") != host
                    or document.get("financialExecution") is not False
                ):
                    raise RunbookError(f"{host} capability contract failed")
                statuses[path] = response.status
        evidence[host] = statuses
    return evidence


def execute_both_images(
    parameters: dict[str, Any], mapping_evidence: dict[str, Any]
) -> int:
    image = parameters["bankingImage"]
    default_before = kube_json(NAMESPACE, "deployment", DEPLOYMENT)
    metadata = default_before["metadata"]
    if metadata.get("annotations", {}).get("meta.helm.sh/release-name"):
        raise RunbookError("Default banking Deployment unexpectedly belongs to Helm")
    old_images = [
        item["image"]
        for item in default_before["spec"]["template"]["spec"]["containers"]
        if item.get("name") == CONTAINER
    ]
    if len(old_images) != 1:
        raise RunbookError("Default banking container is missing or duplicated")
    helm_deployment = kube_json(HELM_NAMESPACE, "deployment", HELM_DEPLOYMENT)
    annotations = helm_deployment["metadata"].get("annotations", {})
    if (
        annotations.get("meta.helm.sh/release-name") != HELM_RELEASE
        or annotations.get("meta.helm.sh/release-namespace") != HELM_NAMESPACE
        or helm_deployment["metadata"]
        .get("labels", {})
        .get("app.kubernetes.io/managed-by")
        != "Helm"
    ):
        raise RunbookError("Banking Helm ownership mismatch")
    before = helm_snapshot()
    revision = before.get("version")
    if (
        type(revision) is not int
        or revision < 1
        or before.get("info", {}).get("status") != "deployed"
    ):
        raise RunbookError("Helm release is not at a deployed revision")
    live_containers = (
        helm_deployment.get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("containers", [])
    )
    live_images = [
        item.get("image")
        for item in live_containers
        if item.get("name") == HELM_CONTAINER
    ]
    if len(live_images) != 1 or not isinstance(live_images[0], str):
        raise RunbookError("Live Helm banking container is missing or duplicated")
    validate_helm_plan(before, before, live_images[0])
    proposed = helm_upgrade(image, dry_run=True)
    validate_helm_plan(before, proposed, image)
    if parameters.get("execute") is not True:
        emit(
            "LOW",
            "Two-site banking image dry-run completed",
            mode="DRY_RUN",
            image=image,
            helmRevision=revision,
            mappingEvidence=mapping_evidence,
            helmChartSha256=parameters["helmChartSha256"],
            ingressMutation=False,
        )
        return 0

    if (
        helm_snapshot() != before
        or kube_json(NAMESPACE, "deployment", DEPLOYMENT) != default_before
        or kube_json(HELM_NAMESPACE, "deployment", HELM_DEPLOYMENT) != helm_deployment
    ):
        raise RunbookError("Banking state changed after preflight; refusing rollout")
    helm_attempted = False
    default_attempted = False
    try:
        helm_attempted = True
        applied = helm_upgrade(image, dry_run=False)
        validate_helm_plan(before, applied, image)
        if applied.get("version") != revision + 1:
            raise RunbookError("Helm revision did not advance exactly once")
        default_attempted = True
        default_image_patch(default_before, old_images[0], image)
        validation = verify_banking_hosts()
    except Exception as error:
        rollback_errors = []
        if default_attempted:
            try:
                current = kube_json(NAMESPACE, "deployment", DEPLOYMENT)
                images = [
                    item.get("image")
                    for item in current["spec"]["template"]["spec"]["containers"]
                    if item.get("name") == CONTAINER
                ]
                if images != [old_images[0]]:
                    default_image_patch(default_before, image, old_images[0])
            except Exception as rollback_error:
                rollback_errors.append(
                    type(rollback_error).__name__ + ": default rollback failed"
                )
        if helm_attempted:
            try:
                current = helm_snapshot()
                if current.get("version") != revision:
                    if current.get("version") != revision + 1:
                        raise RunbookError("Concurrent Helm revision; rollback refused")
                    validate_helm_plan(before, current, image)
                    rollback_args = [
                        "rollback",
                        HELM_RELEASE,
                        str(revision),
                        "-n",
                        HELM_NAMESPACE,
                        "--no-hooks",
                        "--wait",
                        "--timeout",
                        "180s",
                    ]
                    helm_run(rollback_args)
            except Exception as rollback_error:
                rollback_errors.append(
                    type(rollback_error).__name__ + ": Helm rollback failed or refused"
                )
        raise RunbookError(
            f"Two-site banking rollout failed; cause={type(error).__name__}; rollback errors={rollback_errors}"
        ) from error
    emit(
        "HIGH",
        "Two-site banking image rollout completed",
        mode="EXECUTE",
        image=image,
        operatorIdentity=parameters["operatorIdentity"],
        reason=parameters["reason"],
        helmRevision=revision + 1,
        helmChartSha256=parameters["helmChartSha256"],
        mappingEvidence=mapping_evidence,
        validationResult=validation,
        ingressMutation=False,
    )
    return 0


def execute(parameters: dict[str, Any]) -> int:
    validate_parameters(parameters)
    mapping_evidence = validate_mapping_contracts()
    if parameters.get("rolloutScope") == "both-sites-images":
        return execute_both_images(parameters, mapping_evidence)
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
