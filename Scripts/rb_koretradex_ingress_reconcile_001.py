#!/usr/bin/env python3
"""RB-KORETRADEX-INGRESS-RECONCILE-001: retire the unmanaged koretradex ingress.

An unmanaged cluster-only object shadows the declared console ingress, so the
host is served by whichever object is oldest rather than by what the repository
declares. This retires that object and leaves the declared one serving.

Scope is one ingress. A second shadowing object exists in the korenet namespace
but is ArgoCD-managed with selfHeal, so deleting it here would be reverted; it is
out of scope by design rather than by omission.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

RUNBOOK_ID = "RB-KORETRADEX-INGRESS-RECONCILE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
HOST = "koretradex.korenet.cloud"
SPEC = Path("config/runbooks/RB-KORETRADEX-INGRESS-RECONCILE-001.yaml")
DECLARED_SOURCE = Path("clients/kcm1-trading/ingress.yaml")

# The declared console ingress. Never a deletion target.
KEEP = ("default", "koretradex")

# The only object this runbook may delete. It has no source manifest and no
# controller owns it, so an imperative delete sticks.
#
# korenet/korenet-akskoreneet-koretradex is deliberately NOT here: it is rendered
# by Infrastructure/helm/korenet-umbrella/charts/koretradex and synced by the
# korenet-akskoreneet ArgoCD Application with selfHeal=true, which would recreate
# it. Retiring that one requires the chart change to merge first.
RETIRABLE: tuple[tuple[str, str], ...] = (("default", "korenet-koretradex"),)

# trading.korenet.cloud is a separate site on a separate domain.
PROTECTED_HOSTS = ("trading.korenet.cloud",)


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "koretradex.ingress.reconcile",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                **extra,
            }
        ),
        flush=True,
    )


def run(args: list[str], timeout: int = 300) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get_ingress(namespace: str, name: str) -> dict[str, Any] | None:
    result = run(["kubectl", "get", "ingress", name, "-n", namespace, "-o", "json"])
    if result.returncode != 0:
        return None
    return json.loads(result.stdout)


def hosts_of(ingress: dict[str, Any]) -> set[str]:
    return {
        rule.get("host")
        for rule in ingress.get("spec", {}).get("rules", [])
        if rule.get("host")
    }


def claimants(host: str) -> list[tuple[str, str]]:
    result = run(["kubectl", "get", "ingress", "-A", "-o", "json"])
    if result.returncode != 0:
        raise RuntimeError(f"kubectl get ingress -A failed: {result.stderr.strip()}")
    found: list[tuple[str, str]] = []
    for item in json.loads(result.stdout).get("items", []):
        if host in hosts_of(item):
            found.append((item["metadata"]["namespace"], item["metadata"]["name"]))
    return sorted(found)


def backend_endpoint_count(namespace: str, service: str) -> int:
    result = run(["kubectl", "get", "endpoints", service, "-n", namespace, "-o", "json"])
    if result.returncode != 0:
        return 0
    subsets = json.loads(result.stdout).get("subsets") or []
    return sum(len(subset.get("addresses") or []) for subset in subsets)


def declared_backends(ingress: dict[str, Any]) -> list[str]:
    services: list[str] = []
    for rule in ingress.get("spec", {}).get("rules", []):
        for path in rule.get("http", {}).get("paths", []):
            name = path.get("backend", {}).get("service", {}).get("name")
            if name:
                services.append(name)
    return services


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        emit("REJECTED", correlation_id, f"Invalid parameters JSON: {error}")
        return 4

    if not isinstance(parameters, dict) or type(parameters.get("verificationOnly")) is not bool:
        emit("REJECTED", correlation_id, "verificationOnly must be an explicit boolean")
        return 22

    repo_root = Path(os.environ.get("REPO_ROOT", Path.cwd()))
    spec_path = repo_root / SPEC
    declared_path = repo_root / DECLARED_SOURCE
    if not spec_path.is_file() or not declared_path.is_file():
        emit("REJECTED", correlation_id, "Reviewed artifacts are missing")
        return 5

    # Pins execution to the reviewed decision rather than whatever the file says now.
    if parameters.get("specSha256") != sha256(spec_path):
        emit("REJECTED", correlation_id, "Runbook spec SHA-256 mismatch")
        return 6
    if parameters.get("declaredIngressSha256") != sha256(declared_path):
        emit("REJECTED", correlation_id, "Declared ingress SHA-256 mismatch")
        return 7

    requested = parameters.get("retireIngresses")
    if not isinstance(requested, list) or not requested:
        emit("REJECTED", correlation_id, "retireIngresses must be a non-empty list")
        return 8

    targets: list[tuple[str, str]] = []
    for entry in requested:
        if not isinstance(entry, dict):
            emit("REJECTED", correlation_id, "retireIngresses entries must be objects")
            return 9
        pair = (entry.get("namespace"), entry.get("name"))
        if pair == KEEP:
            emit("REJECTED", correlation_id, "Refusing to retire the declared console ingress")
            return 10
        if pair not in RETIRABLE:
            emit("REJECTED", correlation_id, f"Ingress {pair} is not retirable by this runbook")
            return 11
        if pair in targets:
            emit("REJECTED", correlation_id, "Duplicate retirement target")
            return 23
        targets.append(pair)

    try:
        before = claimants(HOST)
    except (RuntimeError, ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError):
        emit("REJECTED", correlation_id, "Ingress claimant discovery failed")
        return 24
    if set(before) != {KEEP, *targets}:
        emit(
            "REJECTED", correlation_id,
            "GitOps retirement prerequisite incomplete: competing or missing ingress",
            claimantsBefore=[f"{namespace}/{name}" for namespace, name in before],
        )
        return 25

    keep = get_ingress(*KEEP)
    if keep is None:
        emit("REJECTED", correlation_id, "Declared console ingress is absent; refusing to retire its shadows")
        return 12
    if HOST not in hosts_of(keep):
        emit("REJECTED", correlation_id, f"Declared ingress does not claim {HOST}")
        return 13

    # Retiring the shadowing objects promotes this ingress, so its backends must be live first.
    for service in declared_backends(keep):
        if backend_endpoint_count(KEEP[0], service) < 1:
            emit("REJECTED", correlation_id, f"Declared backend {service} has no ready endpoints")
            return 14

    rollback: dict[str, str] = {}
    for namespace, name in targets:
        existing = get_ingress(namespace, name)
        if existing is None:
            emit("REJECTED", correlation_id, f"Target {namespace}/{name} not found")
            return 15
        metadata = existing.get("metadata", {})
        annotations = metadata.get("annotations") or {}
        labels = metadata.get("labels") or {}
        if (
            annotations.get("argocd.argoproj.io/tracking-id")
            or annotations.get("meta.helm.sh/release-name")
            or labels.get("argocd.argoproj.io/instance")
            or labels.get("app.kubernetes.io/managed-by") in {"Helm", "argocd"}
            or metadata.get("ownerReferences")
        ):
            emit("REJECTED", correlation_id, "Retirement target is controller-managed")
            return 26
        target_hosts = hosts_of(existing)
        for protected in PROTECTED_HOSTS:
            if protected in target_hosts:
                emit("REJECTED", correlation_id, f"Target {namespace}/{name} claims protected host {protected}")
                return 16
        if target_hosts != {HOST}:
            emit("REJECTED", correlation_id, f"Target {namespace}/{name} does not claim {HOST}")
            return 17
        for key in ("resourceVersion", "uid", "creationTimestamp", "generation"):
            existing.get("metadata", {}).pop(key, None)
        existing.pop("status", None)
        rollback[f"{namespace}/{name}"] = yaml.safe_dump(existing, sort_keys=False)

    emit(
        "PREFLIGHT_OK",
        correlation_id,
        "Targets bounded, declared ingress healthy, rollback captured",
        host=HOST,
        claimantsBefore=[f"{ns}/{n}" for ns, n in before],
        targets=[f"{ns}/{n}" for ns, n in targets],
        rollbackCaptured=sorted(rollback),
    )

    for namespace, name in targets:
        dry = run(["kubectl", "delete", "ingress", name, "-n", namespace, "--dry-run=server"])
        if dry.returncode != 0:
            emit("REJECTED", correlation_id, f"Server-side dry-run failed for {namespace}/{name}", stderr=dry.stderr.strip())
            return 18

    if parameters.get("verificationOnly") is True:
        emit("VERIFIED", correlation_id, "Dry-run only; no ingress was deleted", targets=[f"{ns}/{n}" for ns, n in targets])
        return 0

    deleted: list[str] = []
    for namespace, name in targets:
        result = run(["kubectl", "delete", "ingress", name, "-n", namespace])
        if result.returncode != 0:
            emit("FAILED", correlation_id, f"Delete failed for {namespace}/{name}", stderr=result.stderr.strip())
            restore_all(rollback, correlation_id, repo_root)
            return 19
        deleted.append(f"{namespace}/{name}")

    after = claimants(HOST)
    if after != [KEEP]:
        emit("FAILED", correlation_id, f"{HOST} is not served solely by the declared ingress", claimantsAfter=[f"{ns}/{n}" for ns, n in after])
        restore_all(rollback, correlation_id, repo_root)
        return 20

    for protected in PROTECTED_HOSTS:
        if not claimants(protected):
            emit("FAILED", correlation_id, f"Protected host {protected} lost its ingress")
            restore_all(rollback, correlation_id, repo_root)
            return 21

    emit(
        "COMPLETED",
        correlation_id,
        f"{HOST} now served solely by the declared console ingress",
        deleted=deleted,
        claimantsAfter=[f"{ns}/{n}" for ns, n in after],
    )
    return 0


def restore_all(rollback: dict[str, str], correlation_id: str, repo_root: Path) -> None:
    for key, manifest in rollback.items():
        target = repo_root / f".rollback-{key.replace('/', '-')}.yaml"
        try:
            target.write_text(manifest, encoding="utf-8")
            result = run(["kubectl", "apply", "-f", str(target)])
            emit(
                "ROLLBACK" if result.returncode == 0 else "ROLLBACK_FAILED",
                correlation_id,
                f"Restore {key}",
                stderr=result.stderr.strip() or None,
            )
        finally:
            target.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
