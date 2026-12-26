#!/usr/bin/env python3
"""RB-KOREORACLE-REPAIR-001: Entra-gated KoreOracle backend and MCP rollout."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-KOREORACLE-REPAIR-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
API_APP_ID = "40509499-c09d-481f-ba4b-8e514efcad0f"
API_APP_OBJECT_ID = "21c2e3f5-aa1d-47db-abae-083ca287a103"
API_SP_OBJECT_ID = "98ad60e2-7855-48b7-8c40-5e942fda9d19"
MCP_CLIENT_ID = "c5141087-5b19-4952-8e40-02171d4403d1"
MCP_SP_OBJECT_ID = "40fb32b2-75ae-4e42-b87f-8e63790c34c0"
TIER_ONE_CLIENT_ID = "5d840fb2-3819-45ca-b8ca-4448f49942b1"
TIER_ONE_SP_OBJECT_ID = "89cc3dee-d58f-4da2-a63a-1e52366a8364"
ROLE_ID = "97251627-e0ca-58c9-a846-69a6900aca53"
ROLE_VALUE = "KoreOracle.Read"
GRAPH_SCOPE = "https://graph.microsoft.com/.default"
GRAPH_CLIENT_ID_ENV = "KOREORACLE_GRAPH_CLIENT_ID"
ROLE_CONSUMERS = (
    ("mcp-koreoracle", MCP_CLIENT_ID, MCP_SP_OBJECT_ID),
    ("tier-one-trading", TIER_ONE_CLIENT_ID, TIER_ONE_SP_OBJECT_ID),
)
BACKEND_NAMESPACE = "korenet"
# Upstream of mcp-koreoracle (KORE_ORACLE_ENDPOINT), which the verification gate calls.
BACKEND_DEPLOYMENT = "korenet-akskoreneet-koreoracle"
# Behind svc/koreoracle, which is tier-one-trading's TIER_ONE_MARKET_DATA_URL upstream.
# Both must carry the same image or the two services serve different KoreOracle builds.
TIER_ONE_BACKEND_DEPLOYMENT = "koreoracle"
BACKEND_DEPLOYMENTS = (BACKEND_DEPLOYMENT, TIER_ONE_BACKEND_DEPLOYMENT)
BACKEND_CONTAINER = "koreoracle"
MCP_NAMESPACE = "korenet-copilot"
MCP_DEPLOYMENT = "mcp-koreoracle"
MCP_CONTAINER = "mcp-koreoracle"
MCP_CONFIGMAP = "mcp-koreoracle-config"
MCP_SERVICE = "mcp-koreoracle"
MCP_CONFIG_PATH = Path("deploy/k8s/mcp-koreoracle/configmap.yaml")
MANIFEST_PATHS = (
    Path("KoreOracle.Module/k8s.yaml"),
    MCP_CONFIG_PATH,
    Path("deploy/k8s/mcp-koreoracle/deployment.yaml"),
    Path("deploy/k8s/mcp-koreoracle/service.yaml"),
)
BACKEND_IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/(?:korenet/)?koreoracle@sha256:[a-f0-9]{64}$"
)
MCP_IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/mcp/koreoracle@sha256:[a-f0-9]{64}$"
)


class RunbookError(RuntimeError):
    pass


_graph_credential: Any | None = None


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "koreoracle.repair",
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
        ),
        flush=True,
    )


def run(command: list[str], timeout: int = 600) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def require_success(result: subprocess.CompletedProcess[str], operation: str) -> str:
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()[-2000:]
        raise RunbookError(f"{operation} failed: {detail}")
    return result.stdout


def manifest_sha256(repo_root: Path) -> str:
    digest = hashlib.sha256()
    for relative_path in sorted(MANIFEST_PATHS, key=str):
        path = repo_root / relative_path
        if not path.is_file():
            raise RunbookError(f"Required manifest missing: {relative_path}")
        digest.update(str(relative_path).replace("\\", "/").encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def load_parameters(repo_root: Path) -> dict[str, Any]:
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("Invalid parameters JSON") from error
    if not isinstance(parameters, dict):
        raise RunbookError("Runbook parameters must be an object")
    backend_image = parameters.get("backendImage")
    mcp_image = parameters.get("mcpImage")
    if not isinstance(backend_image, str) or not BACKEND_IMAGE_RE.fullmatch(
        backend_image
    ):
        raise RunbookError("backendImage must be an immutable KoreOracle ACR digest")
    if not isinstance(mcp_image, str) or not MCP_IMAGE_RE.fullmatch(mcp_image):
        raise RunbookError("mcpImage must be an immutable MCP KoreOracle ACR digest")
    expected_hash = manifest_sha256(repo_root)
    if parameters.get("manifestSha256") != expected_hash:
        raise RunbookError(f"Manifest SHA-256 mismatch; expected {expected_hash}")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or intent.get("runbookId") != RUNBOOK_ID:
        raise RunbookError("A matching executionIntentObject is required")
    if intent.get("movesMoney") is not False:
        raise RunbookError("executionIntentObject.movesMoney must be false")
    if not isinstance(parameters.get("execute", False), bool):
        raise RunbookError("execute must be a boolean")
    return parameters


def graph_json(method: str, path: str, body: object | None = None) -> Any:
    global _graph_credential
    try:
        from azure.identity import WorkloadIdentityCredential

        if _graph_credential is None:
            client_id = os.environ.get(GRAPH_CLIENT_ID_ENV)
            tenant_id = os.environ.get("AZURE_TENANT_ID", TENANT_ID)
            token_file = os.environ.get("AZURE_FEDERATED_TOKEN_FILE")
            if not client_id or not token_file:
                raise RunbookError(
                    "Dedicated KoreOracle Graph Workload Identity is not configured"
                )
            _graph_credential = WorkloadIdentityCredential(
                tenant_id=tenant_id,
                client_id=client_id,
                token_file_path=token_file,
            )
        token = _graph_credential.get_token(GRAPH_SCOPE).token
    except RunbookError:
        raise
    except Exception as error:
        raise RunbookError(
            "Microsoft Graph Workload Identity token acquisition failed"
        ) from error

    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        f"https://graph.microsoft.com/v1.0/{path.lstrip('/')}",
        data=data,
        method=method,
    )
    request.add_header("Authorization", f"Bearer {token}")
    request.add_header("Accept", "application/json")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            output = response.read()
    except urllib.error.HTTPError as error:
        detail = "diagnostic-unavailable"
        try:
            payload = json.loads(error.read().decode("utf-8"))
            graph_error = payload.get("error", {}) if isinstance(payload, dict) else {}
            code = graph_error.get("code")
            message = graph_error.get("message")
            if isinstance(code, str) and isinstance(message, str):
                sanitized = f"{code}: {message}"
                detail = re.sub(r"[\x00-\x1f\x7f]", " ", sanitized)[:500]
        except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
            pass
        raise RunbookError(
            f"Graph {method} {path} returned HTTP {error.code}: {detail}"
        ) from error
    except urllib.error.URLError as error:
        raise RunbookError(f"Graph {method} {path} is unreachable") from error
    if not output:
        return None
    try:
        return json.loads(output.decode("utf-8"))
    except json.JSONDecodeError as error:
        raise RunbookError(f"Graph {method} {path} returned malformed JSON") from error


def read_entra_state() -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    application = graph_json(
        "GET", f"applications/{API_APP_OBJECT_ID}?$select=appId,appRoles"
    )
    if application.get("appId") != API_APP_ID:
        raise RunbookError(
            "KoreNet API application object does not match the approved app ID"
        )
    assignments: dict[str, list[dict[str, Any]]] = {}
    for consumer_name, client_id, principal_id in ROLE_CONSUMERS:
        principal = graph_json(
            "GET",
            f"servicePrincipals/{principal_id}?$select=appId,servicePrincipalType",
        )
        if (
            principal.get("appId") != client_id
            or principal.get("servicePrincipalType") != "ManagedIdentity"
        ):
            raise RunbookError(
                f"{consumer_name} principal is not the approved managed identity"
            )
        assignments[principal_id] = graph_json(
            "GET", f"servicePrincipals/{principal_id}/appRoleAssignments"
        ).get("value", [])
    return application.get("appRoles", []), assignments


def ensure_entra_role(
    original_roles: list[dict[str, Any]],
    assignments: dict[str, list[dict[str, Any]]],
) -> tuple[bool, list[str]]:
    conflicting_roles = [
        role
        for role in original_roles
        if role.get("id") == ROLE_ID or role.get("value") == ROLE_VALUE
    ]
    if conflicting_roles and not any(
        role.get("id") == ROLE_ID
        and role.get("value") == ROLE_VALUE
        and role.get("isEnabled") is True
        and role.get("allowedMemberTypes") == ["Application"]
        for role in conflicting_roles
    ):
        raise RunbookError(
            "Existing KoreOracle Entra role conflicts with the approved contract"
        )
    role_added = not any(role.get("id") == ROLE_ID for role in original_roles)
    if role_added:
        updated_roles = [
            *original_roles,
            {
                "allowedMemberTypes": ["Application"],
                "description": "Read-only KoreOracle market, FX, health, and provenance access.",
                "displayName": "KoreOracle Read",
                "id": ROLE_ID,
                "isEnabled": True,
                "origin": "Application",
                "value": ROLE_VALUE,
            },
        ]
        graph_json(
            "PATCH", f"applications/{API_APP_OBJECT_ID}", {"appRoles": updated_roles}
        )
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            resource = graph_json(
                "GET", f"servicePrincipals/{API_SP_OBJECT_ID}?$select=appRoles"
            )
            if any(role.get("id") == ROLE_ID for role in resource.get("appRoles", [])):
                break
            time.sleep(3)
        else:
            raise RunbookError(
                "KoreOracle.Read did not propagate to the API service principal"
            )
    assignments_added: list[str] = []
    for _, _, principal_id in ROLE_CONSUMERS:
        assignment_added = not any(
            item.get("resourceId") == API_SP_OBJECT_ID
            and item.get("appRoleId") == ROLE_ID
            for item in assignments[principal_id]
        )
        if assignment_added:
            graph_json(
                "POST",
                f"servicePrincipals/{principal_id}/appRoleAssignments",
                {
                    "principalId": principal_id,
                    "resourceId": API_SP_OBJECT_ID,
                    "appRoleId": ROLE_ID,
                },
            )
            assignments_added.append(principal_id)
    return role_added, assignments_added


def snapshot_resource(resource: str, name: str, namespace: str, target: Path) -> None:
    output = require_success(
        run(["kubectl", "get", resource, name, "-n", namespace, "-o", "json"]),
        f"snapshot {resource}/{name}",
    )
    document = json.loads(output)
    document.pop("status", None)
    metadata = document.get("metadata", {})
    for field in (
        "resourceVersion",
        "uid",
        "creationTimestamp",
        "generation",
        "managedFields",
        "selfLink",
    ):
        metadata.pop(field, None)
    annotations = metadata.get("annotations", {})
    annotations.pop("kubectl.kubernetes.io/last-applied-configuration", None)
    annotations.pop("deployment.kubernetes.io/revision", None)
    target.write_text(json.dumps(document, indent=2), encoding="utf-8")


def restore_resources(snapshot_paths: list[Path]) -> list[str]:
    outcomes: list[str] = []
    for path in reversed(snapshot_paths):
        result = run(["kubectl", "apply", "-f", str(path)], 300)
        outcomes.append(f"{path.name}:{result.returncode}")
    return outcomes


def rollback_entra(
    original_roles: list[dict[str, Any]],
    role_added: bool,
    assignments_added: list[str],
) -> list[str]:
    outcomes: list[str] = []
    for principal_id in assignments_added:
        assignments = graph_json(
            "GET", f"servicePrincipals/{principal_id}/appRoleAssignments"
        ).get("value", [])
        for assignment in assignments:
            if (
                assignment.get("resourceId") == API_SP_OBJECT_ID
                and assignment.get("appRoleId") == ROLE_ID
            ):
                graph_json(
                    "DELETE",
                    f"servicePrincipals/{principal_id}/appRoleAssignments/{assignment['id']}",
                )
                outcomes.append(f"assignment-removed:{principal_id}")
    if role_added:
        graph_json(
            "PATCH", f"applications/{API_APP_OBJECT_ID}", {"appRoles": original_roles}
        )
        outcomes.append("app-roles-restored")
    return outcomes


def rollout(deployment: str, namespace: str) -> None:
    require_success(
        run(
            [
                "kubectl",
                "rollout",
                "status",
                f"deployment/{deployment}",
                "-n",
                namespace,
                "--timeout=600s",
            ],
            660,
        ),
        f"rollout {namespace}/{deployment}",
    )


def mcp_request(
    payload: dict[str, Any], session_id: str | None = None
) -> tuple[dict[str, Any] | None, str | None]:
    request = urllib.request.Request(
        "http://127.0.0.1:18082/mcp",
        data=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            **({"mcp-session-id": session_id} if session_id else {}),
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        response_session = response.headers.get("mcp-session-id") or session_id
        body = response.read().decode("utf-8")
    data_line = next(
        (line[6:] for line in body.splitlines() if line.startswith("data: ")),
        None,
    )
    return (json.loads(data_line) if data_line else None), response_session


def verify_mcp() -> dict[str, Any]:
    process = subprocess.Popen(
        [
            "kubectl",
            "port-forward",
            f"service/{MCP_SERVICE}",
            "18082:8080",
            "-n",
            MCP_NAMESPACE,
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 60
        last_error = ""
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(
                    "http://127.0.0.1:18082/readyz", timeout=5
                ) as response:
                    readiness = json.loads(response.read().decode("utf-8"))
                if response.status == 200 and readiness.get("status") == "ready":
                    break
            except Exception as error:
                last_error = str(error)
            time.sleep(2)
        else:
            raise RunbookError(f"MCP /readyz verification failed: {last_error}")

        initialize, session_id = mcp_request(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {
                        "name": "koreoracle-repair-verifier",
                        "version": "1.0.0",
                    },
                },
            }
        )
        if not session_id or not initialize or "result" not in initialize:
            raise RunbookError("MCP initialize response was invalid")
        mcp_request(
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            session_id,
        )
        tool_response, _ = mcp_request(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "koreoracle_getPriceFeed",
                    "arguments": {"assetPair": "BTC/USD"},
                },
            },
            session_id,
        )
        result = tool_response.get("result", {}) if tool_response else {}
        if result.get("isError") is True:
            raise RunbookError("MCP price-feed tool returned an error result")
        content = result.get("content", [])
        text = next(
            (item.get("text") for item in content if item.get("type") == "text"),
            None,
        )
        evidence = json.loads(text) if isinstance(text, str) else {}
        if (
            not isinstance(evidence.get("twap"), (int, float))
            or evidence["twap"] <= 0
            or len(evidence.get("kept", [])) < 3
            or evidence.get("stalenessSeconds", 61) > 60
        ):
            raise RunbookError("MCP price-feed evidence failed integrity gates")
        return {
            "readiness": readiness,
            "priceFeed": {
                "assetPair": evidence.get("assetPair"),
                "sampleCount": len(evidence["kept"]),
                "rejectedCount": len(evidence.get("rejected", [])),
                "stalenessSeconds": evidence["stalenessSeconds"],
                "correlationId": evidence.get("correlationId"),
            },
        }
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    try:
        if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
            raise RunbookError("Runbook ID mismatch")
        if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
            raise RunbookError("Confirmation phrase mismatch")
        repo_root = Path(os.environ.get("REPO_ROOT", Path.cwd()))
        parameters = load_parameters(repo_root)
        original_roles, assignments = read_entra_state()
        plan = {
            "tenantId": TENANT_ID,
            "apiAppId": API_APP_ID,
            "mcpClientId": MCP_CLIENT_ID,
            "tierOneClientId": TIER_ONE_CLIENT_ID,
            "roleId": ROLE_ID,
            "roleValue": ROLE_VALUE,
            "backendImage": parameters["backendImage"],
            "backendDeployments": list(BACKEND_DEPLOYMENTS),
            "mcpImage": parameters["mcpImage"],
            "pnrPreflightDisabled": False,
        }
        if parameters.get("execute") is not True:
            emit(
                "COMPLETED",
                correlation_id,
                "KoreOracle repair dry-run completed",
                mode="DRY_RUN",
                plan=plan,
            )
            return 0

        with tempfile.TemporaryDirectory(prefix="koreoracle-repair-") as temp_dir:
            temp = Path(temp_dir)
            backend_snapshots = [
                temp / f"backend-{backend}.yaml" for backend in BACKEND_DEPLOYMENTS
            ]
            snapshots = backend_snapshots + [
                temp / "mcp-deployment.yaml",
                temp / "mcp-configmap.yaml",
            ]
            for backend, snapshot in zip(BACKEND_DEPLOYMENTS, backend_snapshots):
                snapshot_resource("deployment", backend, BACKEND_NAMESPACE, snapshot)
            snapshot_resource(
                "deployment", MCP_DEPLOYMENT, MCP_NAMESPACE, snapshots[-2]
            )
            snapshot_resource("configmap", MCP_CONFIGMAP, MCP_NAMESPACE, snapshots[-1])
            role_added = False
            assignments_added: list[str] = []
            try:
                role_added, assignments_added = ensure_entra_role(
                    original_roles, assignments
                )
                require_success(
                    run(["kubectl", "apply", "-f", str(repo_root / MCP_CONFIG_PATH)]),
                    "apply MCP KoreOracle ConfigMap",
                )
                for backend in BACKEND_DEPLOYMENTS:
                    require_success(
                        run(
                            [
                                "kubectl",
                                "set",
                                "env",
                                f"deployment/{backend}",
                                "-n",
                                BACKEND_NAMESPACE,
                                f"Entra__TenantId={TENANT_ID}",
                                "Entra__Audience=40509499-c09d-481f-ba4b-8e514efcad0f",
                                "JwtValidation__SecretKey-",
                                "JwtValidation__Issuer-",
                                "JwtValidation__Audience-",
                            ]
                        ),
                        f"configure backend Entra validation ({backend})",
                    )
                    require_success(
                        run(
                            [
                                "kubectl",
                                "set",
                                "image",
                                f"deployment/{backend}",
                                f"{BACKEND_CONTAINER}={parameters['backendImage']}",
                                "-n",
                                BACKEND_NAMESPACE,
                            ]
                        ),
                        f"set backend image ({backend})",
                    )
                    rollout(backend, BACKEND_NAMESPACE)
                require_success(
                    run(
                        [
                            "kubectl",
                            "set",
                            "image",
                            f"deployment/{MCP_DEPLOYMENT}",
                            f"{MCP_CONTAINER}={parameters['mcpImage']}",
                            "-n",
                            MCP_NAMESPACE,
                        ]
                    ),
                    "set MCP image",
                )
                rollout(MCP_DEPLOYMENT, MCP_NAMESPACE)
                readiness = verify_mcp()
            except Exception as repair_error:
                try:
                    kubernetes_rollback = restore_resources(snapshots)
                except Exception as rollback_error:
                    kubernetes_rollback = [f"rollback-error:{rollback_error}"]
                try:
                    entra_rollback = rollback_entra(
                        original_roles, role_added, assignments_added
                    )
                except Exception as rollback_error:
                    entra_rollback = [f"rollback-error:{rollback_error}"]
                raise RunbookError(
                    f"Repair failed ({repair_error}); rollback results: "
                    f"kubernetes={kubernetes_rollback}, entra={entra_rollback}"
                ) from repair_error
        emit(
            "COMPLETED",
            correlation_id,
            "KoreOracle Entra and MCP repair completed",
            mode="EXECUTE",
            plan=plan,
            readiness=readiness,
        )
        return 0
    except Exception as error:
        emit("FAILED", correlation_id, str(error))
        return 10


if __name__ == "__main__":
    raise SystemExit(main())
