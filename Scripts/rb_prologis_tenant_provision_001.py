#!/usr/bin/env python3
"""Idempotently provision and verify the fixed Prologis tenant."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-PROLOGIS-TENANT-PROVISION-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
APPLICATION_ID = "TENANT-PROLOGIS"
INSTITUTION_NAME = "Prologis"
BANK_SLUG = "prologis"
OPERATOR_EMAIL = "shaun@korenet.cloud"
PRIMARY_DOMAIN = "prologis.korenet.cloud"
ADMIN_DOMAIN = "prologisadmin.korenet.cloud"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"
JWT_TTL_SECONDS = 5 * 60
DEFAULT_SIGNING_KEY_FILE = Path(
    "/mnt/runbook-executor-kv/KORENET_TENANT_PROVISIONING_SIGNING_KEY"
)
DEFAULT_API_BASE_URL = "https://api.korenet.cloud/api"
ALLOWED_API_BASE_URLS = {
    DEFAULT_API_BASE_URL,
    "http://korenet-api.default.svc.cluster.local/api",
    "http://korenet-api.korenet.svc.cluster.local/api",
}


class RunbookError(RuntimeError):
    """Fail-closed tenant provisioning error."""


def b64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def signing_key_bytes(secret: str) -> bytes:
    if secret.startswith("base64:"):
        try:
            return base64.b64decode(secret[len("base64:") :], validate=True)
        except (ValueError, binascii.Error) as error:
            raise RunbookError("API signing key has invalid base64 encoding") from error
    return secret.encode("utf-8")


def load_signing_key() -> bytes:
    path = Path(
        os.getenv(
            "KORENET_TENANT_PROVISIONING_SIGNING_KEY_FILE",
            str(DEFAULT_SIGNING_KEY_FILE),
        )
    )
    try:
        secret = path.read_text(encoding="utf-8").strip()
    except OSError as error:
        raise RunbookError("API signing key file is unavailable") from error
    if not secret:
        raise RunbookError("API signing key file is empty")
    return signing_key_bytes(secret)


def mint_service_token(signing_key: bytes, now: int | None = None) -> str:
    issued = int(time.time() if now is None else now)
    header = {"alg": "HS256", "typ": "JWT"}
    claims = {
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "sub": "mcp-runbook-executor",
        "email": "mcp-runbook-executor@korenet.cloud",
        "role": "tenant_provisioner",
        "roles": ["tenant_provisioner"],
        "iat": issued,
        "nbf": issued,
        "exp": issued + JWT_TTL_SECONDS,
        "jti": uuid.uuid4().hex,
    }
    signing_input = ".".join(
        (
            b64url(json.dumps(header, separators=(",", ":"), sort_keys=True).encode()),
            b64url(json.dumps(claims, separators=(",", ":"), sort_keys=True).encode()),
        )
    )
    signature = hmac.new(
        signing_key,
        signing_input.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{signing_input}.{b64url(signature)}"


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "tenant.provisioning",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "prologis-tenant-provision-runbook",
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


def validate_parameters(parameters: dict[str, Any]) -> str:
    fixed_values = {
        "applicationId": APPLICATION_ID,
        "institutionName": INSTITUTION_NAME,
        "bankSlug": BANK_SLUG,
        "operatorEmail": OPERATOR_EMAIL,
    }
    for name, expected in fixed_values.items():
        if parameters.get(name) != expected:
            raise RunbookError(f"{name} is outside the fixed Prologis allow-list")
    execution_intent = parameters.get("executionIntentObject")
    if not isinstance(execution_intent, dict) or not execution_intent:
        raise RunbookError("executionIntentObject must be a non-empty object")
    api_base_url = parameters.get("apiBaseUrl", DEFAULT_API_BASE_URL)
    if api_base_url not in ALLOWED_API_BASE_URLS:
        raise RunbookError("apiBaseUrl is outside the fixed allow-list")
    return api_base_url.rstrip("/")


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


def verify_tenant(tenant: dict[str, Any]) -> None:
    expected = {
        "applicationId": APPLICATION_ID,
        "institutionName": INSTITUTION_NAME,
        "bankSlug": BANK_SLUG,
        "operatorEmail": OPERATOR_EMAIL,
        "primaryDomain": PRIMARY_DOMAIN,
        "adminDomain": ADMIN_DOMAIN,
    }
    mismatches = [name for name, value in expected.items() if tenant.get(name) != value]
    if mismatches:
        raise RunbookError(
            "Persisted tenant verification failed for: " + ", ".join(mismatches)
        )


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")

    parameters = load_parameters()
    api_base_url = validate_parameters(parameters)
    if parameters.get("execute") is not True:
        emit(
            "LOW",
            "Prologis tenant provisioning dry-run completed",
            mode="DRY_RUN",
            applicationId=APPLICATION_ID,
            institutionName=INSTITUTION_NAME,
            bankSlug=BANK_SLUG,
            operatorEmail=OPERATOR_EMAIL,
            primaryDomain=PRIMARY_DOMAIN,
            adminDomain=ADMIN_DOMAIN,
        )
        return 0

    token = mint_service_token(load_signing_key())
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
            "operatorEmail": OPERATOR_EMAIL,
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
    verify_tenant(persisted)
    emit(
        "LOW",
        "Prologis tenant provisioned and verified",
        mode="EXECUTE",
        tenantId=tenant_id,
        changed=provisioned.get("status") == "provisioning",
        primaryDomain=PRIMARY_DOMAIN,
        adminDomain=ADMIN_DOMAIN,
        operatorEmail=OPERATOR_EMAIL,
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit("CRITICAL", "Prologis tenant provisioning refused", error=str(error))
        raise SystemExit(2) from error
