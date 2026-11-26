#!/usr/bin/env python3
"""Governed Standard Bank edge Let's Encrypt certificate deployment."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-STANDARDBANK-EDGE-LETSENCRYPT-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
HOST = "standardbank.edge.korenet.cloud"
NAMESPACE = "korenet"
CERTIFICATE_NAME = "standardbank-edge-korenet-cloud-tls"
INGRESS_NAME = "standardbank-edge"
TLS_SECRET_NAME = "standardbank-edge-korenet-cloud-tls"
ISSUER_NAME = "azure-sp-issuer"
BACKEND_SERVICE_NAME = "korenet-api"
MANIFEST = Path("deploy/k8s/standardbank-edge.yaml")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
SNAPSHOT_RESOURCES = (
    ("secret", TLS_SECRET_NAME),
    ("certificate", CERTIFICATE_NAME),
    ("ingress", INGRESS_NAME),
)


class RunbookError(RuntimeError):
    """Fail-closed runbook error."""


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "standardbank.edge.letsencrypt",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "standardbank-edge-letsencrypt-runbook",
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


def repo_root() -> Path:
    return Path(os.getenv("REPO_ROOT", Path.cwd())).resolve()


def load_parameters() -> dict[str, Any]:
    try:
        value = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is not valid JSON") from error
    if not isinstance(value, dict):
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return value


def require_gates(parameters: dict[str, Any]) -> None:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or not intent:
        raise RunbookError("executionIntentObject must be a non-empty object")
    if intent.get("runbookId") not in (None, RUNBOOK_ID):
        raise RunbookError("executionIntentObject.runbookId mismatch")


def run_kubectl(args: list[str], timeout: int = 180) -> subprocess.CompletedProcess[str]:
    executable = shutil.which("kubectl")
    if not executable:
        raise RunbookError("kubectl is not available")
    result = subprocess.run(
        [executable, *args],
        cwd=repo_root(),
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    emit(
        "LOW" if result.returncode == 0 else "HIGH",
        "kubectl command completed",
        command=["kubectl", *args],
        returnCode=result.returncode,
        stdoutTail=result.stdout[-1500:],
        stderrTail=result.stderr[-1500:],
    )
    return result


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require_manifest_hash(parameters: dict[str, Any], path: Path) -> str:
    expected = parameters.get("manifestSha256")
    if not isinstance(expected, str) or not SHA256_RE.fullmatch(expected):
        raise RunbookError("manifestSha256 must be a lowercase SHA-256 digest")
    actual = file_sha256(path)
    if actual != expected:
        raise RunbookError(
            f"manifestSha256 mismatch for {path.as_posix()}: expected {expected}, got {actual}"
        )
    return actual


def get_resource(kind: str, name: str) -> dict[str, Any] | None:
    result = run_kubectl(["-n", NAMESPACE, "get", kind, name, "-o", "json"])
    if result.returncode != 0:
        if "NotFound" in result.stderr or "not found" in result.stderr.lower():
            return None
        raise RunbookError(f"Unable to read {NAMESPACE}/{kind}/{name}")
    try:
        document = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError(f"Malformed JSON for {NAMESPACE}/{kind}/{name}") from error
    if not isinstance(document, dict):
        raise RunbookError(f"Invalid resource for {NAMESPACE}/{kind}/{name}")
    return document


def sanitize_resource(document: dict[str, Any]) -> dict[str, Any]:
    result = json.loads(json.dumps(document))
    result.pop("status", None)
    metadata = result.get("metadata", {})
    for key in ("creationTimestamp", "generation", "managedFields", "resourceVersion", "uid"):
        metadata.pop(key, None)
    annotations = metadata.get("annotations", {})
    annotations.pop("kubectl.kubernetes.io/last-applied-configuration", None)
    return result


def apply_document(document: dict[str, Any]) -> None:
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", delete=False, encoding="utf-8"
    ) as stream:
        json.dump(document, stream)
        path = Path(stream.name)
    try:
        result = run_kubectl(["apply", "-f", str(path)])
        if result.returncode != 0:
            raise RunbookError("Failed to restore a Standard Bank edge resource")
    finally:
        path.unlink(missing_ok=True)


def apply_manifest(path: Path, dry_run: bool = False) -> None:
    args = ["apply"]
    if dry_run:
        args.extend(["--dry-run=server", "--validate=true"])
    args.extend(["-f", str(path)])
    result = run_kubectl(args)
    if result.returncode != 0:
        action = "Server dry-run" if dry_run else "Apply"
        raise RunbookError(f"{action} failed for {path.as_posix()}")


def verify_prerequisites() -> None:
    issuer = run_kubectl(["get", "clusterissuer", ISSUER_NAME, "-o", "json"])
    if issuer.returncode != 0:
        raise RunbookError(f"ClusterIssuer {ISSUER_NAME} is unavailable")
    try:
        issuer_document = json.loads(issuer.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError("ClusterIssuer response is malformed") from error
    ready = any(
        condition.get("type") == "Ready" and condition.get("status") == "True"
        for condition in issuer_document.get("status", {}).get("conditions", [])
    )
    if not ready:
        raise RunbookError(f"ClusterIssuer {ISSUER_NAME} is not Ready")
    if get_resource("service", BACKEND_SERVICE_NAME) is None:
        raise RunbookError(f"Backend service {NAMESPACE}/{BACKEND_SERVICE_NAME} is missing")


def verify_ingress_contract() -> None:
    document = get_resource("ingress", INGRESS_NAME)
    if document is None:
        raise RunbookError("Standard Bank edge Ingress is missing")
    spec = document.get("spec", {})
    rules = spec.get("rules", [])
    if len(rules) != 1 or rules[0].get("host") != HOST:
        raise RunbookError("Standard Bank edge Ingress host contract is invalid")
    expected_paths = {"/api/v1/standardbank", "/health"}
    paths = rules[0].get("http", {}).get("paths", [])
    if {path.get("path") for path in paths} != expected_paths:
        raise RunbookError("Standard Bank edge Ingress route contract is incomplete")
    for path in paths:
        service = path.get("backend", {}).get("service", {})
        if service != {"name": BACKEND_SERVICE_NAME, "port": {"number": 8080}}:
            raise RunbookError("Standard Bank edge Ingress backend contract is invalid")
    if spec.get("tls") != [{"hosts": [HOST], "secretName": TLS_SECRET_NAME}]:
        raise RunbookError("Standard Bank edge Ingress TLS contract is invalid")


def wait_for_certificate(timeout_seconds: int) -> None:
    result = run_kubectl(
        [
            "-n",
            NAMESPACE,
            "wait",
            f"certificate/{CERTIFICATE_NAME}",
            "--for=condition=Ready",
            f"--timeout={timeout_seconds}s",
        ],
        timeout=timeout_seconds + 30,
    )
    if result.returncode != 0:
        raise RunbookError("Let's Encrypt Certificate did not become Ready")
    if get_resource("secret", TLS_SECRET_NAME) is None:
        raise RunbookError("cert-manager did not create the Standard Bank TLS Secret")


def verify_https() -> int:
    request = urllib.request.Request(f"https://{HOST}/health", method="GET")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            status = response.status
    except urllib.error.HTTPError as error:
        status = error.code
    except Exception as error:
        raise RunbookError(f"Standard Bank edge HTTPS verification failed: {error}") from error
    if status != 200:
        raise RunbookError(f"Unexpected Standard Bank edge status: HTTP {status}")
    return status


def restore_resources(snapshots: dict[tuple[str, str], dict[str, Any] | None]) -> list[str]:
    errors: list[str] = []
    for kind, name in reversed(SNAPSHOT_RESOURCES):
        snapshot = snapshots[(kind, name)]
        if snapshot is None:
            result = run_kubectl(
                ["-n", NAMESPACE, "delete", kind, name, "--ignore-not-found=true"]
            )
            if result.returncode != 0:
                errors.append(f"delete {NAMESPACE}/{kind}/{name}: {result.stderr[-300:]}")
        else:
            try:
                apply_document(sanitize_resource(snapshot))
            except Exception as error:
                errors.append(f"restore {NAMESPACE}/{kind}/{name}: {error}")
    return errors


def main() -> int:
    parameters = load_parameters()
    require_gates(parameters)
    manifest_path = repo_root() / MANIFEST
    manifest_hash = require_manifest_hash(parameters, manifest_path)
    timeout_seconds = parameters.get("certificateTimeoutSeconds", 300)
    if not isinstance(timeout_seconds, int) or not 60 <= timeout_seconds <= 600:
        raise RunbookError("certificateTimeoutSeconds must be an integer from 60 to 600")

    verify_prerequisites()
    apply_manifest(manifest_path, dry_run=True)
    if parameters.get("execute") is not True:
        emit("LOW", "Standard Bank edge TLS dry-run completed", manifestSha256=manifest_hash)
        return 0

    snapshots = {key: get_resource(*key) for key in SNAPSHOT_RESOURCES}
    try:
        apply_manifest(manifest_path)
        verify_ingress_contract()
        wait_for_certificate(timeout_seconds)
        status = verify_https()
    except Exception as error:
        rollback_errors = restore_resources(snapshots)
        emit(
            "CRITICAL",
            "Standard Bank edge TLS deployment failed; rollback attempted",
            error=str(error),
            rollbackErrors=rollback_errors,
        )
        if rollback_errors:
            raise RunbookError("TLS deployment failed and rollback was incomplete") from error
        raise RunbookError("TLS deployment failed; prior resources restored") from error

    emit(
        "LOW",
        "Standard Bank edge TLS deployment completed",
        manifestSha256=manifest_hash,
        httpsStatus=status,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("CRITICAL", "Standard Bank edge TLS deployment refused", error=str(error))
        raise SystemExit(2) from error