#!/usr/bin/env python3
"""Deploy the governed KoreNet APIM phase-1 front door through ARM."""

from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import ssl
import sys
import time
import urllib.parse
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from azure.identity import DefaultAzureCredential

RUNBOOK_ID = "RB-DEPLOY-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
EXPECTED_ACTION = "DEPLOY_KORENET_APIM_PHASE1"
# Rebind whenever generated/ is regenerated, in the same commit.
# Helper: python Scripts/rebind_apim_artifact_pin.py
EXPECTED_ARTIFACT_SHA256 = (
    "550c2efb783daf65591604f19a85ba1fdbead4b8cffba1cb414ecfe1010b79b2"
)

SUBSCRIPTION_ID = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
RESOURCE_GROUP = "korenetprod"
DEPLOYMENT_NAME = "rb-deploy-001-apim"
APIM_NAME = "apim-korenet-prod"
APIM_LOCATION = "eastus"
APIM_SKU = "StandardV2"
ORIGIN_HOST = "api-origin.korenet.cloud"
ORIGIN_HEALTH_URL = f"https://{ORIGIN_HOST}/health"
ERROR_TOPIC = "korenet-infrastructure-errors"

TEMPLATE_RELATIVE_PATH = Path(
    "Infrastructure/apim/korenet-api-gateway/generated/main.json"
)
PARAMETERS_RELATIVE_PATH = Path(
    "Infrastructure/apim/korenet-api-gateway/generated/main.prod.parameters.json"
)
ALLOWED_RESOURCE_PREFIX = (
    f"/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{RESOURCE_GROUP}"
    f"/providers/Microsoft.ApiManagement/service/{APIM_NAME}"
).lower()

ARM_ENDPOINT = "https://management.azure.com"
ARM_SCOPE = "https://management.azure.com/.default"
DEPLOYMENT_API_VERSION = "2022-09-01"
APIM_API_VERSION = "2024-05-01"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "apim.gateway.deployment",
                "timestampUtc": utc_now(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "setsCustomerVisible": True,
                "risk": "HIGH",
                **extra,
            },
            separators=(",", ":"),
            sort_keys=True,
        )
    )


def parse_parameters() -> dict[str, Any]:
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        raise ValueError("KORENET_RUNBOOK_PARAMETERS is invalid JSON") from exc
    if not isinstance(parameters, dict):
        raise ValueError("Runbook parameters must be a JSON object")
    return parameters


def validate_parameters(parameters: dict[str, Any]) -> str | None:
    if set(parameters) != {"execute", "executionIntentObject"}:
        return "Only execute and executionIntentObject parameters are allowed"
    if type(parameters.get("execute")) is not bool:
        return "execute must be a boolean"
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        return "executionIntentObject is required"
    if intent.get("runbookId") != RUNBOOK_ID:
        return "executionIntentObject.runbookId mismatch"
    if intent.get("requestedAction") != EXPECTED_ACTION:
        return "executionIntentObject.requestedAction mismatch"
    if intent.get("movesMoney") is not False:
        return "executionIntentObject.movesMoney must be false"
    if intent.get("setsCustomerVisible") is not True:
        return "executionIntentObject.setsCustomerVisible must be true"
    return None


def validate_correlation_id(value: str) -> bool:
    try:
        parsed = uuid.UUID(value)
    except (ValueError, AttributeError):
        return False
    return parsed.version == 4 and str(parsed) == value.lower()


def repository_root() -> Path:
    configured = os.environ.get("REPO_ROOT", "").strip()
    return (
        Path(configured).resolve()
        if configured
        else Path(__file__).resolve().parents[1]
    )


def artifact_paths() -> tuple[Path, Path]:
    root = repository_root()
    return root / TEMPLATE_RELATIVE_PATH, root / PARAMETERS_RELATIVE_PATH


def artifact_bundle_sha256() -> str:
    digest = hashlib.sha256()
    for relative_path, path in zip(
        (TEMPLATE_RELATIVE_PATH, PARAMETERS_RELATIVE_PATH), artifact_paths()
    ):
        if not path.is_file():
            raise RuntimeError(
                f"Required deployment artifact is absent: {relative_path}"
            )
        digest.update(relative_path.as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def load_deployment_payload() -> dict[str, Any]:
    template_path, parameters_path = artifact_paths()
    try:
        template = json.loads(template_path.read_text(encoding="utf-8"))
        parameter_document = json.loads(parameters_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("Generated ARM deployment artifacts are invalid") from exc

    parameters = parameter_document.get("parameters")
    if not isinstance(template, dict) or not isinstance(parameters, dict):
        raise RuntimeError("Generated ARM deployment artifacts are malformed")
    expected = {
        "apiManagementName": APIM_NAME,
        "location": APIM_LOCATION,
        "skuName": APIM_SKU,
        "unifiedBackendUrl": f"https://{ORIGIN_HOST}",
    }
    for name, value in expected.items():
        if parameters.get(name, {}).get("value") != value:
            raise RuntimeError(f"Generated ARM parameter mismatch: {name}")
    return {
        "properties": {
            "mode": "Incremental",
            "template": template,
            "parameters": parameters,
        }
    }


def verify_origin() -> dict[str, Any]:
    addresses = sorted(
        {
            item[4][0]
            for item in socket.getaddrinfo(ORIGIN_HOST, 443, type=socket.SOCK_STREAM)
        }
    )
    if not addresses:
        raise RuntimeError("Origin DNS returned no addresses")

    context = ssl.create_default_context()
    with socket.create_connection((ORIGIN_HOST, 443), timeout=15) as raw_socket:
        with context.wrap_socket(raw_socket, server_hostname=ORIGIN_HOST) as tls_socket:
            certificate = tls_socket.getpeercert()
            if not certificate:
                raise RuntimeError("Origin did not present a trusted TLS certificate")

    response = requests.get(
        ORIGIN_HEALTH_URL,
        headers={"Accept": "application/json"},
        timeout=20,
    )
    if response.status_code != 200:
        raise RuntimeError(f"Origin health returned HTTP {response.status_code}")
    return {"host": ORIGIN_HOST, "addresses": addresses, "healthStatus": 200}


def verify_error_relay(
    credential: DefaultAzureCredential, correlation_id: str
) -> dict[str, Any]:
    relay_url = os.environ.get("KORENET_APIM_ERROR_RELAY_PREFLIGHT_URL", "").strip()
    parsed = urllib.parse.urlparse(relay_url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or not parsed.hostname.endswith(".korenet.cloud")
    ):
        raise RuntimeError("APIM error-relay preflight URL is not configured")
    audience = os.environ.get(
        "KORENET_APIM_ERROR_RELAY_AUDIENCE", "api://korenet-fleet/.default"
    ).strip()
    token = credential.get_token(audience).token
    response = requests.get(
        relay_url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "X-Correlation-Id": correlation_id,
        },
        timeout=20,
    )
    response.raise_for_status()
    body = response.json()
    if body.get("ready") is not True or body.get("topic") != ERROR_TOPIC:
        raise RuntimeError("APIM error relay is not ready for the required topic")
    return {"host": parsed.hostname, "topic": ERROR_TOPIC, "ready": True}


class ArmClient:
    def __init__(self, credential: DefaultAzureCredential) -> None:
        self._credential = credential

    def _headers(self) -> dict[str, str]:
        token = self._credential.get_token(ARM_SCOPE).token
        return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    def request(
        self,
        method: str,
        url: str,
        *,
        body: dict[str, Any] | None = None,
        allowed_statuses: tuple[int, ...] = (200, 201, 202),
    ) -> requests.Response:
        response = requests.request(
            method,
            url,
            headers=self._headers(),
            json=body,
            timeout=60,
        )
        if response.status_code not in allowed_statuses:
            detail = response.text.replace("\n", " ")[:500]
            error = RuntimeError(
                f"ARM {method} failed with HTTP {response.status_code}: {detail}"
            )
            error.status_code = response.status_code  # type: ignore[attr-defined]
            error.safe_detail = f"http-{response.status_code}"  # type: ignore[attr-defined]
            raise error
        return response

    def wait_for_async(self, response: requests.Response) -> dict[str, Any]:
        poll_url = response.headers.get("Azure-AsyncOperation") or response.headers.get(
            "Location"
        )
        if not poll_url:
            return response.json() if response.content else {}
        for _ in range(180):
            poll = self.request("GET", poll_url, allowed_statuses=(200, 201, 202))
            body = poll.json() if poll.content else {}
            status = str(
                body.get("status")
                or body.get("properties", {}).get("provisioningState")
                or ""
            )
            if status.lower() in {"succeeded", "failed", "canceled"}:
                if status.lower() != "succeeded":
                    raise RuntimeError(
                        f"ARM asynchronous operation ended with {status}"
                    )
                return body
            time.sleep(10)
        raise RuntimeError("ARM asynchronous operation timed out")


def deployment_base_url() -> str:
    return (
        f"{ARM_ENDPOINT}/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{RESOURCE_GROUP}"
        f"/providers/Microsoft.Resources/deployments/{DEPLOYMENT_NAME}"
    )


def apim_resource_url() -> str:
    return (
        f"{ARM_ENDPOINT}/subscriptions/{SUBSCRIPTION_ID}/resourceGroups/{RESOURCE_GROUP}"
        f"/providers/Microsoft.ApiManagement/service/{APIM_NAME}"
        f"?api-version={APIM_API_VERSION}"
    )


def apim_resource(client: ArmClient) -> dict[str, Any] | None:
    response = client.request("GET", apim_resource_url(), allowed_statuses=(200, 404))
    if response.status_code == 404:
        return None
    return response.json()


def _scope_error(message: str, detail: str) -> RuntimeError:
    error = RuntimeError(message)
    error.safe_detail = detail  # type: ignore[attr-defined]
    return error


def validate_apim_scope(body: dict[str, Any]) -> None:
    tags = body.get("tags") or {}
    if (
        tags.get("korenet.runbookId") != RUNBOOK_ID
        or tags.get("korenet.deploymentName") != DEPLOYMENT_NAME
    ):
        raise _scope_error(
            "Existing APIM is not owned by this runbook deployment", "ownership-tags"
        )
    actual_location = re.sub(r"[^a-z0-9]", "", body.get("location", "").lower())
    if actual_location != APIM_LOCATION:
        raise _scope_error(
            "Existing APIM location does not match immutable scope", "location"
        )
    if body.get("sku", {}).get("name") != APIM_SKU:
        raise _scope_error(
            "Existing APIM SKU does not match immutable scope", "sku"
        )


def apim_exists(client: ArmClient) -> bool:
    body = apim_resource(client)
    if body is None:
        return False
    validate_apim_scope(body)
    state = str(body.get("properties", {}).get("provisioningState") or "").lower()
    if state != "succeeded":
        raise _scope_error(
            f"Existing APIM provisioningState is {state or 'unknown'}, not Succeeded",
            f"provisioning-{state or 'unknown'}",
        )
    return True


APIM_READY_POLL_INTERVAL_SECONDS = 15.0
APIM_READY_TIMEOUT_SECONDS = 1_200.0
APIM_READY_TRANSIENT_STATUSES = {409, 425, 429, 500, 502, 503, 504}
APIM_TERMINAL_FAILURE_STATES = {
    "failed",
    "cancelled",
    "canceled",
    "deleted",
    "deleting",
}


def wait_for_apim_ready(client: ArmClient) -> dict[str, Any]:
    deadline = time.monotonic() + APIM_READY_TIMEOUT_SECONDS
    last_state = "absent"
    while True:
        try:
            body = apim_resource(client)
        except RuntimeError as exc:
            status = getattr(exc, "status_code", None)
            if status in APIM_READY_TRANSIENT_STATUSES:
                body = None
                last_state = f"http-{status}"
            else:
                raise
        if body is not None:
            validate_apim_scope(body)
            state = str(
                body.get("properties", {}).get("provisioningState") or ""
            ).lower()
            last_state = state or "unknown"
            if state == "succeeded":
                return body
            if state in APIM_TERMINAL_FAILURE_STATES:
                raise _scope_error(
                    f"APIM provisioning ended with {state}",
                    f"provisioning-{state}",
                )
        if time.monotonic() >= deadline:
            raise _scope_error(
                "APIM did not reach Succeeded within "
                f"{APIM_READY_TIMEOUT_SECONDS:.0f}s (last state: {last_state})",
                f"timeout-last-{last_state}",
            )
        time.sleep(APIM_READY_POLL_INTERVAL_SECONDS)


def validate_what_if_changes(body: dict[str, Any]) -> list[dict[str, str]]:
    changes = body.get("properties", {}).get("changes") or body.get("changes")
    if not isinstance(changes, list):
        raise RuntimeError("ARM what-if response did not contain changes")
    summary: list[dict[str, str]] = []
    for change in changes:
        resource_id = str(change.get("resourceId") or "").lower()
        change_type = str(change.get("changeType") or "")
        if change_type.lower() == "ignore":
            continue
        if not resource_id.startswith(ALLOWED_RESOURCE_PREFIX):
            raise RuntimeError("ARM what-if contains a resource outside APIM scope")
        if change_type.lower() == "delete":
            raise RuntimeError("ARM what-if contains a deletion")
        summary.append({"resourceId": resource_id, "changeType": change_type})
    return summary


def run_arm_preflight(
    client: ArmClient, payload: dict[str, Any]
) -> list[dict[str, str]]:
    base = deployment_base_url()
    validate = client.request(
        "POST",
        f"{base}/validate?api-version={DEPLOYMENT_API_VERSION}",
        body=payload,
    )
    client.wait_for_async(validate)
    what_if = client.request(
        "POST",
        f"{base}/whatIf?api-version={DEPLOYMENT_API_VERSION}",
        body=payload,
    )
    return validate_what_if_changes(client.wait_for_async(what_if))


def deploy(client: ArmClient, payload: dict[str, Any]) -> dict[str, Any]:
    response = client.request(
        "PUT",
        f"{deployment_base_url()}?api-version={DEPLOYMENT_API_VERSION}",
        body=payload,
    )
    client.wait_for_async(response)
    for _ in range(180):
        current = client.request(
            "GET",
            f"{deployment_base_url()}?api-version={DEPLOYMENT_API_VERSION}",
            allowed_statuses=(200,),
        ).json()
        state = str(current.get("properties", {}).get("provisioningState") or "")
        if state.lower() == "succeeded":
            return current
        if state.lower() in {"failed", "canceled"}:
            raise RuntimeError(f"ARM deployment ended with {state}")
        time.sleep(10)
    raise RuntimeError("ARM deployment polling timed out")


def rollback_created_apim(client: ArmClient) -> str | None:
    try:
        response = client.request(
            "DELETE", apim_resource_url(), allowed_statuses=(200, 202, 204, 404)
        )
        if response.status_code == 202:
            client.wait_for_async(response)
        return None
    except Exception as exc:  # noqa: BLE001
        return f"APIM rollback failed ({type(exc).__name__})"


def execute_phase(correlation_id: str, execute: bool) -> int:
    bundle_sha = artifact_bundle_sha256()
    if bundle_sha != EXPECTED_ARTIFACT_SHA256:
        raise RuntimeError("APIM deployment artifact hash mismatch")

    payload = load_deployment_payload()
    origin = verify_origin()
    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    relay = verify_error_relay(credential, correlation_id)
    client = ArmClient(credential)
    existed_before = apim_exists(client)
    changes = run_arm_preflight(client, payload)
    evidence = {
        "artifactSha256": bundle_sha,
        "subscriptionId": SUBSCRIPTION_ID,
        "resourceGroup": RESOURCE_GROUP,
        "deploymentName": DEPLOYMENT_NAME,
        "apimName": APIM_NAME,
        "origin": origin,
        "errorRelay": relay,
        "whatIfChangeCount": len(changes),
        "whatIfChanges": changes,
        "existedBefore": existed_before,
    }
    if not execute:
        emit("DRY_RUN", correlation_id, "ARM validation and what-if passed", **evidence)
        return 0
    if existed_before:
        emit(
            "COMPLETED",
            correlation_id,
            "APIM already matches immutable scope",
            idempotentNoOp=True,
            **evidence,
        )
        return 0

    try:
        deployment = deploy(client, payload)
    except Exception as exc:
        rollback_error = rollback_created_apim(client)
        emit(
            "FAILED",
            correlation_id,
            "APIM deployment failed and rollback was attempted",
            failureType=type(exc).__name__,
            failureDetail=str(getattr(exc, "safe_detail", ""))[:120],
            rollbackAttempted=True,
            rollbackError=rollback_error,
            **evidence,
        )
        return 10

    try:
        apim = wait_for_apim_ready(client)
    except Exception as exc:
        emit(
            "FAILED",
            correlation_id,
            "ARM deployment succeeded but APIM readiness verification failed",
            failureType=type(exc).__name__,
            failureDetail=str(getattr(exc, "safe_detail", ""))[:120],
            deploymentState=deployment.get("properties", {}).get("provisioningState"),
            rollbackAttempted=False,
            **evidence,
        )
        return 10

    emit(
        "COMPLETED",
        correlation_id,
        "APIM phase-1 deployment completed",
        deploymentState=deployment.get("properties", {}).get("provisioningState"),
        apimProvisioningState=apim.get("properties", {}).get("provisioningState"),
        idempotentNoOp=False,
        **evidence,
    )
    return 0


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "").strip().lower()
    if not validate_correlation_id(correlation_id):
        correlation_id = "00000000-0000-4000-8000-000000000000"
        emit("REJECTED", correlation_id, "KORENET_CORRELATION_ID must be a UUIDv4")
        return 2
    if os.environ.get("KORENET_RUNBOOK_ID", "").strip() != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "KORENET_RUNBOOK_ID mismatch")
        return 3
    if os.environ.get("KORENET_CONFIRMATION_PHRASE", "") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 4
    try:
        parameters = parse_parameters()
    except ValueError as exc:
        emit("REJECTED", correlation_id, str(exc))
        return 5
    validation_error = validate_parameters(parameters)
    if validation_error:
        emit("REJECTED", correlation_id, validation_error)
        return 6
    try:
        return execute_phase(correlation_id, parameters["execute"])
    except Exception as exc:  # noqa: BLE001
        emit(
            "BLOCKED",
            correlation_id,
            f"Preflight failed ({type(exc).__name__})",
            errorCategory="infrastructure",
            errorTopic=ERROR_TOPIC,
        )
        return 9


if __name__ == "__main__":
    sys.exit(main())
