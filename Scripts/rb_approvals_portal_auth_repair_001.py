#!/usr/bin/env python3
"""Atomic Entra callback and ingress repair for approvals.korenet.cloud."""

from __future__ import annotations

import json
import os
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-APPROVALS-PORTAL-AUTH-REPAIR-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
APP_ID = "806affba-91cf-427b-b5bd-2442e24b4961"
CALLBACK = "https://approvals.korenet.cloud/auth/callback"
NAMESPACE = "default"
INGRESS = "korenet-admin-portal"
HOST = "approvals.korenet.cloud"
PREVIOUS_BACKEND = ("korenet-admin-portal", 80)
TARGET_BACKEND = ("admin-portal", 8080)
GRAPH_ROOT = "https://graph.microsoft.com/v1.0"


class RunbookError(RuntimeError):
    """Fail-closed approvals auth repair error."""


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "approvals.portal.auth.repair",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "approvals-portal-auth-repair-runbook",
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


def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=120)


def load_parameters() -> dict[str, Any]:
    try:
        value = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS is not valid JSON") from error
    if not isinstance(value, dict):
        raise RunbookError("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return value


def validate_parameters(parameters: dict[str, Any]) -> None:
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or not intent:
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


def updated_web(application: dict[str, Any]) -> dict[str, Any]:
    web = application.get("web")
    if not isinstance(web, dict) or not isinstance(web.get("redirectUris"), list):
        raise RunbookError("Entra application web object is malformed")
    result = deepcopy(web)
    if CALLBACK not in result["redirectUris"]:
        result["redirectUris"] = [*result["redirectUris"], CALLBACK]
    return result


def patch_web(object_id: str, web: dict[str, Any], token: str) -> None:
    graph_json("PATCH", f"/applications/{object_id}", token, {"web": web})


def ingress_backend(document: dict[str, Any]) -> tuple[str, int, int, int]:
    rules = document.get("spec", {}).get("rules", [])
    rule_index = next(
        (i for i, rule in enumerate(rules) if rule.get("host") == HOST), -1
    )
    paths = (
        rules[rule_index].get("http", {}).get("paths", []) if rule_index >= 0 else []
    )
    path_index = next(
        (i for i, path in enumerate(paths) if path.get("path") == "/"), -1
    )
    if rule_index < 0 or path_index < 0:
        raise RunbookError("Approvals host root path is missing from the fixed ingress")
    service = paths[path_index].get("backend", {}).get("service", {})
    return (
        str(service.get("name", "")),
        int(service.get("port", {}).get("number", 0)),
        rule_index,
        path_index,
    )


def get_ingress() -> dict[str, Any]:
    result = run(["kubectl", "-n", NAMESPACE, "get", "ingress", INGRESS, "-o", "json"])
    if result.returncode != 0:
        raise RunbookError(
            f"Failed to read fixed ingress: {(result.stderr or result.stdout)[-1000:]}"
        )
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError("Fixed ingress returned malformed JSON") from error


def verify_target_endpoints() -> dict[str, Any]:
    result = run(
        [
            "kubectl",
            "-n",
            NAMESPACE,
            "get",
            "endpointslices.discovery.k8s.io",
            "-l",
            f"kubernetes.io/service-name={TARGET_BACKEND[0]}",
            "-o",
            "json",
        ]
    )
    if result.returncode != 0:
        raise RunbookError(
            f"Failed to read target EndpointSlices: {(result.stderr or result.stdout)[-1000:]}"
        )
    try:
        document = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError("Target EndpointSlices returned malformed JSON") from error
    ready_ports = sorted(
        int(port["port"])
        for item in document.get("items", [])
        for port in item.get("ports", [])
        if isinstance(port.get("port"), int)
    )
    if TARGET_BACKEND[1] not in ready_ports:
        raise RunbookError(
            f"Target admin-portal EndpointSlice does not expose port {TARGET_BACKEND[1]}"
        )
    ready_addresses = sorted(
        address
        for item in document.get("items", [])
        for endpoint in item.get("endpoints", [])
        if endpoint.get("conditions", {}).get("ready") is True
        for address in endpoint.get("addresses", [])
        if isinstance(address, str) and address
    )
    if not ready_addresses:
        raise RunbookError("Target admin-portal has no ready EndpointSlice addresses")
    return {
        "service": TARGET_BACKEND[0],
        "port": TARGET_BACKEND[1],
        "readyAddressCount": len(ready_addresses),
    }


def patch_ingress(current: tuple[str, int, int, int], target: tuple[str, int]) -> None:
    name, port, rule_index, path_index = current
    base = f"/spec/rules/{rule_index}/http/paths/{path_index}/backend/service"
    patch = json.dumps(
        [
            {"op": "test", "path": f"{base}/name", "value": name},
            {"op": "test", "path": f"{base}/port/number", "value": port},
            {"op": "replace", "path": f"{base}/name", "value": target[0]},
            {"op": "replace", "path": f"{base}/port/number", "value": target[1]},
        ]
    )
    result = run(
        [
            "kubectl",
            "-n",
            NAMESPACE,
            "patch",
            "ingress",
            INGRESS,
            "--type=json",
            "-p",
            patch,
        ]
    )
    if result.returncode != 0:
        raise RunbookError(
            f"Ingress patch failed: {(result.stderr or result.stdout)[-1000:]}"
        )


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def first_leg() -> tuple[int, str]:
    opener = urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(f"https://{HOST}/auth/login/m365", method="GET")
    try:
        opener.open(request, timeout=20)
    except urllib.error.HTTPError as error:
        location = error.headers.get("Location", "")
        return error.code, location
    raise RunbookError("M365 first leg did not redirect")


def verify_public() -> dict[str, Any]:
    status, location = first_leg()
    parsed = urllib.parse.urlparse(location)
    redirect_uri = urllib.parse.parse_qs(parsed.query).get("redirect_uri", [""])[0]
    if status not in {301, 302, 303, 307, 308}:
        raise RunbookError(f"M365 first leg returned HTTP {status}")
    if parsed.hostname != "login.microsoftonline.com" or redirect_uri != CALLBACK:
        raise RunbookError("M365 first leg did not emit the exact approvals callback")
    return {"status": status, "authority": parsed.hostname, "redirectUri": redirect_uri}


def repair(parameters: dict[str, Any]) -> int:
    validate_parameters(parameters)

    token = graph_token()
    application = get_application(token)
    original_web = deepcopy(application.get("web"))
    desired_web = updated_web(application)
    current = ingress_backend(get_ingress())
    if current[:2] not in {PREVIOUS_BACKEND, TARGET_BACKEND}:
        raise RunbookError(
            f"Refusing unexpected approvals backend {current[0]}:{current[1]}"
        )
    endpoint_evidence = verify_target_endpoints()
    callback_missing = CALLBACK not in original_web.get("redirectUris", [])
    backend_change = current[:2] == PREVIOUS_BACKEND

    if parameters.get("execute") is not True:
        emit(
            "LOW",
            "Approvals auth repair dry-run completed",
            mode="DRY_RUN",
            callbackMissing=callback_missing,
            backend=f"{current[0]}:{current[1]}",
            endpointEvidence=endpoint_evidence,
        )
        return 0

    graph_changed = False
    ingress_changed = False
    object_id = application.get("id")
    try:
        if callback_missing:
            if not isinstance(object_id, str) or not object_id:
                raise RunbookError("Entra application object ID is missing")
            patch_web(object_id, desired_web, token)
            graph_changed = True
        if backend_change:
            patch_ingress(current, TARGET_BACKEND)
            ingress_changed = True
        after_backend = ingress_backend(get_ingress())
        after_application = get_application(token)
        if after_backend[:2] != TARGET_BACKEND:
            raise RunbookError("Post-write ingress verification failed")
        after_web = after_application.get("web")
        after_redirect_uris = (
            after_web.get("redirectUris") if isinstance(after_web, dict) else None
        )
        if (
            not isinstance(after_redirect_uris, list)
            or CALLBACK not in after_redirect_uris
        ):
            raise RunbookError("Post-write callback verification failed")
        public = verify_public()
    except Exception as error:
        rollback_errors = []
        if ingress_changed:
            try:
                patch_ingress(ingress_backend(get_ingress()), PREVIOUS_BACKEND)
            except Exception as rollback_error:
                rollback_errors.append(str(rollback_error))
        if graph_changed and isinstance(object_id, str):
            try:
                patch_web(object_id, original_web, token)
            except Exception as rollback_error:
                rollback_errors.append(str(rollback_error))
        raise RunbookError(
            f"Approvals auth repair failed; rollback errors={rollback_errors}"
        ) from error

    emit(
        "LOW",
        "Approvals auth repair completed",
        mode="EXECUTE",
        callbackAdded=graph_changed,
        ingressChanged=ingress_changed,
        endpointEvidence=endpoint_evidence,
        verification=public,
    )
    return 0


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")
    return repair(load_parameters())


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("CRITICAL", "Approvals auth repair refused", error=str(error))
        raise SystemExit(2) from error
