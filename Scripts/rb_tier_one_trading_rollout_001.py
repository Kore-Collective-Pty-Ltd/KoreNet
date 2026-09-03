#!/usr/bin/env python3
"""RB-TIER-ONE-TRADING-ROLLOUT-001: health-gated Tier One host cutover."""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import subprocess
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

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
CLIENT_ID_PLACEHOLDER = "REPLACE_WITH_TIER_ONE_CLIENT_ID"
FIELD_MANAGER = "tier-one-trading-rollout"
RESOURCES = (
    ("configmap", "tier-one-trading-upstreams"),
    ("networkpolicy", "allow-tier-one-trading-to-koreoracle"),
    ("secretproviderclass", "tier-one-trading-keyvault"),
    ("serviceaccount", "tier-one-trading"),
    ("deployment", DEPLOYMENT),
    ("service", "tier-one-trading"),
    ("ingress", "korenet-trading"),
    ("ingress", "koretradex"),
)
LEGACY_AZURE_CREDENTIAL_ENV = (
    "AZURE_CLIENT_ID",
    "AZURE_CLIENT_SECRET",
    "AZURE_TENANT_ID",
)
M365_AUTH_ENV = (
    "M365_CLIENT_ID",
    "M365_CLIENT_SECRET",
    "M365_TENANT_ID",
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


def render_manifest(manifest_text: str, image: str, client_id: str) -> str:
    if manifest_text.count(CLIENT_ID_PLACEHOLDER) != 2:
        raise ValueError("Reviewed manifest must contain two client ID placeholders")
    documents = [
        document
        for document in yaml.safe_load_all(
            manifest_text.replace(CLIENT_ID_PLACEHOLDER, client_id)
        )
        if document
    ]
    deployment = next(
        document for document in documents if document["kind"] == "Deployment"
    )
    container = next(
        item
        for item in deployment["spec"]["template"]["spec"]["containers"]
        if item["name"] == DEPLOYMENT
    )
    container["image"] = image
    return yaml.safe_dump_all(documents, sort_keys=False)


def build_reconciliation_manifest(rendered: str) -> str:
    documents = [document for document in yaml.safe_load_all(rendered) if document]
    by_kind = {document["kind"]: document for document in documents}
    secret_provider = by_kind["SecretProviderClass"]
    service_account = by_kind["ServiceAccount"]
    deployment = by_kind["Deployment"]
    config_map = by_kind["ConfigMap"]
    container = next(
        item
        for item in deployment["spec"]["template"]["spec"]["containers"]
        if item["name"] == DEPLOYMENT
    )
    m365_env = [item for item in container["env"] if item["name"] in M365_AUTH_ENV]
    reconciliation = [
        config_map,
        {
            "apiVersion": secret_provider["apiVersion"],
            "kind": "SecretProviderClass",
            "metadata": {"name": "tier-one-trading-keyvault", "namespace": NAMESPACE},
            "spec": {
                "parameters": {
                    "clientID": secret_provider["spec"]["parameters"]["clientID"]
                }
            },
        },
        {
            "apiVersion": "v1",
            "kind": "ServiceAccount",
            "metadata": {
                "name": "tier-one-trading",
                "namespace": NAMESPACE,
                "annotations": {
                    "azure.workload.identity/client-id": service_account["metadata"][
                        "annotations"
                    ]["azure.workload.identity/client-id"]
                },
            },
        },
        {
            "apiVersion": "apps/v1",
            "kind": "Deployment",
            "metadata": {"name": DEPLOYMENT, "namespace": NAMESPACE},
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {
                                "name": DEPLOYMENT,
                                "image": container["image"],
                                "envFrom": container["envFrom"],
                                "env": m365_env,
                            }
                        ]
                    }
                }
            },
        },
    ]
    return yaml.safe_dump_all(reconciliation, sort_keys=False)


def build_remaining_manifest(rendered: str) -> str:
    reconciled_kinds = {"ConfigMap", "SecretProviderClass", "ServiceAccount", "Deployment"}
    documents = [
        document
        for document in yaml.safe_load_all(rendered)
        if document and document["kind"] not in reconciled_kinds
    ]
    return yaml.safe_dump_all(documents, sort_keys=False)


def legacy_azure_env_cleanup_args(*, dry_run: bool) -> list[str]:
    args = [
        "kubectl",
        "set",
        "env",
        f"deployment/{DEPLOYMENT}",
        *(f"{name}-" for name in LEGACY_AZURE_CREDENTIAL_ENV),
        "-n",
        NAMESPACE,
    ]
    if dry_run:
        args.extend(["--dry-run=server", "-o", "name"])
    return args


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


def validate_m365_auth_contract(
    status_code: int,
    status_payload: dict[str, Any],
    redirect_status: int,
    redirect_location: str,
) -> dict[str, Any]:
    if status_code != 200 or status_payload.get("m365_configured") is not True:
        raise RuntimeError("Tier One M365 authentication is not configured")
    if (
        status_payload.get("allow_all_m365_users") is not False
        or status_payload.get("required_domain") != "korenet.cloud"
        or not str(status_payload.get("tenant_id") or "").strip()
    ):
        raise RuntimeError("Tier One M365 tenant/domain posture is invalid")
    if redirect_status not in {301, 302, 303, 307, 308}:
        raise RuntimeError(
            "Tier One M365 login did not return an authorization redirect"
        )
    parsed = urllib.parse.urlparse(redirect_location)
    query = urllib.parse.parse_qs(parsed.query)
    redirect_uri = (query.get("redirect_uri") or [""])[0]
    client_id = (query.get("client_id") or [""])[0]
    if (
        parsed.scheme != "https"
        or parsed.hostname != "login.microsoftonline.com"
        or not client_id
        or redirect_uri != "https://trading.korenet.cloud/auth/callback"
    ):
        raise RuntimeError("Tier One M365 authorization redirect contract failed")
    return {
        "configured": True,
        "tenantId": status_payload["tenant_id"],
        "requiredDomain": status_payload["required_domain"],
        "callback": redirect_uri,
    }


def verify_m365_auth() -> dict[str, Any]:
    connection = http.client.HTTPConnection(
        "tier-one-trading.default.svc.cluster.local", 80, timeout=10
    )
    headers = {
        "Host": "trading.korenet.cloud",
        "X-Forwarded-Host": "trading.korenet.cloud",
        "X-Forwarded-Proto": "https",
    }
    try:
        connection.request("GET", "/auth/status", headers=headers)
        status_response = connection.getresponse()
        status_code = status_response.status
        status_payload = json.loads(status_response.read().decode("utf-8"))
        connection.close()

        connection = http.client.HTTPConnection(
            "tier-one-trading.default.svc.cluster.local", 80, timeout=10
        )
        connection.request("GET", "/auth/login/m365", headers=headers)
        login_response = connection.getresponse()
        redirect_status = login_response.status
        redirect_location = login_response.getheader("Location", "")
        login_response.read()
    finally:
        connection.close()
    return validate_m365_auth_contract(
        status_code,
        status_payload,
        redirect_status,
        redirect_location,
    )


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
    readiness["m365"] = verify_m365_auth()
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

    try:
        rendered = render_manifest(
            manifest.read_text(encoding="utf-8"), image, workload_identity_client_id
        )
    except (KeyError, StopIteration, TypeError, ValueError, yaml.YAMLError) as error:
        emit("REJECTED", correlation_id, f"Reviewed manifest rendering failed: {error}")
        return 13
    if CLIENT_ID_PLACEHOLDER in rendered or "${" in rendered:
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
        "m365AuthenticationRequired": True,
        "m365Callback": "https://trading.korenet.cloud/auth/callback",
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
        reconciliation_manifest = directory / "tier-one-reconciliation.yaml"
        remaining_manifest = directory / "tier-one-remaining.yaml"
        rendered_manifest.write_text(rendered, encoding="utf-8")
        reconciliation_manifest.write_text(
            build_reconciliation_manifest(rendered), encoding="utf-8"
        )
        remaining_manifest.write_text(
            build_remaining_manifest(rendered), encoding="utf-8"
        )
        existed = snapshot(directory)
        reconciliation_dry_run = run(
            [
                "kubectl",
                "apply",
                "--server-side",
                "--force-conflicts",
                f"--field-manager={FIELD_MANAGER}",
                "--dry-run=server",
                "-f",
                str(reconciliation_manifest),
                "-o",
                "name",
            ]
        )
        credential_cleanup_dry_run = run(
            legacy_azure_env_cleanup_args(dry_run=True)
        )
        full_dry_run = run(
            [
                "kubectl",
                "apply",
                "--server-side",
                "--force-conflicts",
                f"--field-manager={FIELD_MANAGER}",
                "--dry-run=server",
                "-f",
                str(remaining_manifest),
                "-f",
                str(koretradex_ingress),
                "-o",
                "name",
            ]
        )
        if (
            reconciliation_dry_run.returncode != 0
            or credential_cleanup_dry_run.returncode != 0
            or full_dry_run.returncode != 0
        ):
            emit(
                "REJECTED",
                correlation_id,
                "Server-side dry-run failed",
                stderr=(
                    reconciliation_dry_run.stderr
                    or credential_cleanup_dry_run.stderr
                    or full_dry_run.stderr
                )[-3000:],
            )
            return 10
        try:
            reconciled = run(
                [
                    "kubectl",
                    "apply",
                    "--server-side",
                    "--force-conflicts",
                    f"--field-manager={FIELD_MANAGER}",
                    "-f",
                    str(reconciliation_manifest),
                ]
            )
            if reconciled.returncode != 0:
                raise RuntimeError((reconciled.stderr or reconciled.stdout)[-3000:])
            credential_cleanup = run(
                legacy_azure_env_cleanup_args(dry_run=False)
            )
            if credential_cleanup.returncode != 0:
                raise RuntimeError(
                    (credential_cleanup.stderr or credential_cleanup.stdout)[-3000:]
                )
            applied = run(
                [
                    "kubectl",
                    "apply",
                    "--server-side",
                    f"--field-manager={FIELD_MANAGER}",
                    "-f",
                    str(remaining_manifest),
                    "-f",
                    str(koretradex_ingress),
                ]
            )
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
