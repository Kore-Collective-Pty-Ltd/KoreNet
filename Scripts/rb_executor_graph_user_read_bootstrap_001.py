#!/usr/bin/env python3
"""Grant the runbook executor the fixed Microsoft Graph User.Read.All role."""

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
GRAPH_APP_ID = "00000003-0000-0000-c000-000000000000"
GRAPH_ROLE_VALUE = "User.Read.All"
GRAPH_ROLE_ID = "df021288-bdef-4463-88db-98f22de89214"
RUNBOOK_ID = "RB-EXECUTOR-GRAPH-USER-READ-BOOTSTRAP-001"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
EXPECTED_REPOSITORY = "Kore-Collective-Pty-Ltd/KoreNet"
EXPECTED_ACTOR = "Bryankore"
EXPECTED_RUNNER_PATTERN = r"^(Bryan(-[0-9]+)?|FX-[0-9]+)$"
EXPECTED_WORKFLOW_REF = (
    "Kore-Collective-Pty-Ltd/KoreNet/"
    ".github/workflows/executor-graph-user-read-bootstrap.yml@refs/heads/main"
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
        if role.get("id") == GRAPH_ROLE_ID
        and role.get("value") == GRAPH_ROLE_VALUE
        and role.get("isEnabled") is True
        and "Application" in role.get("allowedMemberTypes", [])
    ]
    if len(roles) != 1:
        raise BootstrapError("Approved Microsoft Graph role was not resolved uniquely")
    return graph_principal, roles[0]["id"]


def current_assignment(
    graph_principal: dict[str, Any], role_id: str
) -> dict[str, Any] | None:
    assignments = graph_collection(
        f"servicePrincipals/{EXECUTOR_SP_OBJECT_ID}/appRoleAssignments"
    )
    matching = [
        assignment
        for assignment in assignments
        if assignment.get("resourceId") == graph_principal["id"]
        and assignment.get("appRoleId") == role_id
    ]
    if len(matching) > 1:
        raise BootstrapError("Duplicate approved Graph role assignments detected")
    return matching[0] if matching else None


def remove_assignment(assignment_id: str) -> None:
    try:
        graph_json(
            "DELETE",
            f"servicePrincipals/{EXECUTOR_SP_OBJECT_ID}/appRoleAssignments/{assignment_id}",
        )
    except BootstrapError as error:
        if "(404)" not in str(error):
            raise


def wait_for_assignment(
    graph_principal: dict[str, Any], role_id: str, timeout_seconds: int = 120
) -> dict[str, Any] | None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        assignment = current_assignment(graph_principal, role_id)
        if assignment is not None:
            return assignment
        time.sleep(5)
    return current_assignment(graph_principal, role_id)


def reconcile_rollback(
    graph_principal: dict[str, Any],
    role_id: str,
    original_assignment: dict[str, Any] | None,
    created_assignment_id: str | None = None,
) -> list[str]:
    errors: list[str] = []
    if original_assignment is None and created_assignment_id:
        try:
            remove_assignment(created_assignment_id)
        except Exception as error:
            errors.append(f"direct assignment rollback failed: {error}")
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            live_assignment = current_assignment(graph_principal, role_id)
            if original_assignment is None and live_assignment is not None:
                remove_assignment(live_assignment["id"])
            elif original_assignment is None:
                break
        except Exception as error:
            errors = [f"rollback reconciliation failed: {error}"]
        time.sleep(5)
    try:
        final_assignment = current_assignment(graph_principal, role_id)
    except Exception as error:
        errors.append(f"final rollback verification failed: {error}")
        return errors
    if original_assignment is None and final_assignment is not None:
        errors.append("assignment remained after reconciliation window")
    elif final_assignment is None:
        errors = []
    return errors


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
    original_assignment = current_assignment(graph_principal, role_id)
    result: dict[str, Any] = {
        "correlationId": correlation_id,
        "runbookId": RUNBOOK_ID,
        "tenantId": TENANT_ID,
        "executorClientId": EXECUTOR_CLIENT_ID,
        "graphRole": GRAPH_ROLE_VALUE,
        "graphRoleId": GRAPH_ROLE_ID,
        "dryRun": dry_run,
        "roleAlreadyAssigned": original_assignment is not None,
        "sourceSha": source_sha or None,
        "scriptSha256": script_sha256 or None,
    }
    if dry_run:
        result["status"] = "DRY_RUN_VALIDATED"
        return result
    created_assignment_id = None
    try:
        pnr_check = None
        if original_assignment is None:
            pnr_check = require_pnr()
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
            created_assignment_id = str(assignment["id"])
        verified_assignment = wait_for_assignment(graph_principal, role_id)
        if verified_assignment is None:
            raise BootstrapError("Post-write authorization verification failed")
        result.update(
            {
                "status": "VERIFIED",
                "roleAssigned": True,
                "roleAssignmentId": verified_assignment.get("id"),
                "pnrCheck": pnr_check,
            }
        )
        return result
    except Exception as error:
        rollback_errors = reconcile_rollback(
            graph_principal, role_id, original_assignment, created_assignment_id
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
                    "runbookId": RUNBOOK_ID,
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
