#!/usr/bin/env python3
"""Governed KCM hostname swap with exact manifests and automatic rollback."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-KCM-HOST-SWAP-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "default"
CRM_INGRESS = "crm-portal"
CARD_INGRESS = "korenet-kcm1"
CRM_MANIFEST = Path("ops/ingress/crm.korenet.cloud.yaml")
CARD_MANIFEST = Path("deploy/k8s/ingress/korenet-kcm1.ingress.json")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
# kcm1.korenet.cloud was retired from this ingress on 2026-08-15: KCM1 now has
# its own standalone frontend governed by RB-KCM1-FRONTEND-DEPLOY-001 and must
# never route through crm-portal. Do not re-add it here.
EXPECTED_ROUTES = {
    CRM_INGRESS: {
        "crm.korenet.cloud": ("crm-portal", 8080),
    },
    CARD_INGRESS: {
        "kcm2.korenet.cloud": ("cardportal", 8080),
    },
}


class RunbookError(RuntimeError):
    """Fail-closed runbook error."""


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "kcm.host_swap",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "kcm-host-swap-runbook",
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


def run_kubectl(
    args: list[str], timeout: int = 120
) -> subprocess.CompletedProcess[str]:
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


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require_manifest_hash(parameters: dict[str, Any], key: str, path: Path) -> str:
    expected = parameters.get(key)
    if not isinstance(expected, str) or not SHA256_RE.fullmatch(expected):
        raise RunbookError(f"{key} must be a lowercase SHA-256 digest")
    actual = file_sha256(path)
    if actual != expected:
        raise RunbookError(
            f"{key} mismatch for {path.as_posix()}: expected {expected}, got {actual}"
        )
    return actual


def ingress_routes(document: dict[str, Any]) -> dict[str, tuple[str, int]]:
    routes: dict[str, tuple[str, int]] = {}
    for rule in document.get("spec", {}).get("rules", []):
        host = rule.get("host")
        paths = rule.get("http", {}).get("paths", [])
        if not isinstance(host, str) or len(paths) != 1:
            raise RunbookError("Every ingress host must have exactly one path")
        service = paths[0].get("backend", {}).get("service", {})
        name = service.get("name")
        port = service.get("port", {}).get("number")
        if not isinstance(name, str) or not isinstance(port, int):
            raise RunbookError(f"Ingress host {host} has an invalid service backend")
        if host in routes:
            raise RunbookError(f"Duplicate ingress host in manifest: {host}")
        routes[host] = (name, port)
    return routes


def validate_ingress_document(document: dict[str, Any], ingress_name: str) -> None:
    metadata = document.get("metadata", {})
    if document.get("kind") != "Ingress":
        raise RunbookError(f"{ingress_name} manifest must be an Ingress")
    if metadata.get("name") != ingress_name or metadata.get("namespace") != NAMESPACE:
        raise RunbookError(f"Unexpected identity for ingress {ingress_name}")
    actual_routes = ingress_routes(document)
    if actual_routes != EXPECTED_ROUTES[ingress_name]:
        raise RunbookError(
            f"Unexpected routes for {ingress_name}: {actual_routes}; "
            f"required {EXPECTED_ROUTES[ingress_name]}"
        )
    tls_hosts = {
        host
        for entry in document.get("spec", {}).get("tls", [])
        for host in entry.get("hosts", [])
        if isinstance(host, str)
    }
    if tls_hosts != set(actual_routes):
        raise RunbookError(
            f"TLS hosts for {ingress_name} must exactly match its route hosts"
        )


def render_manifest(path: Path) -> dict[str, Any]:
    result = run_kubectl(
        ["apply", "--dry-run=client", "--validate=true", "-f", str(path), "-o", "json"]
    )
    if result.returncode != 0:
        raise RunbookError(f"Client-side validation failed for {path.as_posix()}")
    try:
        document = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError(
            f"kubectl returned malformed JSON for {path.as_posix()}"
        ) from error
    if not isinstance(document, dict):
        raise RunbookError(
            f"kubectl returned an invalid document for {path.as_posix()}"
        )
    return document


def get_live_ingress(ingress_name: str) -> dict[str, Any]:
    result = run_kubectl(
        ["-n", NAMESPACE, "get", "ingress", ingress_name, "-o", "json"]
    )
    if result.returncode != 0:
        raise RunbookError(f"Unable to snapshot ingress {ingress_name}")
    try:
        document = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError(
            f"Live ingress {ingress_name} returned malformed JSON"
        ) from error
    if not isinstance(document, dict):
        raise RunbookError(f"Live ingress {ingress_name} returned an invalid document")
    return document


def sanitize_snapshot(document: dict[str, Any]) -> dict[str, Any]:
    snapshot = json.loads(json.dumps(document))
    snapshot.pop("status", None)
    metadata = snapshot.get("metadata", {})
    for key in (
        "creationTimestamp",
        "generation",
        "managedFields",
        "resourceVersion",
        "uid",
    ):
        metadata.pop(key, None)
    return snapshot


def apply_manifest(path: Path) -> None:
    result = run_kubectl(["apply", "-f", str(path)], timeout=180)
    if result.returncode != 0:
        raise RunbookError(f"Failed to apply {path.as_posix()}")


def verify_live(ingress_name: str) -> None:
    validate_ingress_document(get_live_ingress(ingress_name), ingress_name)


def restore_snapshots(snapshots: dict[str, dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    with tempfile.TemporaryDirectory(prefix="kcm-host-swap-rollback-") as temp_dir:
        for ingress_name in (CRM_INGRESS, CARD_INGRESS):
            path = Path(temp_dir) / f"{ingress_name}.json"
            path.write_text(
                json.dumps(sanitize_snapshot(snapshots[ingress_name])), encoding="utf-8"
            )
            result = run_kubectl(["apply", "-f", str(path)], timeout=180)
            if result.returncode != 0:
                errors.append(f"{ingress_name}: {result.stderr[-500:]}")
    return errors


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")

    parameters = load_parameters()
    execution_intent = parameters.get("executionIntentObject")
    if not isinstance(execution_intent, dict) or not execution_intent:
        raise RunbookError("executionIntentObject must be a non-empty object")

    root = repo_root()
    crm_path = root / CRM_MANIFEST
    card_path = root / CARD_MANIFEST
    crm_hash = require_manifest_hash(parameters, "crmIngressSha256", crm_path)
    card_hash = require_manifest_hash(parameters, "cardPortalIngressSha256", card_path)

    validate_ingress_document(render_manifest(card_path), CARD_INGRESS)
    validate_ingress_document(render_manifest(crm_path), CRM_INGRESS)

    execute = parameters.get("execute") is True
    if not execute:
        emit(
            "LOW",
            "KCM host swap dry-run completed",
            mode="DRY_RUN",
            crmIngressSha256=crm_hash,
            cardPortalIngressSha256=card_hash,
            expectedRoutes=EXPECTED_ROUTES,
        )
        return 0

    snapshots = {
        CRM_INGRESS: get_live_ingress(CRM_INGRESS),
        CARD_INGRESS: get_live_ingress(CARD_INGRESS),
    }
    try:
        apply_manifest(card_path)
        verify_live(CARD_INGRESS)
        apply_manifest(crm_path)
        verify_live(CRM_INGRESS)
    except Exception as error:
        rollback_errors = restore_snapshots(snapshots)
        emit(
            "CRITICAL",
            "KCM host swap failed; rollback attempted",
            error=str(error),
            rollbackErrors=rollback_errors,
        )
        if rollback_errors:
            raise RunbookError(
                "Host swap failed and rollback was incomplete"
            ) from error
        raise RunbookError(
            "Host swap failed; original ingresses were restored"
        ) from error

    emit(
        "LOW",
        "KCM host swap completed",
        mode="EXECUTE",
        crmIngressSha256=crm_hash,
        cardPortalIngressSha256=card_hash,
        routes=EXPECTED_ROUTES,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("CRITICAL", "KCM host swap refused", error=str(error))
        raise SystemExit(2) from error
