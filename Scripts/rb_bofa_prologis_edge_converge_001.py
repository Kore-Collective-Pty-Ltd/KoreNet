#!/usr/bin/env python3
"""Governed BofA Prologis edge ingress convergence with rollback."""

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

RUNBOOK_ID = "RB-BOFA-PROLOGIS-EDGE-CONVERGE-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
HOST = "prologis.bank.korenet.cloud"
MANIFEST = Path("deploy/k8s/bofa-prologis-edge.yaml")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
GENERIC_OWNERS = {
    ("default", "korenet-api"),
    ("korenet", "korenet-akskoreneet-korenet-api"),
    ("korenet", "korenet-api"),
}
DEDICATED_RESOURCES = (
    ("configmap", "default", "bofa-prologis-edge-network-contract"),
    ("certificate", "default", "bank-wildcard-korenet-cloud-tls"),
    ("ingress", "default", "bofa-prologis-edge"),
)


class RunbookError(RuntimeError):
    """Fail-closed runbook error."""


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "bofa.prologis.edge_convergence",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "bofa-prologis-edge-runbook",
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


def load_parameters() -> dict[str, Any]:
    try:
        value = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is not valid JSON") from error
    if not isinstance(value, dict):
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return value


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


def sanitize_resource(document: dict[str, Any]) -> dict[str, Any]:
    result = json.loads(json.dumps(document))
    result.pop("status", None)
    metadata = result.get("metadata", {})
    for key in (
        "creationTimestamp",
        "generation",
        "managedFields",
        "resourceVersion",
        "uid",
    ):
        metadata.pop(key, None)
    annotations = metadata.get("annotations", {})
    annotations.pop("kubectl.kubernetes.io/last-applied-configuration", None)
    return result


def remove_host(document: dict[str, Any]) -> dict[str, Any]:
    result = sanitize_resource(document)
    spec = result.setdefault("spec", {})
    spec["rules"] = [rule for rule in spec.get("rules", []) if rule.get("host") != HOST]
    tls_entries = []
    for entry in spec.get("tls", []):
        updated = dict(entry)
        updated["hosts"] = [host for host in entry.get("hosts", []) if host != HOST]
        if updated["hosts"]:
            tls_entries.append(updated)
    spec["tls"] = tls_entries
    return result


def get_resource(kind: str, namespace: str, name: str) -> dict[str, Any] | None:
    result = run_kubectl(["-n", namespace, "get", kind, name, "-o", "json"])
    if result.returncode != 0:
        if "NotFound" in result.stderr or "not found" in result.stderr.lower():
            return None
        raise RunbookError(f"Unable to snapshot {namespace}/{kind}/{name}")
    try:
        document = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError(f"Malformed JSON for {namespace}/{kind}/{name}") from error
    if not isinstance(document, dict):
        raise RunbookError(f"Invalid resource for {namespace}/{kind}/{name}")
    return document


def ingress_owners() -> set[tuple[str, str]]:
    owners: set[tuple[str, str]] = set()
    candidates = set(GENERIC_OWNERS)
    candidates.add(("default", "bofa-prologis-edge"))
    for namespace, name in sorted(candidates):
        document = get_resource("ingress", namespace, name)
        if document and any(
            rule.get("host") == HOST
            for rule in document.get("spec", {}).get("rules", [])
        ):
            owners.add((namespace, name))
    return owners


def apply_document(document: dict[str, Any]) -> None:
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as stream:
        json.dump(document, stream)
        path = Path(stream.name)
    try:
        result = run_kubectl(["apply", "-f", str(path)])
        if result.returncode != 0:
            raise RunbookError("Failed to apply converged ingress document")
    finally:
        path.unlink(missing_ok=True)


def apply_manifest(path: Path, dry_run: bool = False) -> None:
    args = ["apply"]
    if dry_run:
        args.extend(["--dry-run=server", "--validate=true"])
    args.extend(["-f", str(path)])
    result = run_kubectl(args)
    if result.returncode != 0:
        raise RunbookError(
            f"{'Server dry-run' if dry_run else 'Apply'} failed for {path.as_posix()}"
        )


def verify_dedicated_ingress() -> None:
    document = get_resource("ingress", "default", "bofa-prologis-edge")
    if document is None:
        raise RunbookError("Dedicated BofA ingress is missing")
    rules = document.get("spec", {}).get("rules", [])
    if len(rules) != 1 or rules[0].get("host") != HOST:
        raise RunbookError("Dedicated BofA ingress host contract is invalid")
    paths = rules[0].get("http", {}).get("paths", [])
    service = paths[0].get("backend", {}).get("service", {}) if len(paths) == 1 else {}
    if service != {"name": "korenet-api", "port": {"number": 8080}}:
        raise RunbookError("Dedicated BofA ingress backend contract is invalid")
    tls = document.get("spec", {}).get("tls", [])
    if tls != [{"hosts": [HOST], "secretName": "bank-wildcard-korenet-cloud-tls"}]:
        raise RunbookError("Dedicated BofA ingress TLS contract is invalid")


def verify_https() -> int:
    request = urllib.request.Request(f"https://{HOST}/health", method="HEAD")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            status = response.status
    except urllib.error.HTTPError as error:
        status = error.code
    except Exception as error:
        raise RunbookError(f"HTTPS verification failed: {error}") from error
    if status not in (200, 401):
        raise RunbookError(f"Unexpected BofA edge status: HTTP {status}")
    return status


def restore_resources(snapshots: dict[tuple[str, str, str], dict[str, Any] | None]) -> list[str]:
    errors: list[str] = []
    for (kind, namespace, name), snapshot in reversed(list(snapshots.items())):
        if snapshot is None:
            result = run_kubectl(["-n", namespace, "delete", kind, name, "--ignore-not-found=true"])
            if result.returncode != 0:
                errors.append(f"delete {namespace}/{kind}/{name}: {result.stderr[-300:]}")
        else:
            try:
                apply_document(sanitize_resource(snapshot))
            except Exception as error:
                errors.append(f"restore {namespace}/{kind}/{name}: {error}")
    return errors


def require_generic_ingress_snapshots(
    snapshots: dict[tuple[str, str, str], dict[str, Any] | None],
) -> None:
    for namespace, name in sorted(GENERIC_OWNERS):
        if snapshots[("ingress", namespace, name)] is None:
            raise RunbookError(f"Expected generic ingress is missing: {namespace}/{name}")


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")

    parameters = load_parameters()
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or not intent:
        raise RunbookError("executionIntentObject must be a non-empty object")

    manifest_path = repo_root() / MANIFEST
    manifest_hash = require_manifest_hash(parameters, manifest_path)
    apply_manifest(manifest_path, dry_run=True)

    owners = ingress_owners()
    allowed_states = {
        frozenset(GENERIC_OWNERS),
        frozenset({("default", "bofa-prologis-edge")}),
    }
    if frozenset(owners) not in allowed_states:
        raise RunbookError(f"Unexpected Prologis ingress owner set: {sorted(owners)}")

    if parameters.get("execute") is not True:
        emit("LOW", "BofA edge convergence dry-run completed", manifestSha256=manifest_hash, owners=sorted(owners))
        return 0

    keys = [("ingress", namespace, name) for namespace, name in GENERIC_OWNERS]
    keys.extend(DEDICATED_RESOURCES)
    snapshots = {key: get_resource(*key) for key in keys}
    require_generic_ingress_snapshots(snapshots)
    try:
        for namespace, name in sorted(GENERIC_OWNERS):
            document = snapshots[("ingress", namespace, name)]
            apply_document(remove_host(document))
        apply_manifest(manifest_path)
        actual_owners = ingress_owners()
        expected_owners = {("default", "bofa-prologis-edge")}
        if actual_owners != expected_owners:
            raise RunbookError(f"Ingress convergence failed: owners={sorted(actual_owners)}")
        verify_dedicated_ingress()
        status = verify_https()
    except Exception as error:
        rollback_errors = restore_resources(snapshots)
        emit("CRITICAL", "BofA edge convergence failed; rollback attempted", error=str(error), rollbackErrors=rollback_errors)
        if rollback_errors:
            raise RunbookError("BofA edge convergence failed and rollback was incomplete") from error
        raise RunbookError("BofA edge convergence failed; prior resources restored") from error

    emit("LOW", "BofA edge convergence completed", manifestSha256=manifest_hash, owners=sorted(actual_owners), httpsStatus=status)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("CRITICAL", "BofA edge convergence refused", error=str(error))
        raise SystemExit(2) from error
