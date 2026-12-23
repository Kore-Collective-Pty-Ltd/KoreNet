#!/usr/bin/env python3
"""Provision the fixed Royal Sikhomo Bank tenant and its mTLS rails gateway."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-ROYAL-SIKHOMO-BANK-TENANT-ONBOARD-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
APPLICATION_ID = "TENANT-ROYAL-SIKHOMO-BANK"
INSTITUTION_NAME = "Royal Sikhomo Bank"
BANK_SLUG = "royal-sikhomo-bank"
PRIMARY_DOMAIN = "royal-sikhomo-bank.korenet.cloud"
ADMIN_DOMAIN = "royal-sikhomo-bankadmin.korenet.cloud"
TOKEN_SCOPE = "api://korenet-production/.default"
MANIFEST_PATH = Path("deploy/k8s/royal-sikhomo-bank-tenant.yaml")
GATEWAY_IMAGE = (
    "nginx@sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10"
)
ALLOWED_API_BASE_URLS = {
    "https://api.korenet.cloud/api",
    "http://korenet-api.default.svc.cluster.local:8080/api",
}
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class RunbookError(RuntimeError):
    """Fail-closed Royal Sikhomo Bank onboarding error."""


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "tenant.onboarding",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "royal-sikhomo-bank-tenant-onboard-runbook",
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


def manifest_bytes() -> bytes:
    try:
        return MANIFEST_PATH.read_bytes()
    except OSError as error:
        raise RunbookError(
            "Royal Sikhomo Bank deployment manifest is unavailable"
        ) from error


def manifest_digest() -> str:
    return hashlib.sha256(manifest_bytes()).hexdigest()


def validate_parameters(parameters: dict[str, Any]) -> tuple[str, str, str]:
    fixed_values = {
        "applicationId": APPLICATION_ID,
        "institutionName": INSTITUTION_NAME,
        "bankSlug": BANK_SLUG,
    }
    for name, expected in fixed_values.items():
        if parameters.get(name) != expected:
            raise RunbookError(
                f"{name} is outside the fixed Royal Sikhomo Bank allow-list"
            )

    operator_email = parameters.get("operatorEmail")
    if not isinstance(operator_email, str) or not EMAIL_PATTERN.fullmatch(
        operator_email
    ):
        raise RunbookError("operatorEmail must be an approved email address")

    client_id = parameters.get("workloadIdentityClientId")
    try:
        parsed_client_id = uuid.UUID(str(client_id))
    except (ValueError, AttributeError) as error:
        raise RunbookError("workloadIdentityClientId must be a UUID") from error
    if parsed_client_id.version not in {4, 5}:
        raise RunbookError("workloadIdentityClientId must be a provisioned UUID")

    execution_intent = parameters.get("executionIntentObject")
    if not isinstance(execution_intent, dict) or not execution_intent:
        raise RunbookError("executionIntentObject must be a non-empty object")

    expected_digest = parameters.get("manifestSha256")
    actual_digest = manifest_digest()
    if expected_digest != actual_digest:
        raise RunbookError(
            "manifestSha256 does not match the packaged Royal Sikhomo Bank manifest"
        )

    api_base_url = parameters.get(
        "apiBaseUrl", "http://korenet-api.default.svc.cluster.local:8080/api"
    )
    if api_base_url not in ALLOWED_API_BASE_URLS:
        raise RunbookError("apiBaseUrl is outside the fixed allow-list")
    return operator_email, str(parsed_client_id), api_base_url.rstrip("/")


def decode_jwt_part(value: str) -> dict[str, Any]:
    try:
        decoded = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
        result = json.loads(decoded)
    except (ValueError, json.JSONDecodeError) as error:
        raise RunbookError("Workload Identity returned a malformed JWT") from error
    if not isinstance(result, dict):
        raise RunbookError("Workload Identity returned a malformed JWT object")
    return result


def acquire_service_token() -> str:
    try:
        from azure.identity import DefaultAzureCredential

        token = DefaultAzureCredential().get_token(TOKEN_SCOPE).token
    except Exception as error:
        raise RunbookError("Workload Identity token acquisition failed") from error
    parts = token.split(".")
    if len(parts) != 3 or decode_jwt_part(parts[0]).get("alg") != "RS256":
        raise RunbookError("Workload Identity token is not RS256")
    return token


def api_json(
    method: str,
    url: str,
    token: str,
    correlation_id: str,
    body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Authorization", f"Bearer {token}")
    request.add_header("Accept", "application/json")
    request.add_header("X-Correlation-ID", correlation_id)
    request.add_header("X-Source", "mcp-runbook-executor")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = response.read()
    except urllib.error.HTTPError as error:
        raise RunbookError(f"Tenant API returned HTTP {error.code}") from error
    except urllib.error.URLError as error:
        raise RunbookError("Tenant API is unreachable") from error
    try:
        result = json.loads(payload.decode("utf-8"))
    except json.JSONDecodeError as error:
        raise RunbookError("Tenant API returned malformed JSON") from error
    if not isinstance(result, dict):
        raise RunbookError("Tenant API returned a non-object response")
    return result


def verify_tenant(tenant: dict[str, Any], operator_email: str) -> None:
    expected = {
        "applicationId": APPLICATION_ID,
        "institutionName": INSTITUTION_NAME,
        "bankSlug": BANK_SLUG,
        "operatorEmail": operator_email,
        "primaryDomain": PRIMARY_DOMAIN,
        "adminDomain": ADMIN_DOMAIN,
    }
    mismatches = [name for name, value in expected.items() if tenant.get(name) != value]
    if mismatches:
        raise RunbookError(
            "Persisted Royal Sikhomo Bank tenant verification failed for: "
            + ", ".join(mismatches)
        )


def render_manifest(client_id: str) -> str:
    rendered = (
        manifest_bytes()
        .decode("utf-8")
        .replace("__ROYAL_SIKHOMO_BANK_WORKLOAD_IDENTITY_CLIENT_ID__", client_id)
    )
    if "__ROYAL_SIKHOMO_BANK_" in rendered:
        raise RunbookError(
            "Royal Sikhomo Bank manifest contains unresolved placeholders"
        )
    return rendered


def kubectl(
    arguments: list[str], input_text: str | None = None, check: bool = True
) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        ["kubectl", *arguments],
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
        timeout=180,
    )
    if check and completed.returncode != 0:
        raise RunbookError(f"kubectl {' '.join(arguments[:3])} failed")
    return completed


def verify_gateway() -> None:
    deployment = json.loads(
        kubectl(
            [
                "-n",
                "default",
                "get",
                "deployment",
                "royal-sikhomo-bank-gateway",
                "-o",
                "json",
            ]
        ).stdout
    )
    containers = deployment["spec"]["template"]["spec"]["containers"]
    if len(containers) != 1 or containers[0].get("image") != GATEWAY_IMAGE:
        raise RunbookError("Royal Sikhomo Bank gateway image verification failed")
    if (
        deployment["spec"]["template"]["spec"].get("serviceAccountName")
        != "royal-sikhomo-bank-gateway"
    ):
        raise RunbookError(
            "Royal Sikhomo Bank gateway service account verification failed"
        )
    if deployment.get("status", {}).get("readyReplicas") != 2:
        raise RunbookError("Royal Sikhomo Bank gateway is not 2/2 ready")


def rollback_manifest(rendered: str, deployment_existed: bool) -> None:
    try:
        if deployment_existed:
            kubectl(
                [
                    "-n",
                    "default",
                    "rollout",
                    "undo",
                    "deployment/royal-sikhomo-bank-gateway",
                ],
                check=False,
            )
        else:
            kubectl(
                ["delete", "-f", "-", "--ignore-not-found=true"], rendered, check=False
            )
    except Exception:
        pass


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")

    parameters = load_parameters()
    operator_email, client_id, api_base_url = validate_parameters(parameters)
    if parameters.get("execute") is not True:
        emit(
            "LOW",
            "Royal Sikhomo Bank tenant onboarding dry-run completed",
            mode="DRY_RUN",
            applicationId=APPLICATION_ID,
            institutionName=INSTITUTION_NAME,
            bankSlug=BANK_SLUG,
            operatorEmail=operator_email,
            primaryDomain=PRIMARY_DOMAIN,
            adminDomain=ADMIN_DOMAIN,
            manifestSha256=manifest_digest(),
            jwtAlgorithm="RS256",
            authentication="MTLS_AND_JWT",
        )
        return 0

    token = acquire_service_token()
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    provisioned = api_json(
        "POST",
        f"{api_base_url}/tenants/provision",
        token,
        correlation_id,
        {
            "applicationId": APPLICATION_ID,
            "institutionName": INSTITUTION_NAME,
            "bankSlug": BANK_SLUG,
            "operatorEmail": operator_email,
        },
    )
    if provisioned.get("success") is not True:
        raise RunbookError("Tenant API did not confirm successful provisioning")
    tenant_id = provisioned.get("tenantId")
    if not isinstance(tenant_id, str) or not tenant_id.startswith("TNT-"):
        raise RunbookError("Tenant API returned an invalid tenantId")
    persisted = api_json(
        "GET",
        f"{api_base_url}/tenants/{tenant_id}",
        token,
        correlation_id,
    )
    verify_tenant(persisted, operator_email)

    rendered = render_manifest(client_id)
    deployment_existed = (
        kubectl(
            ["-n", "default", "get", "deployment", "royal-sikhomo-bank-gateway"],
            check=False,
        ).returncode
        == 0
    )
    try:
        kubectl(["apply", "-f", "-"], rendered)
        kubectl(
            [
                "-n",
                "default",
                "rollout",
                "status",
                "deployment/royal-sikhomo-bank-gateway",
                "--timeout=180s",
            ]
        )
        verify_gateway()
    except Exception:
        rollback_manifest(rendered, deployment_existed)
        raise

    emit(
        "LOW",
        "Royal Sikhomo Bank tenant and rails gateway provisioned and verified",
        mode="EXECUTE",
        tenantId=tenant_id,
        changed=provisioned.get("status") == "provisioning",
        operatorEmail=operator_email,
        primaryDomain=PRIMARY_DOMAIN,
        manifestSha256=manifest_digest(),
        gatewayReadyReplicas=2,
        jwtAlgorithm="RS256",
        authentication="MTLS_AND_JWT",
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit(
            "CRITICAL", "Royal Sikhomo Bank tenant onboarding refused", error=str(error)
        )
        raise SystemExit(2) from error
