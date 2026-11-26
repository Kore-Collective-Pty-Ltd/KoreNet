#!/usr/bin/env python3
# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Provision dedicated Graph Workload Identity for KoreOracle repair execution."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

RUNBOOK_ID = "RB-RUNBOOK-EXECUTOR-GRAPH-IDENTITY-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
RESOURCE_GROUP = "korenetprod"
AKS_CLUSTER = "akskoreneet"
IDENTITY_NAME = "uami-runbook-executor-graph-korenet-prod"
FIC_NAME = "aks-runbook-executor-koreoracle-graph"
FIC_SUBJECT = "system:serviceaccount:korenet-copilot:mcp-runbook-executor-sa"
NAMESPACE = "korenet-copilot"
DEPLOYMENT = "mcp-runbook-executor"
CONTAINER = "mcp-runbook-executor"
ENV_NAME = "KOREORACLE_GRAPH_CLIENT_ID"
GRAPH_APP_ID = "00000003-0000-0000-c000-000000000000"
GRAPH_ROLES = {
    "Application.ReadWrite.All": "1bfefb4e-e0b5-418b-a88f-73c46d2cc8e9",
    "AppRoleAssignment.ReadWrite.All": "06b708a9-e830-4db3-a914-8e69da51d44f",
}


class RunbookError(RuntimeError):
    pass


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "runbook.executor.graph.identity",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                **extra,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def executable(name: str) -> str:
    candidates = (f"{name}.cmd", name) if os.name == "nt" else (name,)
    for candidate in candidates:
        path = shutil.which(candidate)
        if path:
            return path
    raise RunbookError(f"Required executable is unavailable: {name}")


def run(command: list[str], timeout: int = 180) -> subprocess.CompletedProcess[str]:
    binary = executable(command[0])
    if command[0] == "az":
        from executor_azure_auth import ensure_cli_signed_in

        ensure_cli_signed_in(binary)
    return subprocess.run(
        [binary, *command[1:]],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def require(result: subprocess.CompletedProcess[str], operation: str) -> str:
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()[-1500:]
        raise RunbookError(f"{operation} failed: {detail}")
    return result.stdout


def az_json(arguments: list[str], allow_not_found: bool = False) -> Any:
    result = run(["az", *arguments, "-o", "json"])
    if (
        allow_not_found
        and result.returncode != 0
        and "not found" in (result.stderr or result.stdout).lower()
    ):
        return None
    output = require(result, f"az {' '.join(arguments[:3])}")
    return json.loads(output) if output.strip() else None


def graph_token() -> str:
    from executor_azure_auth import workload_identity_graph_token

    workload_token = workload_identity_graph_token()
    if workload_token:
        return workload_token
    result = run(
        [
            "az",
            "account",
            "get-access-token",
            "--resource-type",
            "ms-graph",
            "--query",
            "accessToken",
            "-o",
            "tsv",
        ]
    )
    token = require(result, "Microsoft Graph token acquisition").strip()
    if not token:
        raise RunbookError("Microsoft Graph token was empty")
    return token


def graph_json(method: str, path: str, body: object | None = None) -> Any:
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        f"https://graph.microsoft.com/v1.0/{path.lstrip('/')}", data=data, method=method
    )
    request.add_header("Authorization", f"Bearer {graph_token()}")
    request.add_header("Accept", "application/json")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = response.read()
    except urllib.error.HTTPError as error:
        raise RunbookError(
            f"Graph {method} {path} returned HTTP {error.code}"
        ) from error
    except urllib.error.URLError as error:
        raise RunbookError(f"Graph {method} {path} is unreachable") from error
    return json.loads(payload) if payload else None


def require_pnr() -> None:
    base = os.environ.get("PNR_PREFLIGHT_URL")
    token = os.environ.get("PNR_PREFLIGHT_TOKEN")
    if not base or not token:
        raise RunbookError("PNR preflight configuration is required")
    request = urllib.request.Request(f"{base.rstrip('/')}/api/v1/pnr/go-live/status")
    request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            status = json.loads(response.read())
    except Exception as error:
        raise RunbookError("PNR preflight is unreachable") from error
    state = status.get("state", status.get("State"))
    kill_switch = status.get("killSwitchArmed", status.get("KillSwitchArmed"))
    if state not in ("Armed", 1) or kill_switch is not False:
        raise RunbookError("PNR preflight rejected Graph identity mutation")


def identity() -> dict[str, Any] | None:
    result = run(
        [
            "az",
            "identity",
            "show",
            "-g",
            RESOURCE_GROUP,
            "-n",
            IDENTITY_NAME,
            "-o",
            "json",
        ]
    )
    if result.returncode != 0:
        return None
    return json.loads(result.stdout)


def fic() -> dict[str, Any] | None:
    result = run(
        [
            "az",
            "identity",
            "federated-credential",
            "show",
            "-g",
            RESOURCE_GROUP,
            "--identity-name",
            IDENTITY_NAME,
            "-n",
            FIC_NAME,
            "-o",
            "json",
        ]
    )
    if result.returncode != 0:
        return None
    return json.loads(result.stdout)


def assignments(principal_id: str) -> list[dict[str, Any]]:
    response = graph_json("GET", f"servicePrincipals/{principal_id}/appRoleAssignments")
    return response.get("value", []) if isinstance(response, dict) else []


def deployment_env() -> str | None:
    deployment = json.loads(
        require(
            run(
                [
                    "kubectl",
                    "-n",
                    NAMESPACE,
                    "get",
                    "deployment",
                    DEPLOYMENT,
                    "-o",
                    "json",
                ]
            ),
            "read executor deployment",
        )
    )
    containers = deployment["spec"]["template"]["spec"]["containers"]
    container = next(item for item in containers if item["name"] == CONTAINER)
    item = next(
        (item for item in container.get("env", []) if item["name"] == ENV_NAME), None
    )
    return item.get("value") if item else None


def verify(
    identity_record: dict[str, Any], issuer: str, graph_sp_id: str
) -> dict[str, Any]:
    client_id = identity_record.get("clientId")
    principal_id = identity_record.get("principalId")
    if not client_id or not principal_id:
        raise RunbookError("Managed identity identifiers are missing")
    credential = fic()
    if not credential:
        raise RunbookError("Federated credential is missing")
    if (
        credential.get("issuer") != issuer
        or credential.get("subject") != FIC_SUBJECT
        or credential.get("audiences") != ["api://AzureADTokenExchange"]
    ):
        raise RunbookError("Federated credential does not match the fixed contract")
    current = assignments(principal_id)
    for value, role_id in GRAPH_ROLES.items():
        if not any(
            item.get("resourceId") == graph_sp_id and item.get("appRoleId") == role_id
            for item in current
        ):
            raise RunbookError(f"Microsoft Graph role assignment missing: {value}")
    if deployment_env() != client_id:
        raise RunbookError(
            "Executor deployment is not wired to the dedicated Graph identity"
        )
    return {
        "clientId": client_id,
        "principalId": principal_id,
        "roles": sorted(GRAPH_ROLES),
    }


def execute(correlation_id: str, apply: bool) -> dict[str, Any]:
    issuer = az_json(["aks", "show", "-g", RESOURCE_GROUP, "-n", AKS_CLUSTER])[
        "oidcIssuerProfile"
    ]["issuerUrl"]
    graph_sp = az_json(["ad", "sp", "show", "--id", GRAPH_APP_ID])
    existing_identity = identity()
    plan = {
        "identityName": IDENTITY_NAME,
        "federatedSubject": FIC_SUBJECT,
        "graphRoles": sorted(GRAPH_ROLES),
        "executorDeployment": f"{NAMESPACE}/{DEPLOYMENT}",
    }
    if not apply:
        return {
            "status": "DRY_RUN_VALIDATED",
            "plan": plan,
            "existing": existing_identity is not None,
        }

    require_pnr()
    created_identity = False
    created_fic = False
    added_assignments: list[str] = []
    previous_env = deployment_env()
    try:
        identity_record = existing_identity
        if identity_record is None:
            identity_record = az_json(
                [
                    "identity",
                    "create",
                    "-g",
                    RESOURCE_GROUP,
                    "-n",
                    IDENTITY_NAME,
                    "--location",
                    "southafricanorth",
                    "--tags",
                    "korenet-purpose=koreoracle-graph",
                    "korenet-managed-by=governed-runbook",
                ]
            )
            created_identity = True
        if fic() is None:
            require(
                run(
                    [
                        "az",
                        "identity",
                        "federated-credential",
                        "create",
                        "-g",
                        RESOURCE_GROUP,
                        "--identity-name",
                        IDENTITY_NAME,
                        "-n",
                        FIC_NAME,
                        "--issuer",
                        issuer,
                        "--subject",
                        FIC_SUBJECT,
                        "--audiences",
                        "api://AzureADTokenExchange",
                    ]
                ),
                "create federated credential",
            )
            created_fic = True
        principal_id = identity_record["principalId"]
        current = assignments(principal_id)
        for value, role_id in GRAPH_ROLES.items():
            if any(
                item.get("resourceId") == graph_sp["id"]
                and item.get("appRoleId") == role_id
                for item in current
            ):
                continue
            response = graph_json(
                "POST",
                f"servicePrincipals/{principal_id}/appRoleAssignments",
                {
                    "principalId": principal_id,
                    "resourceId": graph_sp["id"],
                    "appRoleId": role_id,
                },
            )
            if not response or not response.get("id"):
                raise RunbookError(f"Graph role assignment returned no ID: {value}")
            added_assignments.append(response["id"])
        require(
            run(
                [
                    "kubectl",
                    "-n",
                    NAMESPACE,
                    "set",
                    "env",
                    f"deployment/{DEPLOYMENT}",
                    f"{ENV_NAME}={identity_record['clientId']}",
                ]
            ),
            "wire dedicated Graph identity",
        )
        require(
            run(
                [
                    "kubectl",
                    "-n",
                    NAMESPACE,
                    "rollout",
                    "status",
                    f"deployment/{DEPLOYMENT}",
                    "--timeout=300s",
                ],
                330,
            ),
            "executor rollout",
        )
        evidence = verify(identity_record, issuer, graph_sp["id"])
        return {"status": "COMPLETED_LOCAL", "plan": plan, "evidence": evidence}
    except Exception as error:
        if previous_env:
            run(
                [
                    "kubectl",
                    "-n",
                    NAMESPACE,
                    "set",
                    "env",
                    f"deployment/{DEPLOYMENT}",
                    f"{ENV_NAME}={previous_env}",
                ]
            )
        else:
            run(
                [
                    "kubectl",
                    "-n",
                    NAMESPACE,
                    "set",
                    "env",
                    f"deployment/{DEPLOYMENT}",
                    f"{ENV_NAME}-",
                ]
            )
        for assignment_id in reversed(added_assignments):
            try:
                graph_json(
                    "DELETE",
                    f"servicePrincipals/{identity_record['principalId']}/appRoleAssignments/{assignment_id}",
                )
            except Exception:
                pass
        if created_fic and not created_identity:
            run(
                [
                    "az",
                    "identity",
                    "federated-credential",
                    "delete",
                    "-g",
                    RESOURCE_GROUP,
                    "--identity-name",
                    IDENTITY_NAME,
                    "-n",
                    FIC_NAME,
                    "--yes",
                ]
            )
        if created_identity:
            run(["az", "identity", "delete", "-g", RESOURCE_GROUP, "-n", IDENTITY_NAME])
        raise RunbookError(
            f"Graph identity repair failed and rollback was attempted: {error}"
        ) from error


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--correlation-id", required=True)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--confirmation-phrase", default="")
    args = parser.parse_args()
    try:
        uuid.UUID(args.correlation_id)
        if args.execute and args.confirmation_phrase != CONFIRMATION:
            raise RunbookError("Exact confirmation phrase is required")
        result = execute(args.correlation_id, args.execute)
        status = result.pop("status")
        emit(status, args.correlation_id, "Graph identity runbook completed", **result)
        return 0
    except Exception as error:
        emit("FAILED", args.correlation_id, str(error))
        return 10


if __name__ == "__main__":
    raise SystemExit(main())
