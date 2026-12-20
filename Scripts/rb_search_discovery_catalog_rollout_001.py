#!/usr/bin/env python3
"""RB-SEARCH-DISCOVERY-CATALOG-ROLLOUT-001: governed catalog repair."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-SEARCH-DISCOVERY-CATALOG-ROLLOUT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "default"
DEPLOYMENT = "search-events"
SERVICE = "search-events"
SERVICE_ACCOUNT = "search-events"
CONTAINER = "search-events"
SERVICE_BUS_NAMESPACE_FQDN = "korenet-sbus-alias.servicebus.windows.net"
CATALOG = Path(
    "services/search-events/searchevents/pipeline-project-discovery-catalog.json"
)
IMAGE_RE = re.compile(r"^korenetsacr\.azurecr\.io/search-events@sha256:[a-f0-9]{64}$")
EXPECTED_DOMAINS = (
    "kcm1.korenet.cloud",
    "kcm2.korenet.cloud",
    "treasury.korenet.cloud",
    "swift.korenet.cloud",
    "crm.korenet.cloud",
    "ncd.korenet.cloud",
    "pog.korenet.cloud",
    "trading.korenet.cloud",
    "trading1.korenet.cloud",
    "korebank.cloud",
    "verify.korenet.cloud",
)


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "search.discovery.catalog.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "auditId": f"SEARCH-CATALOG-AUDIT-{correlation_id}",
                "repairReceiptId": f"SEARCH-CATALOG-REPAIR-{correlation_id}",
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


def _detail(result: subprocess.CompletedProcess[str]) -> str:
    return (result.stderr or result.stdout or "").strip()[-3000:]


def _get_json(url: str) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=5) as response:
        if response.status != 200:
            raise RuntimeError(f"GET {url} returned HTTP {response.status}")
        return json.loads(response.read().decode("utf-8"))


def verify_catalog() -> dict[str, Any]:
    process = subprocess.Popen(
        [
            "kubectl",
            "port-forward",
            f"service/{SERVICE}",
            "18082:80",
            "-n",
            NAMESPACE,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 30
        last_error = ""
        while time.monotonic() < deadline:
            if process.poll() is not None:
                stderr = process.stderr.read() if process.stderr else ""
                raise RuntimeError(f"port-forward exited: {stderr[-1000:]}")
            try:
                correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
                export = _get_json(
                    "http://127.0.0.1:18082/api/v1/search/catalog?"
                    + urllib.parse.urlencode({"correlationId": correlation_id})
                )
                records = export.get("records", [])
                by_domain = {record.get("domain"): record for record in records}
                if set(by_domain) != set(EXPECTED_DOMAINS):
                    raise RuntimeError("catalog domain membership mismatch")
                for domain in EXPECTED_DOMAINS:
                    record = by_domain[domain]
                    if not (
                        record.get("indexed") is True
                        and record.get("catalogEntryPresent") is True
                        and record.get("searchVisible") is True
                        and record.get("searchResultValidatorStatus") == "PASS"
                        and record.get("lastIndexedTimestamp")
                        and record.get("sourceRecordId")
                    ):
                        raise RuntimeError(f"catalog evidence failed for {domain}")
                    result = _get_json(
                        "http://127.0.0.1:18082/api/v1/search/catalog/query?"
                        + urllib.parse.urlencode(
                            {"query": domain, "correlationId": correlation_id}
                        )
                    )
                    if (
                        result.get("resultCount") != 1
                        or result.get("searchResultValidatorStatus") != "PASS"
                    ):
                        raise RuntimeError(
                            f"search result validation failed for {domain}"
                        )
                status = _get_json("http://127.0.0.1:18082/status")
                readiness = _get_json("http://127.0.0.1:18082/readyz")
                if not (
                    status.get("busRequired") is True
                    and status.get("busConfigured") is True
                    and status.get("searchTopic") == "search-events"
                    and status.get("auditTopic") == "audit-events"
                    and readiness.get("status") == "ready"
                    and readiness.get("busRequired") is True
                    and readiness.get("busConfigured") is True
                ):
                    raise RuntimeError(
                        "search event and audit publisher readiness failed"
                    )
                return {
                    "catalogId": export.get("catalogId"),
                    "recordCount": len(records),
                    "validatedDomains": list(EXPECTED_DOMAINS),
                    "busConfigured": True,
                    "searchTopic": status.get("searchTopic"),
                    "auditTopic": status.get("auditTopic"),
                }
            except Exception as exc:
                last_error = str(exc)
                time.sleep(1)
        raise RuntimeError(f"catalog validation did not become ready: {last_error}")
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()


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
        emit("FAILED", correlation_id, f"Invalid parameters JSON: {exc}")
        return 4

    image = params.get("image")
    catalog_hash = params.get("catalogSha256")
    execute = params.get("execute") is True
    if not isinstance(image, str) or not IMAGE_RE.fullmatch(image):
        emit(
            "REJECTED",
            correlation_id,
            "image must be the approved immutable ACR digest",
        )
        return 5
    repo_root = Path(os.environ.get("REPO_ROOT", Path.cwd()))
    catalog_path = repo_root / CATALOG
    if not catalog_path.is_file():
        emit("REJECTED", correlation_id, f"Reviewed catalog missing: {CATALOG}")
        return 6
    actual_hash = sha256(catalog_path)
    if not isinstance(catalog_hash, str) or catalog_hash != actual_hash:
        emit(
            "REJECTED",
            correlation_id,
            "Catalog SHA-256 mismatch",
            actualCatalogSha256=actual_hash,
        )
        return 7

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    domains = tuple(record.get("domain") for record in catalog.get("records", []))
    if domains != EXPECTED_DOMAINS:
        emit(
            "REJECTED", correlation_id, "Reviewed catalog domain set or order mismatch"
        )
        return 8

    plan = {
        "namespace": NAMESPACE,
        "deployment": DEPLOYMENT,
        "service": SERVICE,
        "image": image,
        "catalogSha256": actual_hash,
        "expectedDomainCount": len(EXPECTED_DOMAINS),
    }
    if not execute:
        emit(
            "COMPLETED",
            correlation_id,
            "Catalog rollout dry-run completed",
            mode="DRY_RUN",
            plan=plan,
        )
        return 0

    service_account_result = run(
        [
            "kubectl",
            "get",
            "serviceaccount",
            SERVICE_ACCOUNT,
            "-n",
            NAMESPACE,
            "-o",
            "json",
        ]
    )
    if service_account_result.returncode != 0:
        emit(
            "REJECTED",
            correlation_id,
            "Search service account not readable",
            error=_detail(service_account_result),
        )
        return 9
    service_account = json.loads(service_account_result.stdout)
    workload_identity_client_id = (
        service_account.get("metadata", {})
        .get("annotations", {})
        .get("azure.workload.identity/client-id", "")
        .strip()
    )
    if not workload_identity_client_id:
        emit("REJECTED", correlation_id, "Search workload identity is not configured")
        return 10
    plan["serviceBusNamespaceFqdn"] = SERVICE_BUS_NAMESPACE_FQDN
    plan["workloadIdentityClientId"] = workload_identity_client_id

    current = run(
        ["kubectl", "get", "deployment", DEPLOYMENT, "-n", NAMESPACE, "-o", "json"]
    )
    if current.returncode != 0:
        emit(
            "REJECTED",
            correlation_id,
            "Target deployment not readable",
            error=_detail(current),
        )
        return 11
    deployment = json.loads(current.stdout)
    previous_revision = (
        deployment.get("metadata", {})
        .get("annotations", {})
        .get("deployment.kubernetes.io/revision")
    )
    if not previous_revision:
        emit("REJECTED", correlation_id, "Target deployment revision is missing")
        return 12

    patch = json.dumps(
        {
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": CONTAINER,
                                "image": image,
                                "env": [
                                    {
                                        "name": "SERVICE_BUS_NAMESPACE_FQDN",
                                        "value": SERVICE_BUS_NAMESPACE_FQDN,
                                    },
                                    {
                                        "name": "SEARCHEVENTS_REQUIRE_BUS",
                                        "value": "true",
                                    },
                                ],
                            }
                        ]
                    }
                }
            }
        }
    )
    server_dry_run = run(
        [
            "kubectl",
            "patch",
            "deployment",
            DEPLOYMENT,
            "-n",
            NAMESPACE,
            "--type=strategic",
            "--patch",
            patch,
            "--dry-run=server",
            "-o",
            "name",
        ]
    )
    if server_dry_run.returncode != 0:
        emit(
            "REJECTED",
            correlation_id,
            "Server-side dry-run failed",
            error=_detail(server_dry_run),
        )
        return 13

    changed = run(
        [
            "kubectl",
            "patch",
            "deployment",
            DEPLOYMENT,
            "-n",
            NAMESPACE,
            "--type=strategic",
            "--patch",
            patch,
        ]
    )
    mutated = changed.returncode == 0
    try:
        if not mutated:
            raise RuntimeError(_detail(changed))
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
            raise RuntimeError(_detail(rollout))
        validation = verify_catalog()
    except Exception as exc:
        rollback = []
        if mutated:
            undo = run(
                [
                    "kubectl",
                    "rollout",
                    "undo",
                    f"deployment/{DEPLOYMENT}",
                    f"--to-revision={previous_revision}",
                    "-n",
                    NAMESPACE,
                ]
            )
            restored = run(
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
            rollback = [
                {"action": "undo", "exitCode": undo.returncode, "error": _detail(undo)},
                {
                    "action": "verify",
                    "exitCode": restored.returncode,
                    "error": _detail(restored),
                },
            ]
        emit(
            "FAILED",
            correlation_id,
            "Catalog rollout failed; rollback attempted",
            error=str(exc),
            rollback=rollback,
        )
        return 14

    emit(
        "COMPLETED",
        correlation_id,
        "Search discovery catalog rollout completed",
        mode="EXECUTE",
        plan=plan,
        validation=validation,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
