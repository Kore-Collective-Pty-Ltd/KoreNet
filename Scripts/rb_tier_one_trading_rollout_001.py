#!/usr/bin/env python3
"""RB-TIER-ONE-TRADING-ROLLOUT-001: health-gated Tier One host cutover."""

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

RUNBOOK_ID = "RB-TIER-ONE-TRADING-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "default"
DEPLOYMENT = "tier-one-trading"
MANIFEST = Path("deploy/k8s/tier-one-trading/deployment.yaml")
KORETRADEX_INGRESS = Path("clients/kcm1-trading/ingress.yaml")
IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/korenet/tier-one-trading@sha256:[a-f0-9]{64}$"
)
CLIENT_ID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)
PLACEHOLDER = "korenetsacr.azurecr.io/korenet/tier-one-trading@sha256:REPLACE_WITH_APPROVED_DIGEST"
CLIENT_ID_PLACEHOLDER = "REPLACE_WITH_TIER_ONE_CLIENT_ID"
RESOURCES = (
    ("secretproviderclass", "tier-one-trading-keyvault"),
    ("serviceaccount", "tier-one-trading"),
    ("deployment", DEPLOYMENT),
    ("service", "tier-one-trading"),
    ("ingress", "korenet-trading"),
    ("ingress", "koretradex"),
)


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "tier_one_trading.rollout",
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


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(directory: Path) -> dict[tuple[str, str], bool]:
    existed: dict[tuple[str, str], bool] = {}
    for resource_type, name in RESOURCES:
        result = run(
            ["kubectl", "get", resource_type, name, "-n", NAMESPACE, "-o", "json"]
        )
        key = (resource_type, name)
        existed[key] = result.returncode == 0
        if result.returncode == 0:
            (directory / f"{resource_type}-{name}.json").write_text(
                result.stdout, encoding="utf-8"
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
            outcomes.append(f"restore {resource_type}/{name}: {result.returncode}")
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
            outcomes.append(f"delete {resource_type}/{name}: {result.returncode}")
    return outcomes


def verify_service() -> dict[str, Any]:
    with urllib.request.urlopen(
        "http://tier-one-trading.default.svc.cluster.local/readyz", timeout=10
    ) as response:
        readiness = json.loads(response.read().decode("utf-8"))
    if response.status != 200 or readiness.get("ready") is not True:
        raise RuntimeError("Tier One readiness contract failed")
    workspace = readiness.get("workspace")
    event_routing = readiness.get("eventRouting")
    rbac = readiness.get("rbac")
    orchestration = readiness.get("orchestration")
    if (
        not isinstance(workspace, dict)
        or workspace.get("writable") is not True
        or workspace.get("durable") is not True
        or workspace.get("backend") != "postgresql"
        or not isinstance(event_routing, dict)
        or event_routing.get("ready") is not True
        or not isinstance(rbac, dict)
        or rbac.get("enforced") is not True
        or "tier_one_operator" not in (rbac.get("writeRoles") or [])
        or not isinstance(orchestration, dict)
        or set((orchestration.get("commands") or {}).keys())
        != {"activate", "validate", "request-review", "cancel", "reopen"}
    ):
        raise RuntimeError("Tier One writable RBAC/orchestration readiness failed")
    with urllib.request.urlopen(
        "http://tier-one-trading.default.svc.cluster.local/identityz", timeout=10
    ) as response:
        identity = json.loads(response.read().decode("utf-8"))
    if (
        identity.get("product") != "tier-one-trading"
        or identity.get("host") != "trading.korenet.cloud"
        or identity.get("koreTradeXHost") != "koretradex.korenet.cloud"
        or identity.get("financialExecution") is not False
    ):
        raise RuntimeError("Tier One identity contract failed")
    with urllib.request.urlopen(
        "http://tier-one-trading.default.svc.cluster.local/", timeout=10
    ) as response:
        root = response.read().decode("utf-8")
    if response.status != 200 or "Tier One Trading Platform" not in root:
        raise RuntimeError("Tier One root identity marker missing")
    if "KoreTradeX" in root:
        raise RuntimeError("Tier One root contains KoreTradeX identity")
    return readiness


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

    image = parameters.get("image")
    if not isinstance(image, str) or not IMAGE_RE.fullmatch(image):
        emit(
            "REJECTED", correlation_id, "image must be an immutable Tier One ACR digest"
        )
        return 5
    workload_identity_client_id = parameters.get("workloadIdentityClientId")
    if not isinstance(workload_identity_client_id, str) or not CLIENT_ID_RE.fullmatch(
        workload_identity_client_id
    ):
        emit("REJECTED", correlation_id, "workloadIdentityClientId must be a UUID")
        return 12
    repo_root = Path(os.environ.get("REPO_ROOT", Path.cwd()))
    manifest = repo_root / MANIFEST
    koretradex_ingress = repo_root / KORETRADEX_INGRESS
    if not manifest.is_file() or not koretradex_ingress.is_file():
        emit("REJECTED", correlation_id, "Reviewed rollout artifacts are missing")
        return 6
    actual_manifest_hash = sha256(manifest)
    actual_koretradex_hash = sha256(koretradex_ingress)
    if parameters.get("manifestSha256") != actual_manifest_hash:
        emit("REJECTED", correlation_id, "Tier One manifest SHA-256 mismatch")
        return 7
    if parameters.get("koretradexIngressSha256") != actual_koretradex_hash:
        emit("REJECTED", correlation_id, "KoreTradeX ingress SHA-256 mismatch")
        return 8

    rendered = (
        manifest.read_text(encoding="utf-8")
        .replace(PLACEHOLDER, image)
        .replace(CLIENT_ID_PLACEHOLDER, workload_identity_client_id)
    )
    if "REPLACE_WITH_APPROVED_DIGEST" in rendered or "${" in rendered:
        emit("REJECTED", correlation_id, "Unresolved deployment placeholders remain")
        return 9
    plan = {
        "image": image,
        "namespace": NAMESPACE,
        "deployment": DEPLOYMENT,
        "workloadIdentityClientId": workload_identity_client_id,
        "tierOneHost": "trading.korenet.cloud",
        "koreTradeXHost": "koretradex.korenet.cloud",
        "requiredWorkspaceBackend": "postgresql",
        "workspaceWritesRequired": True,
        "eventRoutingRequired": True,
        "rbacRequired": True,
        "orchestrationRequired": True,
        "manifestSha256": actual_manifest_hash,
        "koretradexIngressSha256": actual_koretradex_hash,
    }
    if parameters.get("execute") is not True:
        emit(
            "COMPLETED",
            correlation_id,
            "Rollout dry-run completed",
            mode="DRY_RUN",
            plan=plan,
        )
        return 0

    with tempfile.TemporaryDirectory(prefix="tier-one-rollout-") as temp:
        directory = Path(temp)
        rendered_manifest = directory / "tier-one.yaml"
        rendered_manifest.write_text(rendered, encoding="utf-8")
        existed = snapshot(directory)
        dry_run = run(
            [
                "kubectl",
                "apply",
                "--dry-run=server",
                "-f",
                str(rendered_manifest),
                "-f",
                str(koretradex_ingress),
                "-o",
                "name",
            ]
        )
        if dry_run.returncode != 0:
            emit(
                "REJECTED",
                correlation_id,
                "Server-side dry-run failed",
                stderr=dry_run.stderr[-3000:],
            )
            return 10
        applied = run(
            [
                "kubectl",
                "apply",
                "-f",
                str(rendered_manifest),
                "-f",
                str(koretradex_ingress),
            ]
        )
        try:
            if applied.returncode != 0:
                raise RuntimeError((applied.stderr or applied.stdout)[-3000:])
            rolled = run(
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
            if rolled.returncode != 0:
                raise RuntimeError((rolled.stderr or rolled.stdout)[-3000:])
            readiness = verify_service()
        except Exception as error:
            outcomes = rollback(directory, existed)
            emit(
                "FAILED",
                correlation_id,
                "Rollout failed; prior resources restored",
                error=str(error),
                rollback=outcomes,
            )
            return 11

    emit(
        "COMPLETED",
        correlation_id,
        "Tier One Trading Platform rollout completed",
        mode="EXECUTE",
        plan=plan,
        readiness=readiness,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
