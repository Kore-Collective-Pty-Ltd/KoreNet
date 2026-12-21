#!/usr/bin/env python3
"""RB-TREASURY-MIRROR-ROLLOUT-001: health-gated Treasury mirror rollout."""

from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import subprocess
import tempfile
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

RUNBOOK_ID = "RB-TREASURY-MIRROR-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "default"
KORETREASURY_MANIFEST = Path("services/koretreasury/k8s.yaml")
TOS_MANIFEST = Path("deploy/omega10/treasury-os/k8s.yaml")
CONFIGMAP = "omega10-tos-config"
DEPLOYMENTS = {
    "koretreasury": ("koretreasury", "koretreasury"),
    "treasuryOs": ("omega10-treasury-os", "tos"),
    "mcpTreasuryOs": ("mcp-treasury-os", "mcp"),
}
IMAGE_PATTERNS = {
    "koretreasury": re.compile(
        r"^korenetsacr\.azurecr\.io/koretreasury@sha256:[a-f0-9]{64}$"
    ),
    "treasuryOs": re.compile(
        r"^korenetsacr\.azurecr\.io/omega10-treasury-os@sha256:[a-f0-9]{64}$"
    ),
    "mcpTreasuryOs": re.compile(
        r"^korenetsacr\.azurecr\.io/mcp-treasury-os-server@sha256:[a-f0-9]{64}$"
    ),
}


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "treasury.mirror.rollout",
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


def load_configmap(path: Path) -> dict[str, Any]:
    documents = list(yaml.safe_load_all(path.read_text(encoding="utf-8")))
    matches = [
        doc
        for doc in documents
        if isinstance(doc, dict)
        and doc.get("kind") == "ConfigMap"
        and doc.get("metadata", {}).get("name") == CONFIGMAP
    ]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one ConfigMap/{CONFIGMAP}")
    data = matches[0].get("data", {})
    if data.get("TOS_TREASURY_API_BASE_URL") != (
        "http://koretreasury.default.svc.cluster.local"
    ):
        raise ValueError("TOS Treasury API base URL is not the in-cluster mirror")
    if data.get("TOS_TREASURY_SNAPSHOT_PATH") != ("/api/v1/treasury-mirror/snapshot"):
        raise ValueError("TOS Treasury snapshot path is not canonical")
    return matches[0]


def snapshot_resources(directory: Path) -> None:
    resources = [
        ("configmap", CONFIGMAP),
        *[("deployment", value[0]) for value in DEPLOYMENTS.values()],
    ]
    for resource_type, name in resources:
        result = run(
            ["kubectl", "get", resource_type, name, "-n", NAMESPACE, "-o", "json"]
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"Cannot snapshot {resource_type}/{name}: {result.stderr[-1000:]}"
            )
        (directory / f"{resource_type}-{name}.json").write_text(
            result.stdout, encoding="utf-8"
        )


def rollback(directory: Path) -> list[str]:
    outcomes: list[str] = []
    resources = [
        *[("deployment", value[0]) for value in DEPLOYMENTS.values()],
        ("configmap", CONFIGMAP),
    ]
    for resource_type, name in resources:
        result = run(
            [
                "kubectl",
                "apply",
                "-f",
                str(directory / f"{resource_type}-{name}.json"),
            ]
        )
        outcomes.append(f"restore {resource_type}/{name}: {result.returncode}")
    for _, (deployment, _) in DEPLOYMENTS.items():
        result = run(
            [
                "kubectl",
                "rollout",
                "status",
                f"deployment/{deployment}",
                "-n",
                NAMESPACE,
                "--timeout=300s",
            ]
        )
        outcomes.append(f"verify deployment/{deployment}: {result.returncode}")
    return outcomes


def verify_mirror(correlation_id: str) -> dict[str, Any]:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        local_port = listener.getsockname()[1]
    proc = subprocess.Popen(
        [
            "kubectl",
            "port-forward",
            "service/koretreasury",
            f"{local_port}:80",
            "-n",
            NAMESPACE,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 45
        last_error = ""
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                stderr = proc.stderr.read() if proc.stderr else ""
                raise RuntimeError(f"port-forward exited: {stderr[-1000:]}")
            try:
                request = urllib.request.Request(
                    f"http://127.0.0.1:{local_port}/api/v1/treasury-mirror/snapshot",
                    headers={"X-Correlation-Id": correlation_id},
                )
                with urllib.request.urlopen(request, timeout=3) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                if response.status != 200:
                    raise RuntimeError(f"snapshot returned HTTP {response.status}")
                if payload.get("source") != "koretreasury-event-store":
                    raise RuntimeError(
                        "snapshot source is not the KoreTreasury event store"
                    )
                if payload.get("executionMode") != "read-only":
                    raise RuntimeError("snapshot execution mode is not read-only")
                if payload.get("correlationId") != correlation_id:
                    raise RuntimeError("snapshot correlation ID mismatch")
                for field in ("accounts", "obligations", "fxRates"):
                    if not isinstance(payload.get(field), list):
                        raise RuntimeError(f"snapshot field {field} is not an array")
                return {
                    "source": payload["source"],
                    "executionMode": payload["executionMode"],
                    "accountCount": len(payload["accounts"]),
                    "obligationCount": len(payload["obligations"]),
                    "fxRateCount": len(payload["fxRates"]),
                }
            except Exception as exc:
                last_error = str(exc)
            time.sleep(1)
        raise RuntimeError(f"Treasury mirror did not become ready: {last_error}")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        emit("REJECTED", correlation_id, f"Invalid parameters JSON: {exc}")
        return 4

    images = params.get("images")
    manifest_hashes = params.get("manifestSha256")
    if not isinstance(images, dict) or set(images) != set(IMAGE_PATTERNS):
        emit(
            "REJECTED",
            correlation_id,
            "images must contain exactly the three Treasury images",
        )
        return 5
    for key, pattern in IMAGE_PATTERNS.items():
        if not isinstance(images[key], str) or not pattern.fullmatch(images[key]):
            emit(
                "REJECTED",
                correlation_id,
                f"images.{key} must be an approved immutable ACR digest",
            )
            return 6
    if not isinstance(manifest_hashes, dict) or set(manifest_hashes) != {
        "koretreasury",
        "treasuryOs",
    }:
        emit("REJECTED", correlation_id, "manifestSha256 must bind both manifests")
        return 7

    repo_root = Path(os.environ.get("REPO_ROOT", Path.cwd()))
    manifests = {
        "koretreasury": repo_root / KORETREASURY_MANIFEST,
        "treasuryOs": repo_root / TOS_MANIFEST,
    }
    actual_hashes: dict[str, str] = {}
    for key, path in manifests.items():
        if not path.is_file():
            emit("REJECTED", correlation_id, f"Reviewed manifest missing: {path}")
            return 8
        actual_hashes[key] = sha256(path)
    if manifest_hashes != actual_hashes:
        emit(
            "REJECTED",
            correlation_id,
            "Manifest SHA-256 mismatch",
            actualManifestSha256=actual_hashes,
        )
        return 9
    try:
        configmap = load_configmap(manifests["treasuryOs"])
    except (ValueError, yaml.YAMLError) as exc:
        emit("REJECTED", correlation_id, f"Invalid Treasury ConfigMap: {exc}")
        return 10

    plan = {
        "namespace": NAMESPACE,
        "images": images,
        "manifestSha256": actual_hashes,
        "configMap": CONFIGMAP,
    }
    if params.get("execute") is not True:
        emit(
            "COMPLETED",
            correlation_id,
            "Treasury mirror rollout dry-run completed",
            mode="DRY_RUN",
            plan=plan,
        )
        return 0

    with tempfile.TemporaryDirectory(prefix="treasury-mirror-rollout-") as tmp:
        directory = Path(tmp)
        configmap_file = directory / "omega10-tos-config.yaml"
        configmap_file.write_text(
            yaml.safe_dump(configmap, sort_keys=False), encoding="utf-8"
        )
        try:
            snapshot_resources(directory)
            dry_run = run(
                [
                    "kubectl",
                    "apply",
                    "--dry-run=server",
                    "-f",
                    str(configmap_file),
                    "-o",
                    "name",
                ]
            )
            if dry_run.returncode != 0:
                raise RuntimeError(
                    f"ConfigMap server-side dry-run failed: {dry_run.stderr[-2000:]}"
                )
            applied = run(["kubectl", "apply", "-f", str(configmap_file)])
            if applied.returncode != 0:
                raise RuntimeError(f"ConfigMap apply failed: {applied.stderr[-2000:]}")
            for key, (deployment, container) in DEPLOYMENTS.items():
                updated = run(
                    [
                        "kubectl",
                        "set",
                        "image",
                        f"deployment/{deployment}",
                        f"{container}={images[key]}",
                        "-n",
                        NAMESPACE,
                    ]
                )
                if updated.returncode != 0:
                    raise RuntimeError(
                        f"Image update failed for {deployment}: {updated.stderr[-2000:]}"
                    )
            for deployment in ("omega10-treasury-os", "mcp-treasury-os"):
                restarted = run(
                    [
                        "kubectl",
                        "rollout",
                        "restart",
                        f"deployment/{deployment}",
                        "-n",
                        NAMESPACE,
                    ]
                )
                if restarted.returncode != 0:
                    raise RuntimeError(
                        f"ConfigMap restart failed for {deployment}: {restarted.stderr[-2000:]}"
                    )
            for _, (deployment, _) in DEPLOYMENTS.items():
                rolled = run(
                    [
                        "kubectl",
                        "rollout",
                        "status",
                        f"deployment/{deployment}",
                        "-n",
                        NAMESPACE,
                        "--timeout=300s",
                    ]
                )
                if rolled.returncode != 0:
                    raise RuntimeError(
                        f"Rollout failed for {deployment}: {(rolled.stderr or rolled.stdout)[-2000:]}"
                    )
            mirror = verify_mirror(correlation_id)
        except Exception as exc:
            rollback_outcomes = rollback(directory)
            emit(
                "FAILED",
                correlation_id,
                "Treasury mirror rollout failed; prior resources restored",
                error=str(exc),
                rollback=rollback_outcomes,
            )
            return 11

    emit(
        "COMPLETED",
        correlation_id,
        "Treasury mirror rollout completed",
        mode="EXECUTE",
        plan=plan,
        mirror=mirror,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
