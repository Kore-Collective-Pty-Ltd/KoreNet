#!/usr/bin/env python3
"""Provision the dedicated Standard Bank credential identity and per-secret RBAC.

Creates or verifies exactly one user-assigned managed identity, one federated
identity credential, and one role assignment per named Key Vault secret. It
never grants vault-wide access, never reads or writes a credential value, never
arms a rail, and never deploys the API.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any

RUNBOOK_ID = "RB-STANDARDBANK-CREDENTIAL-IDENTITY-PROVISION-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "PROVISION_STANDARDBANK_CREDENTIAL_IDENTITY"

ARM_ROOT = "https://management.azure.com"
IDENTITY_API = "2023-01-31"
ROLE_API = "2022-04-01"
GROUP_API = "2021-04-01"

# Only least-privilege Key Vault data-plane roles. Administrator/Contributor/Owner
# are deliberately absent so this runbook cannot escalate.
ALLOWED_ROLE_DEFINITION_IDS = {
    "4633458b-17de-408a-b874-0445c86b69e6": "Key Vault Secrets User",
    "b86a8fe4-44ce-4948-aee5-eccb2c155cd7": "Key Vault Secrets Officer",
}

IDENTITY_NAME_PATTERN = re.compile(r"^id-korenet-standardbank-[a-z0-9-]+$")
SECRET_NAME_PATTERN = re.compile(r"^STANDARD-BANK-[A-Z0-9-]+$")
SUBJECT_PATTERN = re.compile(r"^system:serviceaccount:[a-z0-9-]+:[a-z0-9-]+$")
VAULT_ID_PATTERN = re.compile(
    r"^/subscriptions/(?P<sub>[0-9a-fA-F-]{36})/resourceGroups/(?P<rg>[^/]+)"
    r"/providers/Microsoft\.KeyVault/vaults/(?P<vault>[^/]+)$"
)


class RunbookError(RuntimeError):
    """Fail-closed provisioning error."""


def emit(severity: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": "standardbank.credential_identity_provision",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "standardbank-credential-identity-provision-runbook",
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "runbookId": RUNBOOK_ID,
                "severity": severity,
                "movesMoney": False,
                "setsCustomerVisible": False,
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


def _require_str(parameters: dict[str, Any], key: str) -> str:
    value = parameters.get(key)
    if not isinstance(value, str) or not value.strip():
        raise RunbookError(f"{key} must be a non-empty string")
    return value.strip()


def validate_parameters(parameters: dict[str, Any]) -> dict[str, Any]:
    """Reject anything outside the least-privilege envelope before any ARM call."""
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict) or not intent:
        raise RunbookError("executionIntentObject must be a non-empty object")
    if intent.get("runbookId") != RUNBOOK_ID:
        raise RunbookError(
            "executionIntentObject.runbookId does not match this handler"
        )
    if intent.get("requestedAction") != REQUESTED_ACTION:
        raise RunbookError(
            f"executionIntentObject.requestedAction must be {REQUESTED_ACTION}"
        )
    if intent.get("verificationOnly") is True:
        raise RunbookError("verificationOnly intents must not reach this handler")

    subscription_id = _require_str(parameters, "subscriptionId")
    tenant_id = _require_str(parameters, "tenantId")
    resource_group = _require_str(parameters, "resourceGroup")
    identity_name = _require_str(parameters, "identityName")
    vault_resource_id = _require_str(parameters, "vaultResourceId")
    oidc_issuer = _require_str(parameters, "oidcIssuer")
    subject = _require_str(parameters, "subject")
    federated_name = _require_str(parameters, "federatedCredentialName")
    role_definition_id = _require_str(parameters, "roleDefinitionId")

    if not IDENTITY_NAME_PATTERN.match(identity_name):
        raise RunbookError(
            "identityName must be a dedicated id-korenet-standardbank-* identity; "
            "reusing a shared identity is refused"
        )
    if not SUBJECT_PATTERN.match(subject):
        raise RunbookError("subject must be system:serviceaccount:<namespace>:<name>")
    if not oidc_issuer.startswith("https://"):
        raise RunbookError("oidcIssuer must be an https URL")

    vault_match = VAULT_ID_PATTERN.match(vault_resource_id)
    if not vault_match:
        raise RunbookError("vaultResourceId must be a Microsoft.KeyVault/vaults id")
    if vault_match.group("sub").lower() != subscription_id.lower():
        raise RunbookError("vaultResourceId belongs to a different subscription")

    role_guid = role_definition_id.rstrip("/").rsplit("/", 1)[-1].lower()
    if role_guid not in ALLOWED_ROLE_DEFINITION_IDS:
        raise RunbookError(
            "roleDefinitionId is outside the allow-list; only Key Vault Secrets "
            "User/Officer may be granted by this runbook"
        )

    secret_names = parameters.get("secretNames")
    if not isinstance(secret_names, list) or not secret_names:
        raise RunbookError("secretNames must be a non-empty array")
    for name in secret_names:
        if not isinstance(name, str) or not SECRET_NAME_PATTERN.match(name):
            raise RunbookError(
                f"secretName {name!r} is outside the STANDARD-BANK-* allow-list"
            )
    if len(set(secret_names)) != len(secret_names):
        raise RunbookError("secretNames contains duplicates")

    return {
        "subscriptionId": subscription_id,
        "tenantId": tenant_id,
        "resourceGroup": resource_group,
        "identityName": identity_name,
        "vaultResourceId": vault_resource_id,
        "oidcIssuer": oidc_issuer,
        "subject": subject,
        "federatedCredentialName": federated_name,
        "roleDefinitionId": role_definition_id,
        "roleGuid": role_guid,
        "roleName": ALLOWED_ROLE_DEFINITION_IDS[role_guid],
        "secretNames": list(secret_names),
        "location": parameters.get("location"),
        "execute": parameters.get("execute") is True,
    }


def arm_token() -> str:
    try:
        from azure.identity import DefaultAzureCredential
    except ImportError as error:
        raise RunbookError("azure-identity is required") from error
    token = DefaultAzureCredential().get_token(f"{ARM_ROOT}/.default")
    if not token or not token.token:
        raise RunbookError("Failed to acquire an ARM token")
    return token.token


def arm_request(
    method: str, path: str, token: str, body: dict[str, Any] | None = None
) -> tuple[int, dict[str, Any]]:
    url = path if path.startswith("http") else f"{ARM_ROOT}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(url=url, method=method, data=data)
    request.add_header("Authorization", f"Bearer {token}")
    request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = response.read().decode("utf-8") or "{}"
            return response.status, json.loads(payload)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:400]
        if error.code == 404:
            return 404, {}
        raise RunbookError(
            f"ARM {method} {url} failed: {error.code} {detail}"
        ) from error
    except urllib.error.URLError as error:
        raise RunbookError(f"ARM {method} {url} unreachable: {error.reason}") from error


def identity_path(cfg: dict[str, Any]) -> str:
    return (
        f"/subscriptions/{cfg['subscriptionId']}/resourceGroups/{cfg['resourceGroup']}"
        f"/providers/Microsoft.ManagedIdentity/userAssignedIdentities/"
        f"{cfg['identityName']}"
    )


def resolve_location(cfg: dict[str, Any], token: str) -> str:
    if isinstance(cfg.get("location"), str) and cfg["location"].strip():
        return cfg["location"].strip()
    status, group = arm_request(
        "GET",
        f"/subscriptions/{cfg['subscriptionId']}/resourcegroups/"
        f"{cfg['resourceGroup']}?api-version={GROUP_API}",
        token,
    )
    if status == 404 or not group.get("location"):
        raise RunbookError("Could not resolve the resource group location")
    return str(group["location"])


def get_identity(cfg: dict[str, Any], token: str) -> dict[str, Any] | None:
    status, body = arm_request(
        "GET", f"{identity_path(cfg)}?api-version={IDENTITY_API}", token
    )
    return None if status == 404 else body


def create_identity(cfg: dict[str, Any], token: str, location: str) -> dict[str, Any]:
    _, body = arm_request(
        "PUT",
        f"{identity_path(cfg)}?api-version={IDENTITY_API}",
        token,
        {"location": location},
    )
    return body


def get_federated_credential(cfg: dict[str, Any], token: str) -> dict[str, Any] | None:
    status, body = arm_request(
        "GET",
        f"{identity_path(cfg)}/federatedIdentityCredentials/"
        f"{cfg['federatedCredentialName']}?api-version={IDENTITY_API}",
        token,
    )
    return None if status == 404 else body


def create_federated_credential(cfg: dict[str, Any], token: str) -> None:
    arm_request(
        "PUT",
        f"{identity_path(cfg)}/federatedIdentityCredentials/"
        f"{cfg['federatedCredentialName']}?api-version={IDENTITY_API}",
        token,
        {
            "properties": {
                "issuer": cfg["oidcIssuer"],
                "subject": cfg["subject"],
                "audiences": ["api://AzureADTokenExchange"],
            }
        },
    )


def secret_scope(cfg: dict[str, Any], secret_name: str) -> str:
    scope = f"{cfg['vaultResourceId']}/secrets/{secret_name}"
    # Defence in depth: a scope that is not per-secret must never be used.
    if not scope.endswith(f"/secrets/{secret_name}") or scope == cfg["vaultResourceId"]:
        raise RunbookError("Refusing a role-assignment scope that is not per-secret")
    return scope


def existing_assignment(
    scope: str, principal_id: str, role_guid: str, token: str
) -> bool:
    status, body = arm_request(
        "GET",
        f"{scope}/providers/Microsoft.Authorization/roleAssignments"
        f"?api-version={ROLE_API}&$filter=atScope()",
        token,
    )
    if status == 404:
        return False
    for item in body.get("value", []) or []:
        properties = item.get("properties", {}) or {}
        assigned_role = str(properties.get("roleDefinitionId", "")).rsplit("/", 1)[-1]
        if (
            str(properties.get("principalId", "")).lower() == principal_id.lower()
            and assigned_role.lower() == role_guid
        ):
            return True
    return False


def assign_role(scope: str, principal_id: str, cfg: dict[str, Any], token: str) -> None:
    arm_request(
        "PUT",
        f"{scope}/providers/Microsoft.Authorization/roleAssignments/{uuid.uuid4()}"
        f"?api-version={ROLE_API}",
        token,
        {
            "properties": {
                "roleDefinitionId": (
                    f"/subscriptions/{cfg['subscriptionId']}/providers/"
                    f"Microsoft.Authorization/roleDefinitions/{cfg['roleGuid']}"
                ),
                "principalId": principal_id,
                "principalType": "ServicePrincipal",
            }
        },
    )


def main() -> int:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise RunbookError("KORENET_RUNBOOK_ID does not match this handler")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION:
        raise RunbookError("Exact confirmation phrase is required")

    cfg = validate_parameters(load_parameters())
    token = arm_token()

    identity = get_identity(cfg, token)
    federated = get_federated_credential(cfg, token) if identity else None
    principal_id = (identity or {}).get("properties", {}).get("principalId")

    federated_matches = False
    if federated:
        properties = federated.get("properties", {}) or {}
        federated_matches = (
            properties.get("issuer") == cfg["oidcIssuer"]
            and properties.get("subject") == cfg["subject"]
        )
        if not federated_matches:
            raise RunbookError(
                "A federated credential of that name already exists with a different "
                "issuer/subject; refusing to overwrite it"
            )

    pending_scopes: list[str] = []
    for name in cfg["secretNames"]:
        scope = secret_scope(cfg, name)
        if principal_id and existing_assignment(
            scope, principal_id, cfg["roleGuid"], token
        ):
            continue
        pending_scopes.append(scope)

    if not cfg["execute"]:
        emit(
            "LOW",
            "Standard Bank credential identity provisioning dry-run completed",
            mode="DRY_RUN",
            identityExists=identity is not None,
            federatedCredentialExists=federated is not None,
            role=cfg["roleName"],
            pendingSecretScopes=len(pending_scopes),
            secretNames=cfg["secretNames"],
        )
        return 0

    location = resolve_location(cfg, token)
    if identity is None:
        identity = create_identity(cfg, token, location)
        principal_id = (identity or {}).get("properties", {}).get("principalId")
    if not isinstance(principal_id, str) or not principal_id:
        raise RunbookError("Could not resolve the identity principalId")

    if federated is None:
        create_federated_credential(cfg, token)

    granted: list[str] = []
    for name in cfg["secretNames"]:
        scope = secret_scope(cfg, name)
        if existing_assignment(scope, principal_id, cfg["roleGuid"], token):
            continue
        assign_role(scope, principal_id, cfg, token)
        granted.append(name)

    for name in cfg["secretNames"]:
        if not existing_assignment(
            secret_scope(cfg, name), principal_id, cfg["roleGuid"], token
        ):
            raise RunbookError(
                f"Post-write verification failed: no {cfg['roleName']} assignment at "
                f"the {name} scope"
            )

    emit(
        "LOW",
        "Standard Bank credential identity provisioned",
        mode="EXECUTE",
        identityName=cfg["identityName"],
        role=cfg["roleName"],
        grantedSecretScopes=granted,
        verifiedSecretScopes=cfg["secretNames"],
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RunbookError as error:
        emit(
            "CRITICAL",
            "Standard Bank credential identity provisioning refused",
            error=str(error),
        )
        raise SystemExit(2) from error
