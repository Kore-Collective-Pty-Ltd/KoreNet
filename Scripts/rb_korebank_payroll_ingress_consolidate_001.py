#!/usr/bin/env python3
"""Consolidate only the five reviewed KoreBank payroll release ingress collisions."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

RUNBOOK_ID = "RB-KOREBANK-PAYROLL-INGRESS-CONSOLIDATE-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"


@dataclass(frozen=True)
class Owner:
    namespace: str
    ingress: str
    service: str

    @property
    def key(self) -> str:
        return f"{self.namespace}/{self.ingress}"


@dataclass(frozen=True)
class Target:
    host: str
    canonical: Owner
    obsolete: tuple[Owner, ...]


TARGETS = (
    Target(
        "compliance.korenet.cloud",
        Owner("default", "compliance", "compliance-dashboard"),
        (
            Owner("korenet", "korenet-akskoreneet-compliance", "compliance"),
            Owner(
                "korenet-umbrella",
                "korenet-akskoreneet-compliance",
                "korenet-akskoreneet-compliance",
            ),
        ),
    ),
    Target(
        "kma.korenet.cloud",
        Owner("korenet", "kma", "kma"),
        (Owner("default", "kma", "kma"),),
    ),
    Target(
        "settlements.korenet.cloud",
        Owner("korenet", "settlements-dashboard", "settlements-dashboard"),
        (Owner("default", "settlements-dashboard", "settlements-dashboard"),),
    ),
    Target(
        "treasury.korenet.cloud",
        Owner("default", "treasury-dashboard", "treasury-dashboard"),
        (
            Owner(
                "korenet-umbrella",
                "korenet-akskoreneet-treasury",
                "korenet-akskoreneet-treasury",
            ),
        ),
    ),
    Target(
        "uma.korenet.cloud",
        Owner("korenet", "uma", "uma"),
        (Owner("default", "uma", "uma"),),
    ),
)
ARGO_NAMESPACE = "argocd"
ARGO_APPLICATION = "korenet-akskoreneet"


class RunbookError(RuntimeError):
    pass


Runner = Callable[[list[str]], subprocess.CompletedProcess[str]]
HttpProbe = Callable[[str], int]


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "korebank.payroll.ingress.consolidation",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": True,
                **extra,
            },
            indent=2,
        ),
        flush=True,
    )


def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["kubectl", *args], capture_output=True, text=True, timeout=120, check=False
    )


def require(result: subprocess.CompletedProcess[str], operation: str) -> str:
    if result.returncode != 0:
        raise RunbookError(
            f"{operation} failed: {(result.stderr or result.stdout)[-2000:]}"
        )
    return result.stdout


def get_resource(
    runner: Runner, kind: str, namespace: str, name: str
) -> dict[str, Any] | None:
    result = runner(
        ["get", kind, name, "-n", namespace, "--ignore-not-found", "-o", "json"]
    )
    require(result, f"read {namespace}/{kind}/{name}")
    if not result.stdout.strip():
        return None
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError(
            f"malformed Kubernetes JSON for {namespace}/{name}"
        ) from error


def route(
    resource: dict[str, Any], expected_host: str
) -> tuple[str, str, str, int | str | None]:
    spec = resource.get("spec", {})
    rules = spec.get("rules", [])
    if (
        not isinstance(rules, list)
        or len(rules) != 1
        or rules[0].get("host") != expected_host
    ):
        raise RunbookError(
            "reviewed ingress must contain exactly one matching host rule"
        )
    if spec.get("defaultBackend") is not None:
        raise RunbookError(
            "reviewed ingress must not contain an unreviewed default backend"
        )
    paths = rules[0].get("http", {}).get("paths", [])
    if len(paths) != 1:
        raise RunbookError("reviewed ingress must contain exactly one path")
    path = paths[0]
    service = path.get("backend", {}).get("service", {})
    port = service.get("port", {})
    return (
        str(rules[0].get("host") or ""),
        str(path.get("path") or ""),
        str(service.get("name") or ""),
        port.get("number", port.get("name")),
    )


def endpoint_count(runner: Runner, owner: Owner) -> int:
    endpoints = get_resource(runner, "endpoints", owner.namespace, owner.service)
    if endpoints is None:
        return 0
    return sum(
        len(subset.get("addresses", [])) for subset in endpoints.get("subsets", [])
    )


def verify_argo_no_longer_desires_obsolete(runner: Runner) -> str:
    application = get_resource(
        runner, "application.argoproj.io", ARGO_NAMESPACE, ARGO_APPLICATION
    )
    if application is None:
        raise RunbookError("Argo application is absent")
    target_revision = str(
        application.get("spec", {}).get("source", {}).get("targetRevision") or ""
    )
    sync_revision = str(
        application.get("status", {}).get("sync", {}).get("revision") or ""
    )
    if not re.fullmatch(r"[a-f0-9]{40}", target_revision):
        raise RunbookError("Argo targetRevision must be an immutable commit SHA")
    if sync_revision != target_revision:
        raise RunbookError("Argo application is not synced to targetRevision")
    obsolete = {
        (owner.namespace, owner.ingress)
        for target in TARGETS
        for owner in target.obsolete
    }
    still_desired = sorted(
        f"{resource.get('namespace')}/{resource.get('name')}"
        for resource in application.get("status", {}).get("resources", [])
        if resource.get("kind") == "Ingress"
        and (resource.get("namespace"), resource.get("name")) in obsolete
        and resource.get("requiresPruning") is not True
    )
    if still_desired:
        raise RunbookError(
            f"obsolete ingresses remain in Argo desired state: {still_desired}"
        )
    return target_revision


def public_status(host: str) -> int:
    request = urllib.request.Request(f"https://{host}/", method="GET")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except urllib.error.URLError as error:
        raise RunbookError(
            f"public route {host} is unreachable: {error.reason}"
        ) from error


def validate_owner(
    runner: Runner, target: Target, owner: Owner, *, required: bool
) -> dict[str, Any] | None:
    resource = get_resource(runner, "ingress", owner.namespace, owner.ingress)
    if resource is None:
        if required:
            raise RunbookError(f"required ingress is absent: {owner.key}")
        return None
    host, path, service, _ = route(resource, target.host)
    if host != target.host or path != "/" or service != owner.service:
        raise RunbookError(f"ingress route mismatch: {owner.key}")
    return resource


def preflight(
    runner: Runner = run, probe: HttpProbe = public_status
) -> tuple[list[tuple[Target, Owner, dict[str, Any]]], list[dict[str, Any]]]:
    argo_revision = verify_argo_no_longer_desires_obsolete(runner)
    obsolete: list[tuple[Target, Owner, dict[str, Any]]] = []
    evidence: list[dict[str, Any]] = []
    for target in TARGETS:
        validate_owner(runner, target, target.canonical, required=True)
        endpoints = endpoint_count(runner, target.canonical)
        if endpoints < 1:
            raise RunbookError(
                f"canonical service has no endpoints: {target.canonical.key}"
            )
        status = probe(target.host)
        if status >= 500:
            raise RunbookError(
                f"public route is unhealthy: {target.host} HTTP {status}"
            )
        found = []
        for owner in target.obsolete:
            resource = validate_owner(runner, target, owner, required=False)
            if resource is not None:
                obsolete.append((target, owner, resource))
                found.append(owner.key)
        evidence.append(
            {
                "host": target.host,
                "canonicalOwner": target.canonical.key,
                "canonicalEndpoints": endpoints,
                "httpStatus": status,
                "obsoleteOwners": found,
                "argoRevision": argo_revision,
            }
        )
    return obsolete, evidence


def delete_ingress(runner: Runner, owner: Owner, *, dry_run: bool) -> None:
    args = ["delete", "ingress", owner.ingress, "-n", owner.namespace]
    if dry_run:
        args.extend(["--dry-run=server", "-o", "name"])
    else:
        args.append("--wait=true")
    require(runner(args), f"delete {owner.key}")


def execute(
    obsolete: list[tuple[Target, Owner, dict[str, Any]]],
    snapshot_dir: Path,
    runner: Runner = run,
    probe: HttpProbe = public_status,
) -> None:
    for _, owner, resource in obsolete:
        (snapshot_dir / f"{owner.namespace}__{owner.ingress}.json").write_text(
            json.dumps(resource), encoding="utf-8"
        )
        delete_ingress(runner, owner, dry_run=True)
    deleted: list[Owner] = []
    try:
        for _, owner, _ in obsolete:
            delete_ingress(runner, owner, dry_run=False)
            deleted.append(owner)
        remaining, _ = preflight(runner, probe)
        if remaining:
            raise RunbookError("obsolete ingress remains after consolidation")
    except Exception:
        for owner in reversed(deleted):
            snapshot = snapshot_dir / f"{owner.namespace}__{owner.ingress}.json"
            if snapshot.exists():
                require(runner(["apply", "-f", str(snapshot)]), f"restore {owner.key}")
        raise


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    try:
        if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise RunbookError("runbook ID mismatch")
        if os.getenv("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
            raise RunbookError("confirmation phrase mismatch")
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
        intent = parameters.get("executionIntentObject")
        if (
            not isinstance(intent, dict)
            or intent.get("runbookId") != RUNBOOK_ID
            or intent.get("requestedAction")
            != "CONSOLIDATE_KOREBANK_PAYROLL_RELEASE_INGRESSES"
            or intent.get("movesMoney") is not False
            or intent.get("setsCustomerVisible") is not True
        ):
            raise RunbookError(
                "matching non-financial executionIntentObject is required"
            )
        unexpected = set(parameters) - {"execute", "executionIntentObject"}
        if unexpected:
            raise RunbookError(f"unsupported parameters: {sorted(unexpected)}")

        obsolete, evidence = preflight()
        plan = {
            "canonicalOwners": [target.canonical.key for target in TARGETS],
            "deleteOwners": [owner.key for _, owner, _ in obsolete],
            "evidence": evidence,
        }
        if parameters.get("execute") is not True:
            for _, owner, _ in obsolete:
                delete_ingress(run, owner, dry_run=True)
            emit(
                "COMPLETED",
                correlation_id,
                "Ingress consolidation dry-run passed",
                mode="DRY_RUN",
                plan=plan,
            )
            return 0

        with tempfile.TemporaryDirectory(
            prefix="korebank-payroll-ingress-"
        ) as directory:
            try:
                execute(obsolete, Path(directory))
            except Exception as error:
                emit(
                    "FAILED",
                    correlation_id,
                    "Ingress consolidation failed; rollback attempted",
                    error=str(error),
                    plan=plan,
                )
                return 10
        emit(
            "COMPLETED",
            correlation_id,
            "Ingress consolidation completed",
            mode="EXECUTE",
            plan=plan,
        )
        return 0
    except (json.JSONDecodeError, RunbookError) as error:
        emit("FAILED", correlation_id, str(error))
        return 10


if __name__ == "__main__":
    sys.exit(main())
