#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-KORETRADEX-OPERATIONAL-ROLLOUT-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "default"
BACKEND_DEPLOYMENT = "koretradex-platform"
BACKEND_CONTAINER = "koretradex-platform"
FRONTEND_DEPLOYMENT = "kcm1-trading-frontend"
FRONTEND_CONTAINER = "web"
SERVICE_ACCOUNT = "koretradex-platform"
INGRESS = "korenet-trading"
HOST = "trading.korenet.cloud"
CALLBACK = f"https://{HOST}/auth/callback"
FRONTEND_IMAGE_PATTERN = re.compile(
    r"^korenetsacr\.azurecr\.io/kcm1-trading-frontend@sha256:[a-f0-9]{64}$"
)
BACKEND_IMAGE_PATTERN = re.compile(
    r"^korenetsacr\.azurecr\.io/koretradex-platform@sha256:[a-f0-9]{64}$"
)
CLIENT_ID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


class RunbookError(RuntimeError):
    pass


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "koretradex.operational.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "koretradex-operational-rollout-runbook",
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
    if not FRONTEND_IMAGE_PATTERN.fullmatch(str(parameters.get("frontendImage") or "")):
        raise RunbookError(
            "frontendImage must use the fixed ACR repository at an immutable digest"
        )
    if not BACKEND_IMAGE_PATTERN.fullmatch(str(parameters.get("backendImage") or "")):
        raise RunbookError(
            "backendImage must use the fixed ACR repository at an immutable digest"
        )
    if not CLIENT_ID_PATTERN.fullmatch(str(parameters.get("identityClientId") or "")):
        raise RunbookError(
            "identityClientId must be the provisioned KoreTradeX UAMI client ID"
        )
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or not intent:
        raise RunbookError("executionIntentObject must be a non-empty object")


def run(
    args: list[str], *, input_text: str | None = None
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        args,
        input=input_text,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    if result.returncode != 0:
        raise RunbookError(
            f"command failed ({' '.join(args)}): {(result.stderr or result.stdout)[-2000:]}"
        )
    return result


def kubectl_json(kind: str, name: str) -> dict[str, Any]:
    result = run(["kubectl", "-n", NAMESPACE, "get", kind, name, "-o", "json"])
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RunbookError(
            f"kubectl returned invalid JSON for {kind}/{name}"
        ) from error
    if not isinstance(value, dict):
        raise RunbookError(f"kubectl returned an invalid object for {kind}/{name}")
    return value


def callbacks_present() -> bool:
    scripts = Path(__file__).resolve().parent
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import rb_portal_aad_callbacks_001 as callback_runbook

    token = callback_runbook.graph_token()
    application = callback_runbook.get_application(token)
    return CALLBACK in callback_runbook.redirects(application)


def required_secret_keys_present() -> bool:
    portal = kubectl_json("secret", "korenet-portal-auth")
    platform = kubectl_json("secret", "korenet-secrets")
    return "KORENET_JWT_SECRET" in portal.get(
        "data", {}
    ) and "KORENET_SQL_CONNECTION_STRING" in platform.get("data", {})


def desired_ingress_rules(rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = deepcopy(rules)
    rule = next((item for item in result if item.get("host") == HOST), None)
    if not isinstance(rule, dict):
        rule = {"host": HOST, "http": {"paths": []}}
        result.append(rule)
    paths = rule.setdefault("http", {}).setdefault("paths", [])
    root = next((path for path in paths if path.get("path") == "/"), None)
    if not isinstance(root, dict):
        root = {"path": "/", "pathType": "Prefix"}
        paths.append(root)
    root["pathType"] = "Prefix"
    root["backend"] = {
        "service": {"name": "kcm1-trading-frontend", "port": {"number": 80}}
    }
    auth = next((path for path in paths if path.get("path") == "/auth"), None)
    if not isinstance(auth, dict):
        auth = {"path": "/auth", "pathType": "Prefix"}
        paths.insert(0, auth)
    auth["pathType"] = "Prefix"
    auth["backend"] = {"service": {"name": "admin-portal", "port": {"number": 8080}}}
    paths.sort(key=lambda path: 0 if path.get("path") == "/auth" else 1)
    return result


def desired_backend_template(
    template: dict[str, Any], image: str, identity_client_id: str
) -> dict[str, Any]:
    result = deepcopy(template)
    metadata = result.setdefault("metadata", {})
    labels = metadata.setdefault("labels", {})
    labels["azure.workload.identity/use"] = "true"
    spec = result.setdefault("spec", {})
    spec["serviceAccountName"] = SERVICE_ACCOUNT
    containers = spec.get("containers")
    if not isinstance(containers, list):
        raise RunbookError("backend deployment containers are malformed")
    container = next(
        (item for item in containers if item.get("name") == BACKEND_CONTAINER), None
    )
    if not isinstance(container, dict):
        raise RunbookError("backend container is absent")
    container["image"] = image
    desired_env = {
        "SERVICE_BUS_NAMESPACE_FQDN": {
            "value": "korenet-servicebus-premium.servicebus.windows.net"
        },
        "KORETRADEX_EVENT_TOPIC": {"value": "korenet-trade-events"},
        "KORETRADEX_REQUIRE_EVENTBUS": {"value": "true"},
        "KORETRADEX_REQUIRE_PERSISTENCE": {"value": "true"},
        "JWT_ISSUER": {"value": "korenet-admin-portal"},
        "JWT_AUDIENCE": {"value": "korenet-admin"},
        "KORETRADEX_OPERATOR_ROLES": {
            "value": "admin,superadmin,trading_operator,treasury_operator"
        },
        "KORENET_JWT_SECRET": {
            "valueFrom": {
                "secretKeyRef": {
                    "name": "korenet-portal-auth",
                    "key": "KORENET_JWT_SECRET",
                }
            }
        },
        "KORENET_SQL_CONNECTION_STRING": {
            "valueFrom": {
                "secretKeyRef": {
                    "name": "korenet-secrets",
                    "key": "KORENET_SQL_CONNECTION_STRING",
                }
            }
        },
        "AZURE_CLIENT_ID": {"value": identity_client_id},
    }
    existing = {
        str(item.get("name")): item
        for item in container.get("env", [])
        if isinstance(item, dict) and item.get("name")
    }
    for name, value in desired_env.items():
        existing[name] = {"name": name, **value}
    container["env"] = list(existing.values())
    return result


def desired_frontend_template(template: dict[str, Any], image: str) -> dict[str, Any]:
    result = deepcopy(template)
    containers = result.get("spec", {}).get("containers", [])
    container = next(
        (item for item in containers if item.get("name") == FRONTEND_CONTAINER), None
    )
    if not isinstance(container, dict):
        raise RunbookError("frontend container is absent")
    container["image"] = image
    return result


def patch_json(kind: str, name: str, operations: list[dict[str, Any]]) -> None:
    run(
        [
            "kubectl",
            "-n",
            NAMESPACE,
            "patch",
            kind,
            name,
            "--type=json",
            "-p",
            json.dumps(operations, separators=(",", ":")),
        ]
    )


def replace_template(deployment: str, template: dict[str, Any]) -> None:
    patch_json(
        "deployment",
        deployment,
        [{"op": "replace", "path": "/spec/template", "value": template}],
    )


def replace_ingress_rules(rules: list[dict[str, Any]]) -> None:
    patch_json(
        "ingress",
        INGRESS,
        [{"op": "replace", "path": "/spec/rules", "value": rules}],
    )


def replace_service_account_annotations(annotations: dict[str, Any] | None) -> None:
    service_account = kubectl_json("serviceaccount", SERVICE_ACCOUNT)
    metadata = service_account.get("metadata", {})
    has_annotations = "annotations" in metadata
    if annotations is None:
        if not has_annotations:
            return
        patch_json(
            "serviceaccount",
            SERVICE_ACCOUNT,
            [{"op": "remove", "path": "/metadata/annotations"}],
        )
        return
    if has_annotations:
        operation = "replace"
    else:
        operation = "add"
    patch_json(
        "serviceaccount",
        SERVICE_ACCOUNT,
        [{"op": operation, "path": "/metadata/annotations", "value": annotations}],
    )


def wait_rollout(deployment: str) -> None:
    run(
        [
            "kubectl",
            "-n",
            NAMESPACE,
            "rollout",
            "status",
            f"deployment/{deployment}",
            "--timeout=300s",
        ]
    )


def fetch(url: str) -> tuple[int, str, str]:
    request = urllib.request.Request(url, headers={"User-Agent": "korenet-runbook/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return (
                response.status,
                response.headers.get("Content-Type", ""),
                response.read().decode("utf-8", "replace"),
            )
    except urllib.error.HTTPError as error:
        return (
            error.code,
            error.headers.get("Content-Type", ""),
            error.read().decode("utf-8", "replace"),
        )


def verify_public() -> None:
    root_status, _, root = fetch(f"https://{HOST}/")
    if root_status != 200 or "KoreTradeX | Trade Operations" not in root:
        raise RunbookError("Trading host does not serve the operational workbench")

    ready_status, ready_type, ready_body = fetch(f"https://{HOST}/readyz")
    if ready_status != 200 or "application/json" not in ready_type:
        raise RunbookError("Trading readiness endpoint is not JSON 200")
    try:
        ready = json.loads(ready_body)
    except json.JSONDecodeError as error:
        raise RunbookError("Trading readiness returned invalid JSON") from error
    if (
        ready.get("status") != "ready"
        or ready.get("executionMode") != "operator-workflow"
        or ready.get("persistence") != {"backend": "sqlserver", "durable": True}
        or ready.get("eventBus") != {"ready": True}
    ):
        raise RunbookError("Trading readiness did not prove persistence and EventBus")

    auth_status, auth_type, _ = fetch(f"https://{HOST}/auth/status")
    if auth_status != 200 or "application/json" not in auth_type:
        raise RunbookError("Trading authentication gateway is not reachable")

    api_status, api_type, api_body = fetch(f"https://{HOST}/api/v1/letters-of-credit")
    if (
        api_status != 401
        or "application/json" not in api_type
        or "AUTH_REQUIRED" not in api_body
    ):
        raise RunbookError(
            "Trading data API is not protected by operator authentication"
        )


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")

    parameters = load_parameters()
    validate_parameters(parameters)
    if not callbacks_present():
        raise RunbookError("Trading Entra callback is not registered")
    if not required_secret_keys_present():
        raise RunbookError("Required JWT or SQL Server secret key is absent")

    backend = kubectl_json("deployment", BACKEND_DEPLOYMENT)
    frontend = kubectl_json("deployment", FRONTEND_DEPLOYMENT)
    ingress = kubectl_json("ingress", INGRESS)
    service_account = kubectl_json("serviceaccount", SERVICE_ACCOUNT)
    original_backend_template = backend.get("spec", {}).get("template")
    original_frontend_template = frontend.get("spec", {}).get("template")
    original_rules = ingress.get("spec", {}).get("rules")
    service_account_metadata = service_account.get("metadata", {})
    original_annotations = (
        service_account_metadata.get("annotations")
        if "annotations" in service_account_metadata
        else None
    )
    if (
        not all(
            isinstance(item, dict)
            for item in (
                original_backend_template,
                original_frontend_template,
            )
        )
        or not isinstance(original_rules, list)
        or not (original_annotations is None or isinstance(original_annotations, dict))
    ):
        raise RunbookError("Live workload rollback snapshot is malformed")

    desired_backend = desired_backend_template(
        original_backend_template,
        str(parameters["backendImage"]),
        str(parameters["identityClientId"]),
    )
    desired_frontend = desired_frontend_template(
        original_frontend_template, str(parameters["frontendImage"])
    )
    desired_rules = desired_ingress_rules(original_rules)
    desired_annotations = deepcopy(original_annotations or {})
    desired_annotations["azure.workload.identity/client-id"] = str(
        parameters["identityClientId"]
    )

    if parameters.get("execute") is not True:
        emit(
            "LOW",
            "KoreTradeX operational rollout dry-run completed",
            mode="DRY_RUN",
            frontendImage=parameters["frontendImage"],
            backendImage=parameters["backendImage"],
            ingressPaths=["/auth", "/"],
        )
        return 0

    try:
        replace_service_account_annotations(desired_annotations)
        replace_template(BACKEND_DEPLOYMENT, desired_backend)
        replace_template(FRONTEND_DEPLOYMENT, desired_frontend)
        replace_ingress_rules(desired_rules)
        wait_rollout(BACKEND_DEPLOYMENT)
        wait_rollout(FRONTEND_DEPLOYMENT)
        for attempt in range(1, 38):
            try:
                verify_public()
                emit(
                    "LOW",
                    "KoreTradeX operational rollout completed",
                    mode="EXECUTE",
                    attempts=attempt,
                    frontendImage=parameters["frontendImage"],
                    backendImage=parameters["backendImage"],
                )
                return 0
            except RunbookError:
                if attempt == 37:
                    raise
                time.sleep(5)
    except Exception as error:
        rollback_errors: list[str] = []
        for action in (
            lambda: replace_ingress_rules(original_rules),
            lambda: replace_template(FRONTEND_DEPLOYMENT, original_frontend_template),
            lambda: replace_template(BACKEND_DEPLOYMENT, original_backend_template),
            lambda: replace_service_account_annotations(original_annotations),
            lambda: wait_rollout(FRONTEND_DEPLOYMENT),
            lambda: wait_rollout(BACKEND_DEPLOYMENT),
        ):
            try:
                action()
            except Exception as rollback_error:
                rollback_errors.append(str(rollback_error))
        raise RunbookError(
            f"KoreTradeX rollout failed and rollback was attempted: {error}; "
            f"rollbackErrors={rollback_errors}"
        ) from error

    raise RunbookError("KoreTradeX rollout ended without a verified result")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("CRITICAL", "KoreTradeX operational rollout refused", error=str(error))
        raise SystemExit(2) from error
