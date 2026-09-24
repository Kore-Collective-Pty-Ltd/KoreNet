#!/usr/bin/env python3
"""Governed Terraform plan/apply for SA observer PostgreSQL infrastructure."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-SA-BANK-EDGE-POSTGRES-INFRA-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
MODULE_PATH = Path("Infrastructure/edge-nodes/terraform")
GUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-"
    r"[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
)
VNET_ID_RE = re.compile(
    r"^/subscriptions/[0-9a-fA-F-]{36}/resourceGroups/[^/]+/"
    r"providers/Microsoft\.Network/virtualNetworks/[^/]+$",
    re.I,
)
SERVER_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$")
PLACEHOLDER_RE = re.compile(
    r"placeholder|replace|changeme|example|pending|thisisatestvalue",
    re.I,
)
REQUIRED_VARIABLES = {
    "subscription_id",
    "tenant_id",
    "aks_vnet_id",
    "executor_vnet_id",
    "postgres_server_name",
    "postgres_admin_object_id",
    "postgres_admin_principal_name",
    "postgres_admin_principal_type",
    "runbook_executor_principal_id",
}
OPTIONAL_VARIABLES = {
    "resource_group_name",
    "aks_cluster_name",
    "postgres_private_dns_zone_name",
    "postgres_vnet_cidr",
    "postgres_subnet_cidr",
    "postgres_version",
    "postgres_sku_name",
    "postgres_storage_mb",
    "postgres_storage_tier",
    "high_availability_mode",
    "geo_redundant_backup_enabled",
    "log_analytics_workspace_id",
    "tags",
}
ALLOWED_RESOURCE_TYPES = {
    "azurerm_user_assigned_identity",
    "azurerm_federated_identity_credential",
    "azurerm_role_assignment",
    "azurerm_role_definition",
    "azurerm_virtual_network",
    "azurerm_subnet",
    "azurerm_virtual_network_peering",
    "azurerm_private_dns_zone",
    "azurerm_private_dns_zone_virtual_network_link",
    "azurerm_postgresql_flexible_server",
    "azurerm_postgresql_flexible_server_active_directory_administrator",
    "azurerm_postgresql_flexible_server_database",
    "azurerm_postgresql_flexible_server_configuration",
    "azurerm_monitor_diagnostic_setting",
}


class ValidationError(ValueError):
    pass


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "bank.edge.postgres.infrastructure",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "bankInstructionSent": False,
                "passwordAuthenticationEnabled": False,
                **extra,
            },
            indent=2,
        )
    )


def validate_parameters(params: object) -> tuple[dict[str, Any], bool]:
    if not isinstance(params, dict):
        raise ValidationError("parameters must be a JSON object")
    variables = params.get("terraformVariables")
    if not isinstance(variables, dict):
        raise ValidationError("terraformVariables must be a JSON object")
    keys = set(variables)
    missing = REQUIRED_VARIABLES - keys
    unknown = keys - REQUIRED_VARIABLES - OPTIONAL_VARIABLES
    if missing:
        raise ValidationError(f"terraformVariables missing {sorted(missing)}")
    if unknown:
        raise ValidationError(
            f"terraformVariables contain unsupported keys {sorted(unknown)}"
        )

    for key in (
        "subscription_id",
        "tenant_id",
        "postgres_admin_object_id",
        "runbook_executor_principal_id",
    ):
        value = variables.get(key)
        if not isinstance(value, str) or not GUID_RE.fullmatch(value):
            raise ValidationError(f"{key} must be a GUID")
    if not isinstance(variables.get("aks_vnet_id"), str) or not VNET_ID_RE.fullmatch(
        variables["aks_vnet_id"]
    ):
        raise ValidationError("aks_vnet_id must be a complete Azure VNet resource ID")
    if not isinstance(
        variables.get("executor_vnet_id"), str
    ) or not VNET_ID_RE.fullmatch(variables["executor_vnet_id"]):
        raise ValidationError(
            "executor_vnet_id must be a complete Azure VNet resource ID"
        )
    if not isinstance(
        variables.get("postgres_server_name"), str
    ) or not SERVER_RE.fullmatch(variables["postgres_server_name"]):
        raise ValidationError("postgres_server_name is invalid")
    admin_name = variables.get("postgres_admin_principal_name")
    if (
        not isinstance(admin_name, str)
        or not admin_name.strip()
        or PLACEHOLDER_RE.search(admin_name)
    ):
        raise ValidationError("postgres_admin_principal_name must be verified input")
    if variables.get("postgres_admin_principal_type") not in {
        "Group",
        "ServicePrincipal",
        "User",
    }:
        raise ValidationError("postgres_admin_principal_type is invalid")

    return variables, params.get("execute") is True


def run(
    args: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    timeout: int = 1800,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def validate_plan(plan: object) -> dict[str, int]:
    if not isinstance(plan, dict):
        raise ValidationError("Terraform plan JSON is not an object")
    changes = plan.get("resource_changes", [])
    if not isinstance(changes, list):
        raise ValidationError("Terraform resource_changes is not a list")

    summary = {"create": 0, "update": 0, "no-op": 0}
    for change in changes:
        if not isinstance(change, dict):
            raise ValidationError("Terraform resource change is malformed")
        resource_type = change.get("type")
        if resource_type not in ALLOWED_RESOURCE_TYPES:
            raise ValidationError(
                f"Terraform plan contains unapproved type {resource_type}"
            )
        actions = change.get("change", {}).get("actions", [])
        if not isinstance(actions, list) or not actions:
            raise ValidationError("Terraform plan contains malformed actions")
        if "delete" in actions:
            raise ValidationError(
                f"Terraform plan contains a delete/replace for {change.get('address')}"
            )
        if actions == ["create"]:
            summary["create"] += 1
        elif actions == ["update"]:
            summary["update"] += 1
        elif actions == ["no-op"]:
            summary["no-op"] += 1
        elif actions != ["read"]:
            raise ValidationError(
                f"Terraform plan contains unsupported actions {actions}"
            )
    return summary


def execute_terraform(
    repo_root: Path,
    variables: dict[str, Any],
    execute: bool,
) -> tuple[dict[str, int], dict[str, Any] | None]:
    terraform = shutil.which("terraform")
    if terraform is None:
        raise RuntimeError("terraform executable is not installed in runbook-executor")

    source = repo_root / MODULE_PATH
    if not source.is_dir():
        raise RuntimeError(f"Terraform module is absent: {MODULE_PATH}")

    with tempfile.TemporaryDirectory(
        prefix="sa-bank-edge-postgres-infra-"
    ) as temporary:
        workdir = Path(temporary) / "module"
        shutil.copytree(
            source, workdir, ignore=shutil.ignore_patterns(".terraform", "*.tfstate*")
        )
        variables_file = workdir / "runbook.auto.tfvars.json"
        variables_file.write_text(json.dumps(variables), encoding="utf-8")
        plan_file = workdir / "reviewed.tfplan"

        client_id = os.environ.get("AZURE_CLIENT_ID", "").strip()
        token_file = os.environ.get("AZURE_FEDERATED_TOKEN_FILE", "").strip()
        if not client_id or not GUID_RE.fullmatch(client_id):
            raise RuntimeError(
                "AKS Workload Identity AZURE_CLIENT_ID is not configured"
            )
        if not token_file or not Path(token_file).is_file():
            raise RuntimeError(
                "AKS Workload Identity AZURE_FEDERATED_TOKEN_FILE is not configured"
            )

        env = {
            **os.environ,
            "TF_IN_AUTOMATION": "true",
            "TF_INPUT": "false",
            "ARM_USE_AKS_WORKLOAD_IDENTITY": "true",
            "ARM_USE_AZUREAD": "true",
            "ARM_SUBSCRIPTION_ID": str(variables["subscription_id"]),
            "ARM_TENANT_ID": str(variables["tenant_id"]),
            "ARM_CLIENT_ID": client_id,
            "ARM_OIDC_TOKEN_FILE_PATH": token_file,
        }
        commands = [
            [terraform, "fmt", "-check", "-no-color"],
            [terraform, "init", "-input=false", "-no-color"],
            [terraform, "validate", "-no-color"],
            [
                terraform,
                "plan",
                "-input=false",
                "-lock-timeout=60s",
                "-out",
                str(plan_file),
                "-no-color",
            ],
        ]
        for command in commands:
            result = run(command, cwd=workdir, env=env)
            if result.returncode != 0:
                raise RuntimeError(
                    f"Terraform {command[1]} failed: "
                    f"{(result.stderr or result.stdout)[-3000:]}"
                )

        show = run(
            [terraform, "show", "-json", str(plan_file)],
            cwd=workdir,
            env=env,
        )
        if show.returncode != 0:
            raise RuntimeError(f"Terraform show failed: {show.stderr[-3000:]}")
        summary = validate_plan(json.loads(show.stdout))

        if not execute:
            return summary, None

        apply_result = run(
            [terraform, "apply", "-input=false", "-auto-approve", str(plan_file)],
            cwd=workdir,
            env=env,
        )
        if apply_result.returncode != 0:
            raise RuntimeError(
                f"Terraform apply failed: "
                f"{(apply_result.stderr or apply_result.stdout)[-3000:]}"
            )
        output_result = run(
            [terraform, "output", "-json"],
            cwd=workdir,
            env=env,
        )
        if output_result.returncode != 0:
            raise RuntimeError(
                f"Terraform output failed: {output_result.stderr[-3000:]}"
            )
        outputs = json.loads(output_result.stdout)
        selected = {
            key: outputs[key]["value"]
            for key in (
                "postgres_server",
                "observer_bindings",
                "postgres_bootstrap_parameters",
            )
            if key in outputs
            and isinstance(outputs[key], dict)
            and "value" in outputs[key]
        }
        return summary, selected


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
        variables, execute = validate_parameters(params)
    except (json.JSONDecodeError, ValidationError) as exc:
        emit("REJECTED", correlation_id, str(exc))
        return 4

    repo_root = Path(os.environ.get("REPO_ROOT", Path.cwd())).resolve()
    try:
        summary, outputs = execute_terraform(repo_root, variables, execute)
    except Exception as exc:
        emit(
            "FAILED",
            correlation_id,
            "Terraform PostgreSQL infrastructure operation failed",
            error=str(exc)[:3000],
        )
        return 5

    emit(
        "COMPLETED",
        correlation_id,
        (
            "Terraform PostgreSQL infrastructure plan validated"
            if not execute
            else "Terraform PostgreSQL infrastructure applied and outputs verified"
        ),
        mode="PLAN_ONLY" if not execute else "EXECUTE",
        planSummary=summary,
        outputs=outputs,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
