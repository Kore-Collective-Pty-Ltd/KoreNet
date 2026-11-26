#!/usr/bin/env python3
"""Bootstrap least-privilege Graph authorization for the runbook executor."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
BOOTSTRAP_CLIENT_ID = "ce73af7e-2cb0-4c3e-9fbe-13c72b9d3288"
EXECUTOR_CLIENT_ID = "dce02050-1b3a-4ae8-a38c-ede7a9c3a33d"
EXECUTOR_SP_OBJECT_ID = "ae94bf14-03c8-40d9-ad82-8c3cbb2b310f"
PORTAL_APP_ID = "806affba-91cf-427b-b5bd-2442e24b4961"
PORTAL_APP_OBJECT_ID = "96d81e5d-0a57-4d1a-8c57-5e52ae092b04"
GRAPH_APP_ID = "00000003-0000-0000-c000-000000000000"
GRAPH_ROLE_VALUE = "Application.ReadWrite.OwnedBy"
ALLOWED_COEXISTING_GRAPH_ROLES = frozenset({"User.Read.All"})
EXPECTED_CONFIRMATION = (
    "CONFIRM RUNBOOK EXECUTION: RB-EXECUTOR-GRAPH-AUTHORIZATION-BOOTSTRAP-001"
)
EXPECTED_REPOSITORY = "Kore-Collective-Pty-Ltd/KoreNet"
EXPECTED_ACTOR = "Bryankore"
EXPECTED_RUNNER_PATTERN = r"^(Bryan-4|FX-[0-9]+)$"
EXPECTED_WORKFLOW_REF = (
    "Kore-Collective-Pty-Ltd/KoreNet/"
    ".github/workflows/executor-graph-authorization-bootstrap.yml@refs/heads/main"
)


class BootstrapError(RuntimeError):
    """Raised when the approved authorization contract cannot be proven."""


_GRAPH_TOKEN: str | None = None


def azure_cli() -> str:
    candidates = ("az.cmd", "az") if os.name == "nt" else ("az",)
    for candidate in candidates:
        executable = shutil.which(candidate)
        if executable:
            from executor_azure_auth import ensure_cli_signed_in

            ensure_cli_signed_in(executable)
            return executable
    raise BootstrapError("Azure CLI executable was not found")


def graph_token() -> str:
    global _GRAPH_TOKEN
    if _GRAPH_TOKEN:
        return _GRAPH_TOKEN
    from executor_azure_auth import workload_identity_graph_token

    workload_token = workload_identity_graph_token()
    if workload_token:
        _GRAPH_TOKEN = workload_token
        return _GRAPH_TOKEN
    result = subprocess.run(
        [
            azure_cli(),
            "account",
            "get-access-token",
            "--resource-type",
            "ms-graph",
            "--query",
            "accessToken",
            "-o",
            "tsv",
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0 or not result.stdout.strip():
        raise BootstrapError("Microsoft Graph access token is unavailable")
    _GRAPH_TOKEN = result.stdout.strip()
    return _GRAPH_TOKEN


def graph_json(method: str, path_or_url: str, body: object | None = None) -> Any:
    url = (
        path_or_url
        if path_or_url.startswith("https://")
        else f"https://graph.microsoft.com/v1.0/{path_or_url.lstrip('/')}"
    )
    parsed_url = urllib.parse.urlparse(url)
    if parsed_url.scheme != "https" or parsed_url.hostname != "graph.microsoft.com":
        raise BootstrapError("Graph request URL is outside the approved host")
    payload = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(url, data=payload, method=method)
    request.add_header("Authorization", f"Bearer {graph_token()}")
    request.add_header("Accept", "application/json")
    if payload is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=180) as response:  # noqa: S310
            content = response.read().decode("utf-8")
            return json.loads(content) if content else None
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise BootstrapError(
            f"Graph {method} {path_or_url} failed ({error.code}): {detail}"
        ) from error
    except urllib.error.URLError as error:
        raise BootstrapError(f"Graph {method} {path_or_url} failed: {error}") from error


def graph_collection(path: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    next_path: str | None = path
    while next_path:
        page = graph_json("GET", next_path)
        if not isinstance(page, dict) or not isinstance(page.get("value"), list):
            raise BootstrapError(f"Graph collection response was malformed: {path}")
        items.extend(page["value"])
        next_link = page.get("@odata.nextLink")
        if next_link is not None and not isinstance(next_link, str):
            raise BootstrapError(f"Graph collection nextLink was malformed: {path}")
        next_path = next_link
    return items


def azure_account() -> dict[str, Any]:
    result = subprocess.run(
        [azure_cli(), "account", "show", "-o", "json"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        raise BootstrapError("Azure account context is unavailable")
    return json.loads(result.stdout)


def current_source_sha() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode != 0:
        raise BootstrapError("Reviewed source commit could not be resolved")
    return result.stdout.strip()


def current_script_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def require_execution_gate(
    confirmation_phrase: str, source_sha: str, script_sha256: str
) -> None:
    if confirmation_phrase != EXPECTED_CONFIRMATION:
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
    account = azure_account()
    if (
        account.get("tenantId") != TENANT_ID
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
        "httpStatus": result.get("httpStatus"),
        "state": status.get("state", status.get("State")),
        "killSwitchArmed": status.get("killSwitchArmed", status.get("KillSwitchArmed")),
    }


def require_exact_targets() -> tuple[dict[str, Any], str]:
    executor = graph_json(
        "GET",
        f"servicePrincipals/{EXECUTOR_SP_OBJECT_ID}"
        "?$select=id,appId,servicePrincipalType",
    )
    if (
        executor.get("id") != EXECUTOR_SP_OBJECT_ID
        or executor.get("appId") != EXECUTOR_CLIENT_ID
        or executor.get("servicePrincipalType") != "ManagedIdentity"
    ):
        raise BootstrapError("Executor principal does not match the approved identity")

    portal = graph_json("GET", f"applications/{PORTAL_APP_OBJECT_ID}?$select=id,appId")
    if portal.get("id") != PORTAL_APP_OBJECT_ID or portal.get("appId") != PORTAL_APP_ID:
        raise BootstrapError(
            "Portal application does not match the approved application"
        )

    graph_principal = graph_json(
        "GET",
        f"servicePrincipals(appId='{GRAPH_APP_ID}')?$select=id,appId,appRoles",
    )
    if graph_principal.get("appId") != GRAPH_APP_ID:
        raise BootstrapError(
            "Microsoft Graph principal did not match the approved app ID"
        )
    roles = [
        role
        for role in graph_principal.get("appRoles", [])
        if role.get("value") == GRAPH_ROLE_VALUE
        and role.get("isEnabled") is True
        and "Application" in role.get("allowedMemberTypes", [])
    ]
    if len(roles) != 1:
        raise BootstrapError("Approved Microsoft Graph role was not resolved uniquely")
    return graph_principal, roles[0]["id"]


def current_state(
    graph_principal: dict[str, Any], role_id: str
) -> tuple[dict[str, Any] | None, bool]:
    assignments = graph_collection(
        f"servicePrincipals/{EXECUTOR_SP_OBJECT_ID}/appRoleAssignments"
    )
    role_values = {
        role.get("id"): role.get("value")
        for role in graph_principal.get("appRoles", [])
    }
    unexpected_graph_roles = {
        role_values.get(assignment.get("appRoleId"))
        for assignment in assignments
        if assignment.get("resourceId") == graph_principal["id"]
        and assignment.get("appRoleId") != role_id
        and role_values.get(assignment.get("appRoleId"))
        not in ALLOWED_COEXISTING_GRAPH_ROLES
    }
    if unexpected_graph_roles:
        raise BootstrapError(
            "Executor has Graph authority outside the approved role: "
            f"{','.join(sorted(str(value) for value in unexpected_graph_roles))}"
        )
    matching_assignments = [
        assignment
        for assignment in assignments
        if assignment.get("resourceId") == graph_principal["id"]
        and assignment.get("appRoleId") == role_id
    ]
    if len(matching_assignments) > 1:
        raise BootstrapError("Duplicate approved Graph role assignments detected")

    owners = graph_collection(f"applications/{PORTAL_APP_OBJECT_ID}/owners?$select=id")
    is_owner = any(owner.get("id") == EXECUTOR_SP_OBJECT_ID for owner in owners)
    owned_applications = graph_collection(
        f"servicePrincipals/{EXECUTOR_SP_OBJECT_ID}/ownedObjects/"
        "microsoft.graph.application?$select=id,appId"
    )
    if any(item.get("id") != PORTAL_APP_OBJECT_ID for item in owned_applications):
        raise BootstrapError("Executor owns an application outside the approved scope")
    return (matching_assignments[0] if matching_assignments else None), is_owner


def remove_assignment(assignment_id: str) -> None:
    try:
        graph_json(
            "DELETE",
            f"servicePrincipals/{EXECUTOR_SP_OBJECT_ID}/appRoleAssignments/{assignment_id}",
        )
    except BootstrapError as error:
        if "(404)" not in str(error):
            raise


def remove_owner() -> None:
    try:
        graph_json(
            "DELETE",
            f"applications/{PORTAL_APP_OBJECT_ID}/owners/{EXECUTOR_SP_OBJECT_ID}/$ref",
        )
    except BootstrapError as error:
        if "(404)" not in str(error):
            raise


def reconcile_rollback(
    graph_principal: dict[str, Any],
    role_id: str,
    original_assignment: dict[str, Any] | None,
    original_owner: bool,
    created_assignment_id: str | None = None,
) -> list[str]:
    errors: list[str] = []
    if not original_owner:
        try:
            remove_owner()
        except Exception as error:
            errors.append(f"owner rollback failed: {error}")
    if original_assignment is None and created_assignment_id is not None:
        try:
            remove_assignment(created_assignment_id)
        except Exception as error:
            errors.append(f"assignment rollback failed: {error}")

    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            live_assignment, live_owner = current_state(graph_principal, role_id)
            if not original_owner and live_owner:
                remove_owner()
            if original_assignment is None and live_assignment is not None:
                remove_assignment(live_assignment["id"])
        except Exception as error:
            errors.append(f"rollback reconciliation read failed: {error}")
        time.sleep(5)

    try:
        final_assignment, final_owner = current_state(graph_principal, role_id)
    except Exception as error:
        errors.append(f"final rollback verification failed: {error}")
        return errors
    if original_assignment is None and final_assignment is not None:
        errors.append("assignment remained after reconciliation window")
    if not original_owner and final_owner:
        errors.append("owner remained after reconciliation window")
    return errors


def wait_for_authorization(
    graph_principal: dict[str, Any], role_id: str
) -> tuple[dict[str, Any], bool]:
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        assignment, is_owner = current_state(graph_principal, role_id)
        if assignment is not None and is_owner:
            return assignment, is_owner
        time.sleep(5)
    raise BootstrapError("Post-write authorization verification failed")


def execute(
    correlation_id: str,
    dry_run: bool,
    confirmation_phrase: str = "",
    source_sha: str = "",
    script_sha256: str = "",
) -> dict[str, Any]:
    if not dry_run:
        require_execution_gate(confirmation_phrase, source_sha, script_sha256)
    graph_principal, role_id = require_exact_targets()
    original_assignment, original_owner = current_state(graph_principal, role_id)
    result: dict[str, Any] = {
        "correlationId": correlation_id,
        "runbookId": "RB-EXECUTOR-GRAPH-AUTHORIZATION-BOOTSTRAP-001",
        "tenantId": TENANT_ID,
        "executorClientId": EXECUTOR_CLIENT_ID,
        "portalAppId": PORTAL_APP_ID,
        "graphRole": GRAPH_ROLE_VALUE,
        "dryRun": dry_run,
        "roleAlreadyAssigned": original_assignment is not None,
        "ownerAlreadyAssigned": original_owner,
        "sourceSha": source_sha or None,
        "scriptSha256": script_sha256 or None,
    }
    if dry_run:
        result["status"] = "DRY_RUN_VALIDATED"
        return result

    pnr_checks: list[dict[str, Any]] = []
    created_assignment_id: str | None = None
    try:
        if original_assignment is None:
            pnr_checks.append(require_pnr())
            assignment = graph_json(
                "POST",
                f"servicePrincipals/{EXECUTOR_SP_OBJECT_ID}/appRoleAssignments",
                {
                    "principalId": EXECUTOR_SP_OBJECT_ID,
                    "resourceId": graph_principal["id"],
                    "appRoleId": role_id,
                },
            )
            if not assignment or not assignment.get("id"):
                raise BootstrapError("Graph role assignment returned no identifier")
            created_assignment_id = assignment["id"]

        if not original_owner:
            pnr_checks.append(require_pnr())
            graph_json(
                "POST",
                f"applications/{PORTAL_APP_OBJECT_ID}/owners/$ref",
                {
                    "@odata.id": "https://graph.microsoft.com/v1.0/directoryObjects/"
                    f"{EXECUTOR_SP_OBJECT_ID}"
                },
            )

        verified_assignment, verified_owner = wait_for_authorization(
            graph_principal, role_id
        )
        result.update(
            {
                "status": "VERIFIED",
                "roleAssigned": True,
                "ownerAssigned": True,
                "roleAssignmentId": verified_assignment.get("id"),
                "pnrChecks": pnr_checks,
            }
        )
        return result
    except Exception as error:
        rollback_errors = reconcile_rollback(
            graph_principal,
            role_id,
            original_assignment,
            original_owner,
            created_assignment_id,
        )
        if rollback_errors:
            raise BootstrapError(
                f"{error}; rollback failures: {'; '.join(rollback_errors)}"
            ) from error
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
        print(
            json.dumps(
                execute(
                    args.correlation_id,
                    not args.execute,
                    args.confirmation_phrase,
                    args.source_sha,
                    args.script_sha256,
                ),
                separators=(",", ":"),
            )
        )
        return 0
    except Exception as error:
        print(
            json.dumps(
                {
                    "correlationId": args.correlation_id,
                    "runbookId": "RB-EXECUTOR-GRAPH-AUTHORIZATION-BOOTSTRAP-001",
                    "status": "FAILED",
                    "error": str(error),
                },
                separators=(",", ":"),
            ),
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
