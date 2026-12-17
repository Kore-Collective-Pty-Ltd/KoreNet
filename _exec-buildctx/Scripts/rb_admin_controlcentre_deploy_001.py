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

RUNBOOK_ID = "RB-ADMIN-CONTROLCENTRE-DEPLOY-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
NAMESPACE = "default"
UI_DEPLOYMENT = "korenet-admin-portal"
UI_CONTAINER = "admin-portal"
AUTH_DEPLOYMENT = "admin-portal"
AUTH_CONTAINER = "admin-portal"
ADMIN_INGRESS = "korenet-admin-portal"
FLEET_INGRESS = "fleet-portals-canonical"
SUPERADMIN_BRIDGE = "superadmin-dashboard-v77"
SUPERADMIN_EXTERNAL_NAME = (
    "korenet-akskoreneet-superadmin-dashboard.korenet.svc.cluster.local"
)
UI_IMAGE_PATTERN = re.compile(
    r"^korenetsacr\.azurecr\.io/korenet/admin-controlcentre@sha256:[a-f0-9]{64}$"
)
AUTH_IMAGE_PATTERN = re.compile(
    r"^korenetsacr\.azurecr\.io/admin-portal@sha256:[a-f0-9]{64}$"
)
CALLBACKS = (
    "https://approvals.korenet.cloud/auth/callback",
    "https://control.korenet.cloud/auth/callback",
    "https://controlcenter.korenet.cloud/auth/callback",
    "https://onboarddashboard.korenet.cloud/auth/callback",
)
PORTAL_HOSTS = (
    "approvals.korenet.cloud",
    "control.korenet.cloud",
    "controlcenter.korenet.cloud",
    "onboarddashboard.korenet.cloud",
)


class RunbookError(RuntimeError):
    pass


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "admin.controlcentre.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "admin-controlcentre-runbook",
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
    if not UI_IMAGE_PATTERN.fullmatch(str(parameters.get("uiImage") or "")):
        raise RunbookError("uiImage must be the fixed ACR repository at an immutable digest")
    if not AUTH_IMAGE_PATTERN.fullmatch(str(parameters.get("authImage") or "")):
        raise RunbookError("authImage must be the fixed ACR repository at an immutable digest")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or not intent:
        raise RunbookError("executionIntentObject must be a non-empty object")


def run(args: list[str], *, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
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
        raise RunbookError(f"kubectl returned invalid JSON for {kind}/{name}") from error
    if not isinstance(value, dict):
        raise RunbookError(f"kubectl returned an invalid object for {kind}/{name}")
    return value


def deployment_image(deployment: str, container: str) -> str:
    value = kubectl_json("deployment", deployment)
    containers = value.get("spec", {}).get("template", {}).get("spec", {}).get("containers", [])
    match = next((item for item in containers if item.get("name") == container), None)
    image = match.get("image") if isinstance(match, dict) else None
    if not isinstance(image, str) or not image:
        raise RunbookError(f"container {container} not found in deployment/{deployment}")
    return image


def set_image(deployment: str, container: str, image: str) -> None:
    run(
        [
            "kubectl",
            "-n",
            NAMESPACE,
            "set",
            "image",
            f"deployment/{deployment}",
            f"{container}={image}",
        ]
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
            "--timeout=240s",
        ]
    )


def desired_portal_rules(rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = deepcopy(rules)
    for host in PORTAL_HOSTS:
        rule = next((item for item in result if item.get("host") == host), None)
        if not isinstance(rule, dict):
            rule = {"host": host, "http": {"paths": []}}
            result.append(rule)
        paths = rule.setdefault("http", {}).setdefault("paths", [])
        root = next((path for path in paths if path.get("path") == "/"), None)
        if not isinstance(root, dict):
            root = {"path": "/", "pathType": "Prefix"}
            paths.append(root)
        root["pathType"] = "Prefix"
        root["backend"] = {
            "service": {"name": "korenet-admin-portal", "port": {"number": 80}}
        }
        auth = next((path for path in paths if path.get("path") == "/auth"), None)
        if not isinstance(auth, dict):
            auth = {"path": "/auth", "pathType": "Prefix"}
            paths.insert(0, auth)
        auth["pathType"] = "Prefix"
        auth["backend"] = {
            "service": {"name": "admin-portal", "port": {"number": 8080}}
        }
        paths.sort(key=lambda item: 0 if item.get("path") == "/auth" else 1)
    return result


def desired_superadmin_rules(rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = deepcopy(rules)
    rule = next((item for item in result if item.get("host") == "superadmin.korenet.cloud"), None)
    if not isinstance(rule, dict):
        raise RunbookError("superadmin.korenet.cloud is absent from the canonical ingress")
    paths = rule.get("http", {}).get("paths", [])
    root = next((path for path in paths if path.get("path") == "/"), None)
    if not isinstance(root, dict):
        raise RunbookError("superadmin root path is absent from the canonical ingress")
    root["backend"] = {
        "service": {"name": SUPERADMIN_BRIDGE, "port": {"number": 80}}
    }
    return result


def patch_ingress_rules(name: str, rules: list[dict[str, Any]]) -> None:
    patch = json.dumps({"spec": {"rules": rules}}, separators=(",", ":"))
    run(["kubectl", "-n", NAMESPACE, "patch", "ingress", name, "--type=merge", "-p", patch])


def bridge_manifest() -> dict[str, Any]:
    return {
        "apiVersion": "v1",
        "kind": "Service",
        "metadata": {
            "name": SUPERADMIN_BRIDGE,
            "namespace": NAMESPACE,
            "labels": {
                "app.kubernetes.io/name": "superadmin-dashboard",
                "app.kubernetes.io/part-of": "korenet-fleet",
            },
        },
        "spec": {
            "type": "ExternalName",
            "externalName": SUPERADMIN_EXTERNAL_NAME,
            "ports": [{"name": "http", "port": 80, "targetPort": 80}],
        },
    }


def apply_bridge() -> None:
    run(
        ["kubectl", "apply", "-f", "-"],
        input_text=json.dumps(bridge_manifest()),
    )


def delete_bridge() -> None:
    subprocess.run(
        ["kubectl", "-n", NAMESPACE, "delete", "service", SUPERADMIN_BRIDGE, "--ignore-not-found=true"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def callbacks_present() -> bool:
    scripts = Path(__file__).resolve().parent
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import rb_portal_aad_callbacks_001 as callback_runbook

    token = callback_runbook.graph_token()
    application = callback_runbook.get_application(token)
    existing = callback_runbook.redirects(application)
    return all(uri in existing for uri in CALLBACKS)


def fetch(url: str) -> tuple[int, str, str]:
    request = urllib.request.Request(url, headers={"User-Agent": "korenet-runbook/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.headers.get("Content-Type", ""), response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get("Content-Type", ""), error.read().decode("utf-8", "replace")


def verify_public() -> None:
    approvals_status, approvals_type, _ = fetch("https://approvals.korenet.cloud/auth/status")
    if approvals_status != 200 or "application/json" not in approvals_type:
        raise RunbookError("Approvals auth/status is not served by the authentication gateway")

    for host in (
        "control.korenet.cloud",
        "controlcenter.korenet.cloud",
        "onboarddashboard.korenet.cloud",
    ):
        status, _, shell = fetch(f"https://{host}/")
        if status != 200 or "Admin.korenet - Unified Administration Portal" not in shell:
            raise RunbookError(f"{host} does not serve the operational portal shell")

    onboarding_status, onboarding_type, _ = fetch(
        "https://onboarddashboard.korenet.cloud/auth/status"
    )
    if onboarding_status != 200 or "application/json" not in onboarding_type:
        raise RunbookError(
            "Onboarding dashboard auth/status is not served by the authentication gateway"
        )

    status, _, body = fetch("https://superadmin.korenet.cloud/health/ready")
    if status != 200 or "ready" not in body.lower():
        raise RunbookError("Superadmin readiness verification failed")
    apex_status, _, _ = fetch("https://superadmin.korenet.cloud/api/apex/integration-status")
    if apex_status not in (401, 403):
        raise RunbookError("Superadmin Apex API is not protected by authentication")


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")

    parameters = load_parameters()
    validate_parameters(parameters)
    if not callbacks_present():
        raise RunbookError("Required Entra callbacks are not registered")

    admin_ingress = kubectl_json("ingress", ADMIN_INGRESS)
    fleet_ingress = kubectl_json("ingress", FLEET_INGRESS)
    original_admin_rules = admin_ingress.get("spec", {}).get("rules")
    original_fleet_rules = fleet_ingress.get("spec", {}).get("rules")
    if not isinstance(original_admin_rules, list) or not isinstance(original_fleet_rules, list):
        raise RunbookError("Ingress rules are malformed")

    previous_ui = deployment_image(UI_DEPLOYMENT, UI_CONTAINER)
    previous_auth = deployment_image(AUTH_DEPLOYMENT, AUTH_CONTAINER)
    bridge_existed = subprocess.run(
        ["kubectl", "-n", NAMESPACE, "get", "service", SUPERADMIN_BRIDGE],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    ).returncode == 0

    desired_admin_rules = desired_portal_rules(original_admin_rules)
    desired_fleet_rules = desired_superadmin_rules(original_fleet_rules)

    if parameters.get("execute") is not True:
        emit(
            "LOW",
            "Admin Control Center rollout dry-run completed",
            mode="DRY_RUN",
            previousUiImage=previous_ui,
            previousAuthImage=previous_auth,
            uiImage=parameters["uiImage"],
            authImage=parameters["authImage"],
        )
        return 0

    try:
        set_image(UI_DEPLOYMENT, UI_CONTAINER, str(parameters["uiImage"]))
        set_image(AUTH_DEPLOYMENT, AUTH_CONTAINER, str(parameters["authImage"]))
        wait_rollout(UI_DEPLOYMENT)
        wait_rollout(AUTH_DEPLOYMENT)
        apply_bridge()
        patch_ingress_rules(ADMIN_INGRESS, desired_admin_rules)
        patch_ingress_rules(FLEET_INGRESS, desired_fleet_rules)

        for attempt in range(1, 38):
            try:
                verify_public()
                emit("LOW", "Admin Control Center rollout completed", mode="EXECUTE", attempts=attempt)
                return 0
            except RunbookError:
                if attempt == 37:
                    raise
                time.sleep(5)
    except Exception as error:
        rollback_errors: list[str] = []
        for action in (
            lambda: patch_ingress_rules(ADMIN_INGRESS, original_admin_rules),
            lambda: patch_ingress_rules(FLEET_INGRESS, original_fleet_rules),
            lambda: set_image(UI_DEPLOYMENT, UI_CONTAINER, previous_ui),
            lambda: set_image(AUTH_DEPLOYMENT, AUTH_CONTAINER, previous_auth),
            lambda: wait_rollout(UI_DEPLOYMENT),
            lambda: wait_rollout(AUTH_DEPLOYMENT),
        ):
            try:
                action()
            except Exception as rollback_error:
                rollback_errors.append(str(rollback_error))
        if not bridge_existed:
            delete_bridge()
        raise RunbookError(
            f"Portal rollout failed and rollback was attempted: {error}; rollbackErrors={rollback_errors}"
        ) from error

    raise RunbookError("Portal rollout ended without a verified result")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("CRITICAL", "Admin Control Center rollout refused", error=str(error))
        raise SystemExit(2) from error