"""Dedicated KoreKYC registration adapter for the governed executor."""

from __future__ import annotations

import base64
import json
import os
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

RUNBOOK_ID = "RB-KOREKYC-ENTRA-REGISTRATION-001"
CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
WEB_CALLBACK = "https://onboarding.korenet.cloud/auth/callback"
NATIVE_CALLBACK = "cloud.korenet.korekyc://callback"
ACTION = "REGISTER_DEDICATED_KOREKYC_APPLICATIONS"
NAMES = {"api": "KoreKYC API", "client": "KoreKYC Web and Android"}
SCOPE_ID = str(uuid5(NAMESPACE_URL, f"{RUNBOOK_ID}/Kyc.Access"))
ROLE_IDS = {
    role: str(uuid5(NAMESPACE_URL, f"{RUNBOOK_ID}/{role}"))
    for role in ("Kyc.Applicant", "Kyc.Reviewer")
}


class RunbookError(RuntimeError):
    """Refusal requiring executor audit and operator review."""


def validate_parameters(parameters: dict) -> None:
    required = {"tenantId", "provisioningId", "executionIntentObject"}
    if not isinstance(parameters, dict) or not required <= parameters.keys():
        raise RunbookError("Missing required parameters")
    if parameters.keys() - (required | {"execute"}):
        raise RunbookError("Unexpected parameters")
    if parameters["tenantId"] != TENANT_ID:
        raise RunbookError("Tenant is outside the fixed scope")
    try:
        if str(UUID(parameters["provisioningId"])) != parameters["provisioningId"]:
            raise ValueError("Non-canonical UUID")
    except (TypeError, ValueError, AttributeError) as error:
        raise RunbookError("provisioningId must be a canonical UUID") from error
    if type(parameters.get("execute", False)) is not bool:
        raise RunbookError("execute must be a boolean")
    expected = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": ACTION,
        "verificationOnly": False,
    }
    intent = parameters["executionIntentObject"]
    if (
        not isinstance(intent, dict)
        or intent.keys() != expected.keys()
        or not matches(intent, expected)
    ):
        raise RunbookError(
            "Execution intent must exactly match registration-only scope"
        )


def application_body(kind: str, marker: str, api_app_id: str | None = None) -> dict:
    body = {
        "displayName": NAMES[kind],
        "signInAudience": "AzureADMyOrg",
        "tags": [marker],
        "passwordCredentials": [],
        "keyCredentials": [],
        "web": {
            "redirectUris": [],
            "implicitGrantSettings": {
                "enableAccessTokenIssuance": False,
                "enableIdTokenIssuance": False,
            },
        },
        "spa": {"redirectUris": []},
        "publicClient": {"redirectUris": []},
        "requiredResourceAccess": [],
        "appRoles": [],
    }
    if kind == "api":
        body["api"] = {
            "requestedAccessTokenVersion": 2,
            "preAuthorizedApplications": [],
            "oauth2PermissionScopes": [
                {
                    "id": SCOPE_ID,
                    "value": "Kyc.Access",
                    "type": "Admin",
                    "isEnabled": True,
                    "adminConsentDisplayName": "Access KoreKYC as the signed-in user",
                    "adminConsentDescription": "Use KoreKYC with the signed-in user's assigned role.",
                }
            ],
        }
        body["appRoles"] = [
            {
                "id": role_id,
                "value": role,
                "displayName": role,
                "description": f"Dedicated {role} human access",
                "allowedMemberTypes": ["User"],
                "isEnabled": True,
            }
            for role, role_id in ROLE_IDS.items()
        ]
    else:
        if api_app_id is None or str(UUID(api_app_id)) != api_app_id:
            raise RunbookError("Verified API appId is required for the public client")
        body["spa"]["redirectUris"] = [WEB_CALLBACK]
        body["publicClient"]["redirectUris"] = [NATIVE_CALLBACK]
        body["requiredResourceAccess"] = [
            {
                "resourceAppId": api_app_id,
                "resourceAccess": [{"id": SCOPE_ID, "type": "Scope"}],
            }
        ]
    return body


def emit(correlation_id: str, event: str, severity: str = "LOW", **details) -> None:
    print(
        json.dumps(
            {
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "source": "korekyc-entra-registration",
                "eventType": event,
                "runbookId": RUNBOOK_ID,
                "severity": severity,
                **details,
            },
            sort_keys=True,
        ),
        flush=True,
    )


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Graph:
    def __init__(self, token: str, correlation_id: str):
        self.token = token
        self.correlation_id = correlation_id
        self.opener = urllib.request.build_opener(NoRedirect())

    def request(self, method: str, route: str, body: dict | None = None) -> dict:
        if not route.startswith(
            ("/applications", "/servicePrincipals", "/oauth2PermissionGrants")
        ):
            raise RunbookError("Graph route outside registration scope")
        request = urllib.request.Request(
            "https://graph.microsoft.com/v1.0" + route,
            data=None if body is None else json.dumps(body).encode(),
            method=method,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "client-request-id": self.correlation_id,
            },
        )
        try:
            with self.opener.open(request, timeout=30) as response:
                data = response.read(1024 * 1024 + 1)
                if len(data) > 1024 * 1024:
                    raise RunbookError("Graph response exceeds bounded size")
                result = json.loads(data) if data else {}
                if not isinstance(result, dict):
                    raise RunbookError("Malformed Graph response")
                return result
        except urllib.error.HTTPError as error:
            error.close()
            raise RunbookError(
                f"Graph HTTP {error.code}; reconcile any pending write"
            ) from None
        except (
            urllib.error.URLError,
            TimeoutError,
            json.JSONDecodeError,
            UnicodeError,
        ):
            raise RunbookError(
                "Graph request failed; reconcile any pending write"
            ) from None

    def collection(self, route: str) -> list[dict]:
        rows = []
        visited = set()
        for _page in range(20):
            if route in visited:
                raise RunbookError("Repeated Graph pagination link")
            visited.add(route)
            response = self.request("GET", route)
            values = response.get("value")
            if not isinstance(values, list) or not all(
                isinstance(value, dict) for value in values
            ):
                raise RunbookError("Malformed Graph collection")
            rows.extend(values)
            next_link = response.get("@odata.nextLink")
            if not next_link:
                return rows
            prefix = "https://graph.microsoft.com/v1.0/"
            if not isinstance(next_link, str) or not next_link.startswith(prefix):
                raise RunbookError("Untrusted Graph pagination link")
            route = "/" + next_link[len(prefix) :]
        raise RunbookError("Graph pagination limit exceeded")


def acquire_token() -> str:
    from azure.identity import DefaultAzureCredential

    if os.getenv("AZURE_TENANT_ID") != TENANT_ID:
        raise RunbookError("Executor AZURE_TENANT_ID must match the approved tenant")
    with DefaultAzureCredential(
        exclude_interactive_browser_credential=True
    ) as credential:
        token = credential.get_token(
            "https://graph.microsoft.com/.default", tenant_id=TENANT_ID
        ).token
    try:
        payload = token.split(".")[1]
        claims = json.loads(
            base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        )
        if claims["tid"] != TENANT_ID or claims["aud"] not in (
            "https://graph.microsoft.com",
            "00000003-0000-0000-c000-000000000000",
        ):
            raise ValueError("Wrong token context")
    except (ValueError, KeyError, IndexError, TypeError):
        raise RunbookError(
            "SDK token context does not match Graph and the approved tenant"
        ) from None
    return token


@contextmanager
def journal(directory: Path, provisioning_id: str):
    if (
        not directory.is_absolute()
        or not directory.is_dir()
        or directory.resolve() != directory
    ):
        raise RunbookError(
            "A provisioned absolute, non-symlink state directory is required"
        )
    for name in ("korekyc-lock.sqlite", "korekyc-registration.sqlite"):
        if (directory / name).is_symlink():
            raise RunbookError("Symlink journal refused")
    lock = sqlite3.connect(directory / "korekyc-lock.sqlite", timeout=0)
    state = None
    try:
        lock.execute("BEGIN IMMEDIATE")
        state = sqlite3.connect(directory / "korekyc-registration.sqlite")
        state.execute("PRAGMA synchronous=FULL")
        state.execute(
            "CREATE TABLE IF NOT EXISTS checkpoint (name TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )
        existing = state.execute(
            "SELECT value FROM checkpoint WHERE name = ?", ("provisioningId",)
        ).fetchone()
        if existing and json.loads(existing[0]) != provisioning_id:
            raise RunbookError("Journal belongs to a different provisioning intent")
        save(state, "provisioningId", provisioning_id)
        yield state
    except sqlite3.Error:
        raise RunbookError("Durable journal unavailable, busy or corrupt") from None
    finally:
        if state is not None:
            state.close()
        lock.close()


def load(state, name: str):
    record = state.execute(
        "SELECT value FROM checkpoint WHERE name = ?", (name,)
    ).fetchone()
    return json.loads(record[0]) if record else None


def save(state, name: str, value) -> None:
    state.execute(
        "INSERT INTO checkpoint(name, value) VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET value=excluded.value",
        (name, json.dumps(value, sort_keys=True)),
    )
    state.commit()


def object_id(value: dict, field: str = "id") -> str:
    identifier = value.get(field)
    try:
        if str(UUID(identifier)) != identifier:
            raise ValueError("Non-canonical identifier")
    except (ValueError, TypeError, AttributeError):
        raise RunbookError("Graph returned an invalid object identifier") from None
    return identifier


def matches(actual, expected) -> bool:
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            key in actual and matches(actual[key], value)
            for key, value in expected.items()
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(
                any(matches(item, wanted) for item in actual) for wanted in expected
            )
        )
    return type(actual) is type(expected) and actual == expected


def verify_application(actual: dict, expected: dict) -> None:
    object_id(actual)
    object_id(actual, "appId")
    if not matches(actual, expected) or actual.get("isFallbackPublicClient") not in (
        None,
        False,
    ):
        raise RunbookError("Application metadata differs from the dedicated contract")
    if "api" not in expected and any(
        actual.get("api", {}).get(key)
        for key in ("oauth2PermissionScopes", "preAuthorizedApplications")
    ):
        raise RunbookError("Public client exposes unexpected permissions")


APP_SELECT = "id,appId,displayName,signInAudience,tags,passwordCredentials,keyCredentials,web,spa,publicClient,requiredResourceAccess,appRoles,api,identifierUris,isFallbackPublicClient"
SP_SELECT = "id,appId,appOwnerOrganizationId,servicePrincipalType,tags,accountEnabled,appRoleAssignmentRequired,passwordCredentials,keyCredentials"


def lookup(graph, collection: str, expression: str, fields: str) -> list[dict]:
    query = urllib.parse.urlencode({"$filter": expression, "$select": fields})
    return graph.collection(f"/{collection}?{query}")


def ensure_created(
    graph,
    state,
    stage: str,
    collection: str,
    expression: str,
    fields: str,
    body: dict,
    marker: str,
    correlation_id: str,
) -> dict:
    prior = load(state, stage)
    found = lookup(graph, collection, expression, fields)
    if found:
        if len(found) != 1 or not prior or marker not in found[0].get("tags", []):
            raise RunbookError("Ambiguous or unowned pre-existing registration")
        candidate = found[0]
        identifier = object_id(candidate)
        if prior.get("id") not in (None, identifier):
            raise RunbookError("Journal object identity changed")
    else:
        if prior:
            raise RunbookError("Prior create outcome unresolved; refusing another POST")
        save(state, stage, {"status": "PENDING", "id": None})
        emit(correlation_id, "korekyc.registration.write_pending", stage=stage)
        candidate = graph.request("POST", f"/{collection}", body)
        identifier = object_id(candidate)
    save(state, stage, {"status": "READBACK_REQUIRED", "id": identifier})
    actual = graph.request("GET", f"/{collection}/{identifier}?$select={fields}")
    if object_id(actual) != identifier or not matches(actual, body):
        raise RunbookError("Created object failed independent read-back")
    save(state, stage, {"status": "VERIFIED", "id": identifier})
    emit(
        correlation_id,
        "korekyc.registration.object_verified",
        stage=stage,
        objectId=identifier,
    )
    return actual


def provision(graph, state, provisioning_id: str, correlation_id: str) -> dict:
    marker = f"{RUNBOOK_ID}:{provisioning_id}"
    applications = {}
    for kind in ("api", "client"):
        api_id = applications.get("api", {}).get("appId")
        expected = application_body(kind, marker, api_id)
        application = ensure_created(
            graph,
            state,
            kind,
            "applications",
            f"displayName eq '{NAMES[kind]}'",
            APP_SELECT,
            expected,
            marker,
            correlation_id,
        )
        verify_application(application, expected)
        app_id = object_id(application, "appId")
        expected_uris = [f"api://{app_id}"] if kind == "api" else []
        if application.get("identifierUris") != expected_uris:
            if (
                kind != "api"
                or application.get("identifierUris") != []
                or load(state, "api-uri")
            ):
                raise RunbookError("Unexpected API identifier URI or unresolved PATCH")
            save(state, "api-uri", {"status": "PENDING"})
            identifier = object_id(application)
            graph.request(
                "PATCH",
                f"/applications/{identifier}",
                {"identifierUris": expected_uris},
            )
            application = graph.request(
                "GET", f"/applications/{identifier}?$select={APP_SELECT}"
            )
            verify_application(application, expected)
            if (
                application.get("identifierUris") != expected_uris
                or application.get("appId") != app_id
                or object_id(application) != identifier
            ):
                raise RunbookError("API URI read-back failed")
        if kind == "api":
            save(state, "api-uri", {"status": "VERIFIED"})
        applications[kind] = application
        principal = ensure_created(
            graph,
            state,
            f"{kind}-sp",
            "servicePrincipals",
            f"appId eq '{app_id}'",
            SP_SELECT,
            {
                "appId": app_id,
                "tags": [marker],
                "accountEnabled": False,
                "appRoleAssignmentRequired": True,
            },
            marker,
            correlation_id,
        )
        if (
            principal.get("appOwnerOrganizationId") != TENANT_ID
            or principal.get("servicePrincipalType") != "Application"
        ):
            raise RunbookError("Enterprise application tenant/type mismatch")
        if principal.get("passwordCredentials") or principal.get("keyCredentials"):
            raise RunbookError("Unexpected enterprise application credentials")
        principal_id = object_id(principal)
        for route in (
            f"/servicePrincipals/{principal_id}/appRoleAssignments",
            f"/servicePrincipals/{principal_id}/appRoleAssignedTo",
        ):
            if graph.collection(route + "?$select=id"):
                raise RunbookError(
                    "Assignments exist outside the registration-only scope"
                )
        if lookup(
            graph, "oauth2PermissionGrants", f"clientId eq '{principal_id}'", "id"
        ):
            raise RunbookError(
                "Consent grants exist outside the registration-only scope"
            )
    result = {
        "status": "REGISTERED_ACCESS_DISABLED",
        "tenantId": TENANT_ID,
        "apiAppId": object_id(applications["api"], "appId"),
        "publicClientAppId": object_id(applications["client"], "appId"),
        "scope": f"api://{applications['api']['appId']}/Kyc.Access",
        "apiAudience": applications["api"]["appId"],
        "assignmentsPerformed": False,
        "consentGranted": False,
        "deploymentPerformed": False,
    }
    save(state, "result", result)
    emit(correlation_id, "korekyc.registration.completed", result=result)
    return result


def main() -> int:
    if (
        os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID
        or os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION
    ):
        raise RunbookError(
            "Governed executor runbook context and exact confirmation are required"
        )
    if os.getenv("RUNBOOK_DISABLE_KOREKYC_ENTRA_REGISTRATION", "true") != "false":
        raise RunbookError("KoreKYC registration is disabled by default")
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    if str(UUID(correlation_id)) != correlation_id:
        raise RunbookError("Canonical correlationId is required")
    parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    validate_parameters(parameters)
    configured_directory = os.getenv("KOREKYC_REGISTRATION_STATE_DIRECTORY", "")
    if parameters.get("execute") is True and not configured_directory:
        raise RunbookError("Durable KOREKYC_REGISTRATION_STATE_DIRECTORY is required")
    graph = Graph(acquire_token(), correlation_id)
    if parameters.get("execute") is not True:
        existing = {
            kind: lookup(
                graph,
                "applications",
                f"displayName eq '{name}'",
                "id,appId,displayName",
            )
            for kind, name in NAMES.items()
        }
        emit(
            correlation_id,
            "korekyc.registration.dry_run",
            mode="DRY_RUN",
            existing=existing,
            ownershipVerified=False,
            writesPerformed=False,
        )
        return 0
    with journal(Path(configured_directory), parameters["provisioningId"]) as state:
        provision(graph, state, parameters["provisioningId"], correlation_id)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        emit(
            os.getenv("KORENET_CORRELATION_ID", "unknown"),
            "korekyc.registration.failed",
            "HIGH",
            error=(
                str(error) if isinstance(error, RunbookError) else type(error).__name__
            ),
            topic="korenet-infrastructure-errors",
            reconciliationRequired=True,
        )
        raise SystemExit(2) from None
