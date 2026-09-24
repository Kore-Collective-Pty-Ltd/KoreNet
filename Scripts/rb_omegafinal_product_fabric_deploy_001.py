#!/usr/bin/env python3
"""Deploy the validated OmegaFinal product-fabric contract as an immutable ConfigMap."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-OMEGAFINAL-PRODUCT-FABRIC-DEPLOY-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "default"
CONFIG_MAP = "omegafinal-product-fabric-v1"
CONTRACT_KEY = "omegafinal_product_fabric.v1.json"
CONTRACT_PATH = Path("services/shared") / CONTRACT_KEY
SCRIPT = Path(__file__)


class RunbookError(RuntimeError):
    """Fail-closed product-fabric deployment error."""


def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=120)


def sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "omegafinal.product_fabric.deploy",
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
        )
    )


def validate_contract(payload: bytes, expected_sha256: str) -> dict[str, Any]:
    if not isinstance(expected_sha256, str) or len(expected_sha256) != 64:
        raise RunbookError("contractSha256 must be a lowercase SHA-256 digest")
    if any(character not in "0123456789abcdef" for character in expected_sha256):
        raise RunbookError("contractSha256 must be a lowercase SHA-256 digest")
    if sha256(payload) != expected_sha256:
        raise RunbookError("contract SHA-256 does not match the approval-bound payload")
    try:
        document = json.loads(payload)
    except json.JSONDecodeError as error:
        raise RunbookError("contract payload is not valid JSON") from error
    graph = document.get("sharedIntegration", {}).get("controlGraph", {})
    products = document.get("products", [])
    routes = graph.get("routes", [])
    product_keys = [str(product.get("key", "")).strip() for product in products]
    route_products = [str(route.get("product", "")).strip() for route in routes]
    routes_are_complete = all(
        isinstance(route, dict)
        and all(
            route.get(field)
            for field in (
                "product",
                "gateway",
                "controlPlane",
                "panels",
                "trunks",
                "linkedSignals",
            )
        )
        for route in routes
    )
    if (
        document.get("schema") != "korenet.omegafinal-product-fabric/v1"
        or graph.get("schema") != "korenet.omegafinal-control-graph/v1"
        or graph.get("status") != "CONTRACT_DEFINED_RUNTIME_EVIDENCE_REQUIRED"
        or graph.get("directExecution") is not False
        or not product_keys
        or "" in product_keys
        or len(set(product_keys)) != len(product_keys)
        or len(route_products) != len(product_keys)
        or len(set(route_products)) != len(route_products)
        or set(route_products) != set(product_keys)
        or not routes_are_complete
    ):
        raise RunbookError("contract control graph failed deployment invariants")
    return document


def get_configmap() -> dict[str, Any] | None:
    result = run(
        ["kubectl", "-n", NAMESPACE, "get", "configmap", CONFIG_MAP, "-o", "json"]
    )
    if result.returncode == 0:
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError as error:
            raise RunbookError("kubectl returned malformed ConfigMap JSON") from error
    if "NotFound" in result.stderr or "not found" in result.stderr.lower():
        return None
    raise RunbookError((result.stderr or result.stdout)[-2000:])


def verify_configmap(document: dict[str, Any], expected_sha256: str) -> None:
    payload = document.get("data", {}).get(CONTRACT_KEY)
    if document.get("immutable") is not True or not isinstance(payload, str):
        raise RunbookError("deployed ConfigMap is not immutable or payload is missing")
    validate_contract(payload.encode("utf-8"), expected_sha256)


def build_configmap_manifest(
    payload: str, source_commit: str, contract_sha256: str
) -> dict[str, Any]:
    return {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {
            "name": CONFIG_MAP,
            "namespace": NAMESPACE,
            "annotations": {
                "korenet.io/source-commit": source_commit,
                "korenet.io/contract-sha256": contract_sha256,
            },
        },
        "immutable": True,
        "data": {CONTRACT_KEY: payload},
    }


def create_args(manifest_path: Path, dry_run: bool) -> list[str]:
    args = [
        "kubectl",
        "-n",
        NAMESPACE,
        "create",
        "-f",
        str(manifest_path),
        "-o",
        "json",
    ]
    if dry_run:
        args.extend(["--dry-run=server", "-o", "name"])
    return args


def execute(parameters: dict[str, Any], correlation_id: str) -> int:
    source_commit = parameters.get("sourceCommit")
    image_source_commit = os.environ.get("KORENET_IMAGE_SOURCE_SHA", "")
    if not isinstance(source_commit, str) or len(source_commit) != 40:
        raise RunbookError("sourceCommit must be a 40-character lowercase commit")
    if any(character not in "0123456789abcdef" for character in source_commit):
        raise RunbookError("sourceCommit must be a 40-character lowercase commit")
    if not image_source_commit:
        raise RunbookError("executor image source provenance is unavailable")
    if source_commit != image_source_commit:
        raise RunbookError("sourceCommit does not match executor image provenance")
    expected_sha256 = parameters.get("contractSha256")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or intent != {
        "runbookId": RUNBOOK_ID,
        "requestedAction": "DEPLOY_OMEGAFINAL_PRODUCT_FABRIC_CONFIGMAP",
        "movesMoney": False,
        "setsCustomerVisible": True,
    }:
        raise RunbookError("executionIntentObject mismatch")

    repo_root = Path(os.environ.get("REPO_ROOT", ".")).resolve()
    contract_path = repo_root / CONTRACT_PATH
    payload = contract_path.read_bytes()
    validate_contract(payload, expected_sha256)
    manifest = build_configmap_manifest(
        payload.decode("utf-8"), source_commit, expected_sha256
    )

    existing = get_configmap()
    if existing is not None:
        verify_configmap(existing, expected_sha256)
        emit(
            "COMPLETED",
            correlation_id,
            "already deployed",
            mode="IDEMPOTENT",
            namespace=NAMESPACE,
            configMap=CONFIG_MAP,
            contractSha256=expected_sha256,
        )
        return 0

    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", suffix=".json", delete=False
    ) as manifest_file:
        json.dump(manifest, manifest_file, separators=(",", ":"))
        manifest_path = Path(manifest_file.name)

    created_uid: str | None = None
    try:
        dry_run = run(create_args(manifest_path, True))
        if dry_run.returncode != 0:
            raise RunbookError(
                f"server-side dry-run failed: {(dry_run.stderr or dry_run.stdout)[-2000:]}"
            )
        if parameters.get("execute") is not True:
            emit(
                "COMPLETED",
                correlation_id,
                "server-side dry-run passed",
                mode="DRY_RUN",
                namespace=NAMESPACE,
                configMap=CONFIG_MAP,
                contractSha256=expected_sha256,
            )
            return 0

        applied = run(create_args(manifest_path, False))
        if applied.returncode != 0:
            raise RunbookError(
                f"ConfigMap create failed: {(applied.stderr or applied.stdout)[-2000:]}"
            )
        try:
            created_document = json.loads(applied.stdout)
        except json.JSONDecodeError as error:
            raise RunbookError("ConfigMap create returned malformed JSON") from error
        created_uid = str(created_document.get("metadata", {}).get("uid", "")).strip()
        if not created_uid:
            raise RunbookError("ConfigMap create response did not include metadata.uid")
        observed = get_configmap()
        if observed is None:
            raise RunbookError("ConfigMap was not observable after creation")
        if str(observed.get("metadata", {}).get("uid", "")).strip() != created_uid:
            raise RunbookError(
                "observed ConfigMap UID does not match the created object"
            )
        verify_configmap(observed, expected_sha256)
    except Exception as error:
        if created_uid:
            deleted = run(
                [
                    "kubectl",
                    "-n",
                    NAMESPACE,
                    "delete",
                    "configmap",
                    CONFIG_MAP,
                    f"--preconditions=uid={created_uid}",
                ]
            )
            if deleted.returncode != 0:
                raise RunbookError(
                    "post-create verification failed and UID-bound rollback failed: "
                    f"{(deleted.stderr or deleted.stdout)[-2000:]}"
                ) from error
        raise
    finally:
        manifest_path.unlink(missing_ok=True)

    emit(
        "COMPLETED",
        correlation_id,
        "immutable product fabric deployed and verified",
        mode="APPLIED",
        namespace=NAMESPACE,
        configMap=CONFIG_MAP,
        contractSha256=expected_sha256,
        controlRoutes=len(
            json.loads(observed["data"][CONTRACT_KEY])["sharedIntegration"][
                "controlGraph"
            ]["routes"]
        ),
    )
    return 0


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "missing")
    try:
        if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise RunbookError("runbookId mismatch")
        if os.environ.get("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
            raise RunbookError("confirmation phrase mismatch")
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
        if not isinstance(parameters, dict):
            raise RunbookError("parameters must be a JSON object")
        return execute(parameters, correlation_id)
    except (OSError, ValueError, RunbookError) as error:
        emit("FAILED", correlation_id, str(error))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
