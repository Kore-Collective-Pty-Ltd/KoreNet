#!/usr/bin/env python3
"""Remove the obsolete verify-module ingress after canonical-route verification."""

from __future__ import annotations

import json
import os
import re
from copy import deepcopy
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scale_instruction_gate import (  # noqa: E402
    ScaleInstructionError,
    assert_target_allowed,
    load_instruction,
)

RUNBOOK_ID = "RB-VERIFY-INGRESS-DUPLICATE-CLEANUP-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
EXPECTED_ACTION = "DELETE_OBSOLETE_VERIFY_INGRESS"
NAMESPACE = "default"
STALE_INGRESS = "verify-module-verify"
CANONICAL_INGRESS = "fleet-portals-canonical"
SERVICE = "verification-portal"
HOST = "verify.korenet.cloud"
SERVICE_PORT = 8080
POD_SELECTOR = "app=verification-portal"
ARGO_NAMESPACE = "argocd"
ARGO_APPLICATION = "korenet-akskoreneet"
IMMUTABLE_REVISION = re.compile(r"^[a-f0-9]{40}$")


class RunbookError(RuntimeError):
    pass


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "verify.ingress.duplicate.cleanup",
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


def run(
    args: list[str], *, input_text: str | None = None, timeout: int = 120
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["kubectl", *args],
        input=input_text,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def require(result: subprocess.CompletedProcess[str], operation: str) -> str:
    if result.returncode != 0:
        raise RunbookError(
            f"{operation} failed: {(result.stderr or result.stdout)[-2000:]}"
        )
    return result.stdout


def get_resource(kind: str, namespace: str, name: str) -> dict[str, Any] | None:
    result = run(
        ["get", kind, name, "-n", namespace, "--ignore-not-found", "-o", "json"]
    )
    require(result, f"read {namespace}/{kind}/{name}")
    if not result.stdout.strip():
        return None
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError(
            f"Malformed Kubernetes JSON for {namespace}/{kind}/{name}"
        ) from error


def route(ingress: dict[str, Any], host: str) -> tuple[str, int] | None:
    matches = []
    for rule in ingress.get("spec", {}).get("rules", []):
        if rule.get("host") != host:
            continue
        for path in rule.get("http", {}).get("paths", []):
            if path.get("path") != "/":
                continue
            service = path.get("backend", {}).get("service", {})
            port = service.get("port", {}).get("number")
            matches.append((service.get("name"), port))
    if len(matches) != 1:
        return None
    service, port = matches[0]
    return str(service), int(port)


def public_status() -> int:
    request = urllib.request.Request(f"https://{HOST}/", method="GET")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except urllib.error.URLError as error:
        raise RunbookError(f"Public verify route is unreachable: {error.reason}") from error


def ready_pod_count() -> int:
    result = run(
        [
            "get",
            "pod",
            "-n",
            NAMESPACE,
            "-l",
            POD_SELECTOR,
            "-o",
            "json",
        ]
    )
    document = json.loads(require(result, "read verification portal pods"))
    return sum(
        1
        for item in document.get("items", [])
        if item.get("status", {}).get("phase") == "Running"
        and any(
            condition.get("type") == "Ready" and condition.get("status") == "True"
            for condition in item.get("status", {}).get("conditions", [])
        )
    )


def verify_argo_no_longer_tracks_stale() -> str:
    application = get_resource("application.argoproj.io", ARGO_NAMESPACE, ARGO_APPLICATION)
    if application is None:
        raise RunbookError("Argo application is absent")
    target_revision = str(
        application.get("spec", {}).get("source", {}).get("targetRevision") or ""
    )
    sync_revision = str(
        application.get("status", {}).get("sync", {}).get("revision") or ""
    )
    if not IMMUTABLE_REVISION.fullmatch(target_revision):
        raise RunbookError("Argo targetRevision is not an immutable commit SHA")
    if sync_revision != target_revision:
        raise RunbookError("Argo application is not synced to its targetRevision")
    for resource in application.get("status", {}).get("resources", []):
        if (
            resource.get("kind") == "Ingress"
            and resource.get("namespace") == NAMESPACE
            and resource.get("name") == STALE_INGRESS
        ):
            raise RunbookError("Obsolete verify ingress remains in Argo tracked resources")
    return target_revision


def root_owners() -> list[str]:
    result = run(
        [
            "get",
            "ingress",
            "-A",
            "-o",
            "custom-columns=NS:.metadata.namespace,NAME:.metadata.name,HOSTS:.spec.rules[*].host,PATHS:.spec.rules[*].http.paths[*].path",
            "--no-headers",
        ]
    )
    owners = []
    for line in require(result, "list ingress ownership").splitlines():
        columns = line.split()
        if len(columns) < 4:
            continue
        namespace, name, hosts, paths = columns[:4]
        if HOST in hosts.split(",") and "/" in paths.split(","):
            owners.append(f"{namespace}/{name}")
    return sorted(owners)


def preflight() -> tuple[dict[str, Any] | None, dict[str, Any]]:
    stale = get_resource("ingress", NAMESPACE, STALE_INGRESS)
    canonical = get_resource("ingress", NAMESPACE, CANONICAL_INGRESS)
    if canonical is None:
        raise RunbookError("Canonical ingress must exist")
    if route(canonical, HOST) != (SERVICE, SERVICE_PORT):
        raise RunbookError("Canonical verify route mismatch")
    if stale is not None and route(stale, HOST) != (SERVICE, SERVICE_PORT):
        raise RunbookError("Obsolete verify route mismatch")
    ready_pods = ready_pod_count()
    if ready_pods < 1:
        raise RunbookError("Verification portal has no ready pods")
    argo_revision = verify_argo_no_longer_tracks_stale()
    status = public_status()
    if status >= 500:
        raise RunbookError(f"Public verify route is unhealthy: HTTP {status}")
    owners = root_owners()
    expected = [f"{NAMESPACE}/{CANONICAL_INGRESS}"]
    if stale is not None:
        expected.append(f"{NAMESPACE}/{STALE_INGRESS}")
    if owners != sorted(expected):
        raise RunbookError(f"Unexpected verify root owner set: {owners}")
    return stale, {
        "host": HOST,
        "httpStatus": status,
        "readyPods": ready_pods,
        "argoRevision": argo_revision,
        "rootOwners": owners,
    }


def sanitized_resource(resource: dict[str, Any]) -> dict[str, Any]:
    desired = deepcopy(resource)
    metadata = desired.get("metadata", {})
    for key in (
        "creationTimestamp",
        "generation",
        "managedFields",
        "resourceVersion",
        "uid",
    ):
        metadata.pop(key, None)
    desired.pop("status", None)
    return desired


def restore(snapshot: Path) -> None:
    resource = json.loads(snapshot.read_text(encoding="utf-8"))
    desired = sanitized_resource(resource)
    require(
        run(["apply", "-f", "-"], input_text=json.dumps(desired)),
        "restore obsolete verify ingress",
    )


def execute(stale: dict[str, Any], snapshot: Path) -> None:
    snapshot.write_text(json.dumps(stale), encoding="utf-8")
    require(
        run(
            [
                "delete",
                "ingress",
                STALE_INGRESS,
                "-n",
                NAMESPACE,
                "--dry-run=server",
                "-o",
                "name",
            ]
        ),
        "obsolete verify ingress server dry-run",
    )
    require(
        run(["delete", "ingress", STALE_INGRESS, "-n", NAMESPACE, "--wait=true"]),
        "obsolete verify ingress delete",
    )
    if get_resource("ingress", NAMESPACE, STALE_INGRESS) is not None:
        raise RunbookError("Obsolete verify ingress still exists after deletion")
    if root_owners() != [f"{NAMESPACE}/{CANONICAL_INGRESS}"]:
        raise RunbookError("Canonical verify ingress is not the exclusive root owner")
    if ready_pod_count() < 1:
        raise RunbookError("Verification portal lost all ready pods after cleanup")
    status = public_status()
    if status >= 500:
        raise RunbookError(f"Public verify route failed after cleanup: HTTP {status}")


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    try:
        if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise RunbookError("Runbook ID mismatch")
        if os.getenv("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
            raise RunbookError("Confirmation phrase mismatch")
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
        if set(parameters) - {"executionIntentObject", "execute", "instructionId"}:
            raise RunbookError("Unexpected runbook parameters")
        expected_intent = {
            "runbookId": RUNBOOK_ID,
            "requestedAction": EXPECTED_ACTION,
            "movesMoney": False,
            "setsCustomerVisible": True,
        }
        if parameters.get("executionIntentObject") != expected_intent:
            raise RunbookError("executionIntentObject mismatch")
        stale, evidence = preflight()
        plan = {
            "delete": f"ingress/{NAMESPACE}/{STALE_INGRESS}",
            "canonical": f"ingress/{NAMESPACE}/{CANONICAL_INGRESS}",
            "evidence": evidence,
            "alreadyAbsent": stale is None,
        }
        if parameters.get("execute") is not True or stale is None:
            emit(
                "COMPLETED",
                correlation_id,
                "Verify ingress cleanup dry-run completed",
                mode="DRY_RUN",
                plan=plan,
            )
            return 0
        # Owner directive (SCRIPTS remediation): deleting an ingress removes
        # traffic routing — requires an authenticated human instruction
        # artifact (config/scale-control/instructions/<id>.json, action
        # "reclaim" or "decommission") covering this ingress.
        try:
            instruction = load_instruction(parameters.get("instructionId"))
            if instruction["action"] not in {"reclaim", "decommission"}:
                raise ScaleInstructionError(
                    f"instruction action {instruction['action']!r} does not "
                    "authorise ingress removal"
                )
            assert_target_allowed(
                instruction,
                kind="ingress",
                namespace=NAMESPACE,
                name=STALE_INGRESS,
            )
        except ScaleInstructionError as error:
            raise RunbookError(f"scale-control instruction refused: {error}") from error
        plan["instructionId"] = instruction["instructionId"]
        with tempfile.TemporaryDirectory(prefix="verify-ingress-cleanup-") as directory:
            snapshot = Path(directory) / "verify-module-verify.json"
            try:
                execute(stale, snapshot)
            except Exception as error:
                rollback_succeeded = False
                if snapshot.exists():
                    try:
                        restore(snapshot)
                        rollback_succeeded = True
                    except Exception:
                        rollback_succeeded = False
                emit(
                    "FAILED",
                    correlation_id,
                    "Verify ingress cleanup failed; rollback attempted",
                    error=str(error),
                    rollbackSucceeded=rollback_succeeded,
                    plan=plan,
                )
                return 10
        emit(
            "COMPLETED",
            correlation_id,
            "Obsolete verify ingress removed",
            mode="EXECUTE",
            plan=plan,
        )
        return 0
    except (json.JSONDecodeError, RunbookError) as error:
        emit("FAILED", correlation_id, str(error))
        return 10


if __name__ == "__main__":
    sys.exit(main())
