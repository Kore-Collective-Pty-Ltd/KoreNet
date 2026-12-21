#!/usr/bin/env python3
"""Bootstrap fixed-scope Service Bus management authorization for the executor."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

RUNBOOK_ID = "RB-EXECUTOR-SERVICEBUS-AUTHORIZATION-BOOTSTRAP-001"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
SUBSCRIPTION_ID = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
BOOTSTRAP_CLIENT_ID = "ce73af7e-2cb0-4c3e-9fbe-13c72b9d3288"
EXECUTOR_PRINCIPAL_ID = "ae94bf14-03c8-40d9-ad82-8c3cbb2b310f"
ROLE_DEFINITION_ID = "090c5cfd-751d-490a-894a-3ce6f1109419"
ROLE_NAME = "Azure Service Bus Data Owner"
SCOPE = (
    f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/korenetprod/"
    "providers/Microsoft.ServiceBus/namespaces/korenet-servicebus-premium"
)
ASSIGNMENT_ID = str(
    uuid.uuid5(
        uuid.NAMESPACE_URL, f"{SCOPE}|{EXECUTOR_PRINCIPAL_ID}|{ROLE_DEFINITION_ID}"
    )
)
EXPECTED_REPOSITORY = "Kore-Collective-Pty-Ltd/KoreNet"
EXPECTED_ACTOR = "Bryankore"
EXPECTED_RUNNER_PATTERN = r"^FX-[0-9]+$"
EXPECTED_WORKFLOW_REF = (
    "Kore-Collective-Pty-Ltd/KoreNet/.github/workflows/"
    "executor-servicebus-authorization-bootstrap.yml@refs/heads/main"
)


class BootstrapError(RuntimeError):
    pass


def azure_cli() -> str:
    candidates = ("az.cmd", "az") if os.name == "nt" else ("az",)
    for candidate in candidates:
        executable = shutil.which(candidate)
        if executable:
            from executor_azure_auth import ensure_cli_signed_in

            ensure_cli_signed_in(executable)
            return executable
    raise BootstrapError("Azure CLI executable was not found")


def az_json(arguments: list[str]) -> Any:
    result = subprocess.run(
        [azure_cli(), *arguments, "--output", "json"],
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()[-1500:]
        raise BootstrapError(f"Azure operation failed: {detail}")
    return json.loads(result.stdout) if result.stdout.strip() else None


def current_source_sha() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        raise BootstrapError("Reviewed source commit could not be resolved")
    return result.stdout.strip()


def current_script_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def require_execution_gate(
    confirmation: str, source_sha: str, script_sha256: str
) -> None:
    if confirmation != EXPECTED_CONFIRMATION:
        raise BootstrapError("Exact operator confirmation phrase is required")
    if not re.fullmatch(r"[a-f0-9]{40}", source_sha):
        raise BootstrapError("Reviewed source SHA is invalid")
    if not re.fullmatch(r"[a-f0-9]{64}", script_sha256):
        raise BootstrapError("Reviewed script SHA-256 is invalid")
    if (
        os.getenv("GITHUB_ACTIONS") != "true"
        or os.getenv("GITHUB_REF") != "refs/heads/main"
        or os.getenv("GITHUB_REPOSITORY") != EXPECTED_REPOSITORY
        or os.getenv("GITHUB_ACTOR") != EXPECTED_ACTOR
        or not re.fullmatch(EXPECTED_RUNNER_PATTERN, os.getenv("RUNNER_NAME", ""))
        or os.getenv("GITHUB_WORKFLOW_REF") != EXPECTED_WORKFLOW_REF
    ):
        raise BootstrapError(
            "Execution is outside the approved GitHub workflow identity"
        )
    if os.getenv("GITHUB_SHA") != source_sha or current_source_sha() != source_sha:
        raise BootstrapError("Runtime source does not match the reviewed main commit")
    if current_script_sha256() != script_sha256:
        raise BootstrapError("Runtime script does not match the reviewed SHA-256")
    account = az_json(["account", "show"])
    if (
        account.get("tenantId") != TENANT_ID
        or account.get("id") != SUBSCRIPTION_ID
        or account.get("user", {}).get("type") != "servicePrincipal"
        or account.get("user", {}).get("name") != BOOTSTRAP_CLIENT_ID
    ):
        raise BootstrapError(
            "Azure workflow principal does not match the approved context"
        )


def require_pnr() -> dict[str, Any]:
    if os.getenv("PNR_PREFLIGHT_DISABLED", "").lower() == "true":
        raise BootstrapError(
            "PNR preflight cannot be disabled for authorization changes"
        )
    from pnr_preflight_check import check_pnr_preflight

    result = check_pnr_preflight()
    status = result.get("status") if isinstance(result.get("status"), dict) else {}
    if result.get("allowed") is not True or status.get("bootstrapExemption") is True:
        raise BootstrapError(
            f"PNR preflight rejected authorization: {result.get('reason')}"
        )
    return {
        "reason": result.get("reason"),
        "state": status.get("state", status.get("State")),
        "killSwitchArmed": status.get("killSwitchArmed", status.get("KillSwitchArmed")),
    }


def list_matching_assignments() -> list[dict[str, Any]]:
    assignments = az_json(
        [
            "role",
            "assignment",
            "list",
            "--assignee-object-id",
            EXECUTOR_PRINCIPAL_ID,
            "--scope",
            SCOPE,
            "--include-inherited",
        ]
    )
    return [
        assignment
        for assignment in assignments or []
        if assignment.get("principalId") == EXECUTOR_PRINCIPAL_ID
        and assignment.get("roleDefinitionId", "").lower().endswith(ROLE_DEFINITION_ID)
        and assignment.get("scope", "").lower() == SCOPE.lower()
    ]


def verify_fixed_targets() -> None:
    principal = az_json(["ad", "sp", "show", "--id", EXECUTOR_PRINCIPAL_ID])
    if (
        principal.get("id") != EXECUTOR_PRINCIPAL_ID
        or principal.get("servicePrincipalType") != "ManagedIdentity"
    ):
        raise BootstrapError(
            "Executor principal does not match the approved managed identity"
        )
    namespace = az_json(
        [
            "servicebus",
            "namespace",
            "show",
            "--ids",
            SCOPE,
        ]
    )
    if (
        namespace.get("id", "").lower() != SCOPE.lower()
        or namespace.get("status") != "Active"
    ):
        raise BootstrapError(
            "Service Bus namespace does not match the active fixed target"
        )
    role = az_json(["role", "definition", "list", "--name", ROLE_DEFINITION_ID])
    if len(role or []) != 1 or role[0].get("roleName") != ROLE_NAME:
        raise BootstrapError("Service Bus Data Owner role did not resolve uniquely")


def create_assignment() -> None:
    az_json(
        [
            "role",
            "assignment",
            "create",
            "--name",
            ASSIGNMENT_ID,
            "--assignee-object-id",
            EXECUTOR_PRINCIPAL_ID,
            "--assignee-principal-type",
            "ServicePrincipal",
            "--role",
            ROLE_DEFINITION_ID,
            "--scope",
            SCOPE,
        ]
    )


def delete_created_assignment() -> None:
    az_json(["role", "assignment", "delete", "--name", ASSIGNMENT_ID, "--scope", SCOPE])


def execute(
    dry_run: bool, confirmation: str = "", source_sha: str = "", script_sha256: str = ""
) -> dict[str, Any]:
    verify_fixed_targets()
    existing = list_matching_assignments()
    if len(existing) > 1:
        raise BootstrapError("Duplicate fixed-scope role assignments detected")
    plan = {
        "principalId": EXECUTOR_PRINCIPAL_ID,
        "role": ROLE_NAME,
        "roleDefinitionId": ROLE_DEFINITION_ID,
        "scope": SCOPE,
        "assignmentId": ASSIGNMENT_ID,
        "assignmentExists": len(existing) == 1,
        "broaderScopeGranted": False,
    }
    if dry_run:
        return {"status": "DRY_RUN_VALIDATED", "plan": plan}

    require_execution_gate(confirmation, source_sha, script_sha256)
    pnr = require_pnr()
    created = False
    try:
        if not existing:
            try:
                create_assignment()
                created = True
            except BootstrapError:
                committed = list_matching_assignments()
                if len(committed) != 1:
                    raise
                created = True
        verified = list_matching_assignments()
        if len(verified) != 1:
            raise BootstrapError("Fixed-scope role assignment verification failed")
        return {"status": "VERIFIED", "created": created, "pnr": pnr, "plan": plan}
    except Exception:
        if created:
            delete_created_assignment()
        raise


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--correlation-id", required=True)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--confirmation-phrase", default="")
    parser.add_argument("--source-sha", default="")
    parser.add_argument("--script-sha256", default="")
    args = parser.parse_args()
    try:
        result = execute(
            not args.execute,
            args.confirmation_phrase,
            args.source_sha,
            args.script_sha256,
        )
        print(
            json.dumps(
                {
                    "runbookId": RUNBOOK_ID,
                    "correlationId": args.correlation_id,
                    "timestampUtc": datetime.now(timezone.utc).isoformat(),
                    "movesMoney": False,
                    **result,
                },
                indent=2,
            )
        )
        return 0
    except Exception as error:
        print(
            json.dumps(
                {
                    "runbookId": RUNBOOK_ID,
                    "correlationId": args.correlation_id,
                    "timestampUtc": datetime.now(timezone.utc).isoformat(),
                    "status": "FAILED",
                    "reason": str(error),
                },
                indent=2,
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
