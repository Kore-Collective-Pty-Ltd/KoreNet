#!/usr/bin/env python3
"""Add the exact approved portal callbacks to the shared Entra application."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-PORTAL-AAD-CALLBACKS-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
APP_ID = "806affba-91cf-427b-b5bd-2442e24b4961"
REQUIRED_URIS = (
    "https://kcm1.korenet.cloud/auth/callback",
    "https://unify.korenet.cloud/auth/callback",
    "https://approvals.korenet.cloud/auth/callback",
    "https://control.korenet.cloud/auth/callback",
    "https://controlcenter.korenet.cloud/auth/callback",
    "https://onboarddashboard.korenet.cloud/auth/callback",
    "https://trading.korenet.cloud/auth/callback",
)
CRYPTO_URIS = (
    "https://cryptohost.korenet.cloud/auth/callback",
    "https://cryptohostservice.korenet.cloud/auth/callback",
)
GRAPH_ROOT = "https://graph.microsoft.com/v1.0"


class RunbookError(RuntimeError):
    """Fail-closed callback-repair error."""


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "portal.aad_callbacks",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "portal-aad-callbacks-runbook",
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "runbookId": RUNBOOK_ID,
                "severity": severity,
                "movesMoney": False,
                "setsCustomerVisible": True,
                "message": message,
                **data,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def load_parameters() -> dict[str, Any]:
    try:
        value = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is not valid JSON") from error
    if not isinstance(value, dict):
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return value


def validate_parameters(parameters: dict[str, Any]) -> None:
    if parameters.get("appId") != APP_ID:
        raise RunbookError("appId is outside the fixed allow-list")
    redirect_uris = parameters.get("redirectUris")
    if not isinstance(redirect_uris, list) or tuple(redirect_uris) not in (
        REQUIRED_URIS,
        CRYPTO_URIS,
    ):
        raise RunbookError("redirectUris must exactly match the approved callbacks")
    execution_intent = parameters.get("executionIntentObject")
    if not isinstance(execution_intent, dict) or not execution_intent:
        raise RunbookError("executionIntentObject must be a non-empty object")


def graph_token() -> str:
    try:
        from azure.identity import DefaultAzureCredential
    except ImportError as error:
        raise RunbookError("azure-identity is required") from error
    token = (
        DefaultAzureCredential().get_token("https://graph.microsoft.com/.default").token
    )
    if not token:
        raise RunbookError("Microsoft Graph token acquisition returned an empty token")
    return token


def graph_json(
    method: str, path: str, token: str, body: dict[str, Any] | None = None
) -> dict[str, Any]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(f"{GRAPH_ROOT}{path}", data=data, method=method)
    request.add_header("Authorization", f"Bearer {token}")
    request.add_header("Accept", "application/json")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = response.read()
            return {} if not payload else json.loads(payload.decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:1000]
        raise RunbookError(
            f"Microsoft Graph returned HTTP {error.code}: {detail}"
        ) from error
    except (urllib.error.URLError, json.JSONDecodeError) as error:
        raise RunbookError("Microsoft Graph request failed") from error


def get_application(token: str) -> dict[str, Any]:
    query = urllib.parse.quote(f"appId eq '{APP_ID}'", safe="'")
    result = graph_json(
        "GET", f"/applications?$filter={query}&$select=id,appId,web", token
    )
    applications = result.get("value")
    if not isinstance(applications, list) or len(applications) != 1:
        raise RunbookError("Expected exactly one Entra application for the fixed appId")
    application = applications[0]
    if not isinstance(application, dict) or application.get("appId") != APP_ID:
        raise RunbookError("Entra application lookup returned an unexpected object")
    return application


def redirects(application: dict[str, Any]) -> list[str]:
    web = application.get("web")
    values = web.get("redirectUris") if isinstance(web, dict) else None
    if not isinstance(values, list) or not all(
        isinstance(value, str) for value in values
    ):
        raise RunbookError("Entra application web.redirectUris is malformed")
    return values


def updated_web(
    application: dict[str, Any], required_uris: tuple[str, ...] = REQUIRED_URIS
) -> dict[str, Any]:
    web = application.get("web")
    if not isinstance(web, dict):
        raise RunbookError("Entra application web object is malformed")
    result = deepcopy(web)
    existing = redirects(application)
    result["redirectUris"] = [
        *existing,
        *(uri for uri in required_uris if uri not in existing),
    ]
    return result


def patch_web(object_id: str, web: dict[str, Any], token: str) -> None:
    graph_json("PATCH", f"/applications/{object_id}", token, {"web": web})


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")

    parameters = load_parameters()
    validate_parameters(parameters)
    required_uris = tuple(parameters["redirectUris"])
    token = graph_token()
    before = get_application(token)
    before_redirects = redirects(before)
    desired_web = updated_web(before, required_uris)
    missing = [uri for uri in required_uris if uri not in before_redirects]

    if parameters.get("execute") is not True:
        emit(
            "LOW",
            "Portal callback repair dry-run completed",
            mode="DRY_RUN",
            missing=missing,
        )
        return 0
    if not missing:
        emit(
            "LOW", "Portal callbacks already configured", mode="EXECUTE", changed=False
        )
        return 0

    object_id = before.get("id")
    if not isinstance(object_id, str) or not object_id:
        raise RunbookError("Entra application object ID is missing")
    original_web = deepcopy(before["web"])
    patch_web(object_id, desired_web, token)
    try:
        after = get_application(token)
        after_redirects = redirects(after)
        if any(uri not in after_redirects for uri in required_uris):
            raise RunbookError(
                "Post-write verification did not find all required callbacks"
            )
        if any(uri not in after_redirects for uri in before_redirects):
            raise RunbookError(
                "Post-write verification detected a removed existing callback"
            )
    except Exception as error:
        patch_web(object_id, original_web, token)
        raise RunbookError(
            "Callback repair failed; original web configuration restored"
        ) from error

    emit("LOW", "Portal callbacks added", mode="EXECUTE", changed=True, added=missing)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("CRITICAL", "Portal callback repair refused", error=str(error))
        raise SystemExit(2) from error
