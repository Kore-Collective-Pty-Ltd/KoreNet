#!/usr/bin/env python3
"""GitHub App workflow dispatch helpers for governed runbooks."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

try:
    from Scripts.rb_globalpipelines_image_build_001 import (
        GITHUB_API_BASE,
        GITHUB_API_VERSION,
        GITHUB_REPOSITORY,
        RunbookError,
        create_github_app_jwt,
    )
except ModuleNotFoundError:
    from rb_globalpipelines_image_build_001 import (  # type: ignore[no-redef]
        GITHUB_API_BASE,
        GITHUB_API_VERSION,
        GITHUB_REPOSITORY,
        RunbookError,
        create_github_app_jwt,
    )


def _request(
    method: str,
    path: str,
    token: str,
    payload: dict[str, Any] | None = None,
    expected_statuses: tuple[int, ...] = (200,),
) -> Any:
    url = f"{GITHUB_API_BASE}{path}"
    body = None if payload is None else json.dumps(payload, separators=(",", ":")).encode()
    request = urllib.request.Request(url, data=body, method=method)
    request.add_header("Accept", "application/vnd.github+json")
    request.add_header("Authorization", f"Bearer {token}")
    request.add_header("User-Agent", "korenet-runbook-executor")
    request.add_header("X-GitHub-Api-Version", GITHUB_API_VERSION)
    if body is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            if response.status not in expected_statuses:
                raise RunbookError(f"GitHub API returned HTTP {response.status}", 12)
            data = response.read()
    except urllib.error.HTTPError as error:
        raise RunbookError(f"GitHub API returned HTTP {error.code}", 12) from error
    except urllib.error.URLError as error:
        raise RunbookError("GitHub API request failed", 12) from error
    if not data:
        return None
    try:
        return json.loads(data.decode())
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RunbookError("GitHub API returned malformed JSON", 12) from error


def installation_token() -> str:
    app_id = os.getenv("GITHUB_APP_ID", "").strip()
    installation_id = os.getenv("GITHUB_APP_INSTALLATION_ID", "").strip()
    private_key = os.getenv("GITHUB_APP_PRIVATE_KEY", "")
    if not app_id.isdigit() or not installation_id.isdigit() or not private_key.strip():
        raise RunbookError("GitHub App credentials are not configured", 11)
    response = _request(
        "POST",
        f"/app/installations/{installation_id}/access_tokens",
        create_github_app_jwt(app_id, private_key),
        {},
        (201,),
    )
    token = response.get("token") if isinstance(response, dict) else None
    if not isinstance(token, str) or len(token) < 20:
        raise RunbookError("GitHub installation-token response was malformed", 12)
    return token


def current_main(token: str) -> str:
    response = _request("GET", f"/repos/{GITHUB_REPOSITORY}/git/ref/heads/main", token)
    try:
        sha = response["object"]["sha"]
    except (KeyError, TypeError):
        raise RunbookError("GitHub main-ref response was malformed", 12) from None
    if not isinstance(sha, str) or len(sha) != 40:
        raise RunbookError("GitHub main-ref response contained an invalid commit", 12)
    return sha


def _find_run(token: str, workflow: str, run_name: str) -> dict[str, Any] | None:
    query = urllib.parse.urlencode({"branch": "main", "event": "workflow_dispatch", "per_page": 50})
    response = _request(
        "GET",
        f"/repos/{GITHUB_REPOSITORY}/actions/workflows/{workflow}/runs?{query}",
        token,
    )
    runs = response.get("workflow_runs") if isinstance(response, dict) else None
    if not isinstance(runs, list):
        raise RunbookError("GitHub workflow-runs response was malformed", 12)
    return next(
        (
            run
            for run in runs
            if isinstance(run, dict)
            and run.get("display_title") == run_name
            and run.get("event") == "workflow_dispatch"
        ),
        None,
    )


def dispatch_and_wait(
    token: str,
    workflow: str,
    run_name: str,
    inputs: dict[str, str],
    timeout_seconds: int,
) -> dict[str, Any]:
    run = _find_run(token, workflow, run_name)
    if run is None:
        _request(
            "POST",
            f"/repos/{GITHUB_REPOSITORY}/actions/workflows/{workflow}/dispatches",
            token,
            {"ref": "main", "inputs": inputs},
            (204,),
        )
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        run = _find_run(token, workflow, run_name)
        if run is not None and run.get("status") == "completed":
            if run.get("conclusion") != "success":
                raise RunbookError(
                    f"Deployment workflow completed with conclusion {run.get('conclusion')}",
                    13,
                )
            return run
        time.sleep(10)
    raise RunbookError("Timed out waiting for deployment workflow", 13)