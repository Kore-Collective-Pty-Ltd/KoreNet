#!/usr/bin/env python3
"""RB-KOREPULSE-ROLLOUT-001: deterministic, health-gated KorePulse rollout."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

RUNBOOK_ID = "RB-KOREPULSE-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "korenet"
RELEASE = "korenet-akskoreneet"
DEPLOYMENT = "korenet-akskoreneet-korepulse"
CONTAINER = "korepulse"
SERVICE = "korenet-akskoreneet-korepulse"
CANONICAL_INGRESS = "korenet-akskoreneet-korepulse"
LEGACY_INGRESS = "korepulse"
PUBLIC_HEALTH_URL = "https://korepulse.korenet.cloud/health"
CHART = Path("Infrastructure/helm/korenet-umbrella/charts/korepulse")
CHART_FILES = (
    Path("Chart.yaml"),
    Path("values.yaml"),
    Path("templates/_helpers.tpl"),
    Path("templates/deployment.yaml"),
    Path("templates/service.yaml"),
    Path("templates/ingress.yaml"),
)
IMAGE_RE = re.compile(r"^korenetsacr\.azurecr\.io/korepulse@sha256:[a-f0-9]{64}$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
CORRELATION_RE = re.compile(
    r"^[a-f0-9]{8}-[a-f0-9]{4}-[1-5][a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$"
)
RESOURCES = (
    ("deployment", DEPLOYMENT),
    ("service", SERVICE),
    ("ingress", CANONICAL_INGRESS),
    ("ingress", LEGACY_INGRESS),
)
APPLIED_RESOURCES = RESOURCES[:3]


class RunbookError(RuntimeError):
    def __init__(self, message: str, exit_code: int = 10) -> None:
        super().__init__(message)
        self.exit_code = exit_code


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "korepulse.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                **extra,
            },
            indent=2,
        )
    )


def run(args: list[str], timeout: int = 600) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def failure_detail(result: subprocess.CompletedProcess[str]) -> str:
    return (result.stderr or result.stdout or "").strip()[-3000:]


def chart_sha256(chart_root: Path) -> str:
    digest = hashlib.sha256()
    for relative in CHART_FILES:
        path = chart_root / relative
        if not path.is_file():
            raise RunbookError(f"Reviewed chart file missing: {relative}", 6)
        digest.update(relative.as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def load_parameters() -> dict[str, Any]:
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("Invalid parameters JSON", 4) from error
    if not isinstance(parameters, dict):
        raise RunbookError("Runbook parameters must be an object", 4)
    image = parameters.get("image")
    if not isinstance(image, str) or not IMAGE_RE.fullmatch(image):
        raise RunbookError("image must be the immutable KorePulse ACR digest", 5)
    reviewed_hash = parameters.get("chartSha256")
    if not isinstance(reviewed_hash, str) or not SHA256_RE.fullmatch(reviewed_hash):
        raise RunbookError("chartSha256 must be a lowercase SHA-256", 7)
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or intent.get("runbookId") != RUNBOOK_ID:
        raise RunbookError("executionIntentObject must bind the rollout runbook", 8)
    if intent.get("movesMoney") is not False:
        raise RunbookError("executionIntentObject.movesMoney must be false", 8)
    execute = parameters.get("execute", False)
    if not isinstance(execute, bool):
        raise RunbookError("execute must be a boolean", 9)
    return {
        "image": image,
        "chartSha256": reviewed_hash,
        "executionIntentObject": intent,
        "execute": execute,
    }


def snapshot_resources(directory: Path) -> dict[tuple[str, str], bool]:
    existed: dict[tuple[str, str], bool] = {}
    for resource_type, name in RESOURCES:
        result = run(
            ["kubectl", "get", resource_type, name, "-n", NAMESPACE, "-o", "json"]
        )
        key = (resource_type, name)
        existed[key] = result.returncode == 0
        if result.returncode == 0:
            (directory / f"{resource_type}-{name}.json").write_bytes(
                result.stdout.encode("utf-8")
            )
    return existed


def rollback(directory: Path, existed: dict[tuple[str, str], bool]) -> list[str]:
    outcomes: list[str] = []
    for resource_type, name in reversed(RESOURCES):
        if existed[(resource_type, name)]:
            result = run(
                [
                    "kubectl",
                    "apply",
                    "-f",
                    str(directory / f"{resource_type}-{name}.json"),
                ]
            )
            outcomes.append(
                f"restore {resource_type}/{name}: {result.returncode} {failure_detail(result)}".rstrip()
            )
        else:
            result = run(
                [
                    "kubectl",
                    "delete",
                    resource_type,
                    name,
                    "-n",
                    NAMESPACE,
                    "--ignore-not-found=true",
                ]
            )
            outcomes.append(
                f"delete {resource_type}/{name}: {result.returncode} {failure_detail(result)}".rstrip()
            )
    return outcomes


def render_chart(chart_root: Path, image: str) -> str:
    repository, digest = image.split("@", 1)
    result = run(
        [
            "helm",
            "template",
            RELEASE,
            str(chart_root),
            "--namespace",
            NAMESPACE,
            "--set-string",
            f"image.repository={repository}",
            "--set-string",
            f"image.digest={digest}",
            "--set",
            "autoscaling.enabled=false",
            "--show-only",
            "templates/deployment.yaml",
            "--show-only",
            "templates/service.yaml",
            "--show-only",
            "templates/ingress.yaml",
        ]
    )
    if result.returncode != 0:
        raise RunbookError(
            f"KorePulse Helm rendering failed: {failure_detail(result)}", 10
        )
    validate_rendered_resources(result.stdout, image)
    return result.stdout


def validate_rendered_resources(rendered: str, image: str) -> None:
    documents = [item for item in yaml.safe_load_all(rendered) if item]
    identities = {
        (str(item.get("kind", "")).lower(), item.get("metadata", {}).get("name"))
        for item in documents
    }
    if identities != set(APPLIED_RESOURCES):
        raise RunbookError(
            "Rendered chart escaped the fixed KorePulse resource scope", 10
        )
    deployment = next(item for item in documents if item["kind"] == "Deployment")
    container = next(
        item
        for item in deployment["spec"]["template"]["spec"]["containers"]
        if item["name"] == CONTAINER
    )
    ports = {item["name"]: item["containerPort"] for item in container["ports"]}
    service = next(item for item in documents if item["kind"] == "Service")
    service_ports = service["spec"]["ports"]
    service_ports_by_name = {item.get("name"): item for item in service_ports}
    if len(service_ports) != 2 or set(service_ports_by_name) != {"http", "grpc"}:
        raise RunbookError(
            "Rendered KorePulse Service must expose exactly named http and grpc ports",
            10,
        )
    http_port = service_ports_by_name["http"]
    grpc_port = service_ports_by_name["grpc"]
    if (
        container.get("image") != image
        or ports.get("http") != 8081
        or ports.get("grpc") != 50051
        or http_port.get("port") != 8080
        or http_port.get("targetPort") != "http"
        or grpc_port.get("port") != 50051
        or grpc_port.get("targetPort") != "grpc"
    ):
        raise RunbookError(
            "Rendered KorePulse image or service port contract failed", 10
        )


def verify_service_contract() -> dict[str, Any]:
    service_result = run(
        ["kubectl", "get", "service", SERVICE, "-n", NAMESPACE, "-o", "json"]
    )
    deployment_result = run(
        ["kubectl", "get", "deployment", DEPLOYMENT, "-n", NAMESPACE, "-o", "json"]
    )
    if service_result.returncode != 0 or deployment_result.returncode != 0:
        raise RuntimeError("KorePulse deployment/service lookup failed")
    service = json.loads(service_result.stdout)
    deployment = json.loads(deployment_result.stdout)
    service_ports = service["spec"]["ports"]
    service_ports_by_name = {item.get("name"): item for item in service_ports}
    if len(service_ports) != 2 or set(service_ports_by_name) != {"http", "grpc"}:
        raise RuntimeError(
            "Live KorePulse Service must expose exactly named http and grpc ports"
        )
    http_port = service_ports_by_name["http"]
    grpc_port = service_ports_by_name["grpc"]
    container = next(
        item
        for item in deployment["spec"]["template"]["spec"]["containers"]
        if item["name"] == CONTAINER
    )
    container_ports = {item["name"]: item for item in container["ports"]}
    if (
        http_port["port"] != 8080
        or http_port["targetPort"] != "http"
        or grpc_port["port"] != 50051
        or grpc_port["targetPort"] != "grpc"
        or container_ports.get("http", {}).get("containerPort") != 8081
        or container_ports.get("grpc", {}).get("containerPort") != 50051
    ):
        raise RuntimeError("Live KorePulse service port contract failed")
    return {
        "servicePort": 8080,
        "targetPort": "http",
        "containerPort": 8081,
    }


def fetch_health(url: str) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=15) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if response.status != 200 or payload.get("status") != "healthy":
        raise RuntimeError(f"KorePulse health contract failed for {url}")
    return payload


def verify_health() -> dict[str, Any]:
    return {
        "serviceContract": verify_service_contract(),
        "internal": fetch_health(
            f"http://{SERVICE}.{NAMESPACE}.svc.cluster.local:8080/health"
        ),
        "public": fetch_health(PUBLIC_HEALTH_URL),
    }


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "").lower()
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    if not CORRELATION_RE.fullmatch(correlation_id):
        emit("REJECTED", correlation_id, "Correlation ID must be a UUID")
        return 4
    try:
        parameters = load_parameters()
        repo_root = Path(os.environ.get("REPO_ROOT", Path.cwd()))
        chart_root = repo_root / CHART
        actual_chart_hash = chart_sha256(chart_root)
        if parameters["chartSha256"] != actual_chart_hash:
            raise RunbookError("KorePulse chart SHA-256 mismatch", 7)
        rendered = render_chart(chart_root, parameters["image"])
        plan = {
            "namespace": NAMESPACE,
            "deployment": DEPLOYMENT,
            "container": CONTAINER,
            "service": SERVICE,
            "canonicalIngress": CANONICAL_INGRESS,
            "legacyIngressRemovedAfterHealth": LEGACY_INGRESS,
            "image": parameters["image"],
            "chartSha256": actual_chart_hash,
            "mutatesArgoApplication": False,
        }
        if parameters["execute"] is not True:
            emit(
                "COMPLETED",
                correlation_id,
                "KorePulse rollout dry-run completed",
                mode="DRY_RUN",
                plan=plan,
            )
            return 0

        with tempfile.TemporaryDirectory(prefix="korepulse-rollout-") as temp:
            directory = Path(temp)
            rendered_path = directory / "korepulse.yaml"
            rendered_path.write_text(rendered, encoding="utf-8")
            existed = snapshot_resources(directory)
            dry_run = run(
                [
                    "kubectl",
                    "apply",
                    "--dry-run=server",
                    "-n",
                    NAMESPACE,
                    "-f",
                    str(rendered_path),
                    "-o",
                    "name",
                ]
            )
            if dry_run.returncode != 0:
                raise RunbookError(
                    f"Server-side dry-run failed: {failure_detail(dry_run)}", 11
                )
            try:
                applied = run(
                    ["kubectl", "apply", "-n", NAMESPACE, "-f", str(rendered_path)]
                )
                if applied.returncode != 0:
                    raise RuntimeError(failure_detail(applied))
                rollout = run(
                    [
                        "kubectl",
                        "rollout",
                        "status",
                        f"deployment/{DEPLOYMENT}",
                        "-n",
                        NAMESPACE,
                        "--timeout=300s",
                    ]
                )
                if rollout.returncode != 0:
                    raise RuntimeError(failure_detail(rollout))
                health_before_cleanup = verify_health()
                delete_legacy = run(
                    [
                        "kubectl",
                        "delete",
                        "ingress",
                        LEGACY_INGRESS,
                        "-n",
                        NAMESPACE,
                        "--ignore-not-found=true",
                    ]
                )
                if delete_legacy.returncode != 0:
                    raise RuntimeError(failure_detail(delete_legacy))
                health_after_cleanup = verify_health()
            except Exception as error:
                outcomes = rollback(directory, existed)
                emit(
                    "FAILED",
                    correlation_id,
                    "KorePulse rollout failed; all touched resources restored",
                    error=str(error),
                    rollback=outcomes,
                )
                return 12

        emit(
            "COMPLETED",
            correlation_id,
            "KorePulse rollout completed",
            mode="EXECUTE",
            plan=plan,
            healthBeforeLegacyCleanup=health_before_cleanup,
            healthAfterLegacyCleanup=health_after_cleanup,
        )
        return 0
    except RunbookError as error:
        emit("REJECTED", correlation_id, str(error))
        return error.exit_code
    except Exception as error:
        emit("FAILED", correlation_id, "Unexpected KorePulse rollout failure")
        print(f"{type(error).__name__}: {error}", file=os.sys.stderr)
        return 20


if __name__ == "__main__":
    raise SystemExit(main())
