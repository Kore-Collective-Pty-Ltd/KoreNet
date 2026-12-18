"""Fixed Emirates Islamic tenant-record and private artifact workflows for the gated executor."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import urllib.error
import urllib.request
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path


TENANT_RUNBOOK = "RB-EIB-TENANT-PROVISION-001"
PACK_RUNBOOK = "RB-EIB-WELCOME-PUBLISH-001"
API_BASE = "https://api.korenet.cloud/api/tenants"
TOKEN_SCOPE = "api://korenet-production/.default"
PACK_NAME = "KoreNation_EmiratesIslamic_Welcome_Pack_20261111T211934Z.zip"
PACK_SHA256 = "489e2995ba90f875c7d51333cd1e8a44ddac514693e5423257698e3ec4c4d025"
PACK_PATH = Path(__file__).resolve().parents[1] / "deliverables" / "emirates-islamic" / PACK_NAME
MAX_PACK_BYTES = 20 * 1024 * 1024
FIXED_TENANT = {"applicationId": "TENANT-EIB", "institutionName": "Emirates Islamic Bank PJSC",
                "bankSlug": "eib", "operatorEmail": "EIB@korenet.cloud"}


class RunbookError(RuntimeError):
    pass


def validate_parameters(runbook_id: str, parameters: dict) -> dict:
    if runbook_id not in {TENANT_RUNBOOK, PACK_RUNBOOK} or not isinstance(parameters, dict):
        raise RunbookError("Unsupported workflow or parameters")
    required = {"applicationId", "institutionName", "bankSlug", "operatorEmail", "environment", "executionIntentObject"}
    if runbook_id == PACK_RUNBOOK:
        required |= {"tenantId", "packSha256", "storageAccount", "container"}
    if not required <= parameters.keys() or parameters.keys() - required - {"execute"}:
        raise RunbookError("Missing or unsupported parameters; financial and credential values are forbidden")
    if any(parameters.get(name) != value for name, value in FIXED_TENANT.items()):
        raise RunbookError("Tenant parameters are outside the Emirates Islamic allow-list")
    if parameters["environment"] != "production" or type(parameters.get("execute", False)) is not bool:
        raise RunbookError("Production environment and a boolean execute are required")
    action = "PROVISION_TENANT_RECORD" if runbook_id == TENANT_RUNBOOK else "PUBLISH_PRIVATE_WELCOME_PACK"
    if parameters["executionIntentObject"] != {"runbookId": runbook_id, "requestedAction": action}:
        raise RunbookError("Execution intent does not match this workflow")
    if runbook_id == PACK_RUNBOOK:
        if not re.fullmatch(r"TNT-[a-fA-F0-9]{28}", str(parameters["tenantId"])):
            raise RunbookError("tenantId must be the persisted Emirates Islamic tenant identifier")
        if parameters["packSha256"] != PACK_SHA256:
            raise RunbookError("Only the reviewed immutable welcome release may be published")
        account = parameters["storageAccount"]
        if not isinstance(account, str) or not re.fullmatch(r"[a-z0-9]{3,24}", account):
            raise RunbookError("storageAccount must be an Azure account name, not a URL or credential")
        if parameters["container"] != "eib-onboarding":
            raise RunbookError("Only the private eib-onboarding container is supported")
    return parameters


def verify_tenant(tenant: dict, tenant_id: str | None = None) -> str:
    if not isinstance(tenant, dict):
        raise RunbookError("Tenant API returned a non-object")
    expected = {**FIXED_TENANT, "primaryDomain": "eib.korenet.cloud", "adminDomain": "eibadmin.korenet.cloud"}
    if any(tenant.get(name) != value for name, value in expected.items()):
        raise RunbookError("Persisted tenant identity, operator or proposed domains do not match Emirates Islamic")
    actual_id = tenant.get("tenantId")
    if not isinstance(actual_id, str) or not re.fullmatch(r"TNT-[a-fA-F0-9]{28}", actual_id):
        raise RunbookError("Tenant API returned an invalid tenant identifier")
    if tenant_id is not None and tenant_id != actual_id:
        raise RunbookError("Tenant read-back returned a different identifier")
    if tenant.get("status") not in {"provisioning", "active"}:
        raise RunbookError("Tenant record is not in an eligible state")
    return actual_id


def pack_bytes() -> bytes:
    if PACK_PATH.stat().st_size > MAX_PACK_BYTES:
        raise RunbookError("Pack exceeds the publication size limit")
    data = PACK_PATH.read_bytes()
    if hashlib.sha256(data).hexdigest() != PACK_SHA256:
        raise RunbookError("Pack content differs from the reviewed release")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or len(names) > 100:
            raise RunbookError("Invalid pack inventory")
        if sum(item.file_size for item in archive.infolist()) > 100 * 1024 * 1024:
            raise RunbookError("Expanded pack exceeds the validation limit")
        manifest = json.loads(archive.read("manifest.json"))
        records = manifest["files"]
        if len(records) != len({item["path"] for item in records}):
            raise RunbookError("Duplicate manifest entries")
        if set(names) != {"manifest.json", *(item["path"] for item in records)}:
            raise RunbookError("Pack inventory does not match its manifest")
        for item in records:
            name = item["path"]
            if name.startswith("/") or ".." in name.split("/") or "\\" in name or ":" in name:
                raise RunbookError("Unsafe pack member")
            member = archive.read(name)
            if len(member) != item["bytes"] or hashlib.sha256(member).hexdigest() != item["sha256"]:
                raise RunbookError("Pack member integrity failure")
    return data


def outcome(runbook_id: str, **details: object) -> dict:
    return {"eventType": "eib.onboarding.workflow", "timestampUtc": datetime.now(timezone.utc).isoformat(),
            "source": "eib-onboarding-runbook", "correlationId": os.environ.get("KORENET_CORRELATION_ID"),
            "causationId": os.environ.get("KORENET_CORRELATION_ID"), "runbookId": runbook_id,
            "severity": "INFO", "movesMoney": False, "vaultsCreated": False, "tokensIssued": False,
            "ledgerMerged": False, "m365UserCreated": False, "gatewayDeployed": False,
            "certificatesIssued": False, "tenantActivated": False, **details}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        raise RunbookError("Tenant API redirects are forbidden")


class TenantApi:
    def __init__(self, credential):
        self.credential = credential

    def request(self, method: str, suffix: str = "", body: dict | None = None) -> dict:
        if (method, suffix) != ("POST", "/provision") and not (method == "GET" and (suffix == "" or re.fullmatch(r"/TNT-[a-fA-F0-9]{28}", suffix))):
            raise RunbookError("Unsupported tenant API operation")
        token = self.credential.get_token(TOKEN_SCOPE).token
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(API_BASE + suffix, data=data, method=method,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Accept": "application/json",
                     "X-Correlation-ID": os.environ["KORENET_CORRELATION_ID"], "X-Source": "mcp-runbook-executor"})
        try:
            with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
                payload = response.read(2 * 1024 * 1024 + 1)
                if len(payload) > 2 * 1024 * 1024:
                    raise RunbookError("Tenant API response exceeds the limit")
                return json.loads(payload)
        except urllib.error.HTTPError as error:
            raise RunbookError(f"Tenant API HTTP {error.code}; no write retry was attempted") from error
        except urllib.error.URLError as error:
            raise RunbookError("Tenant API transport failed; independently inspect state before retrying") from error


def provision_record(api: TenantApi) -> dict:
    inventory = api.request("GET")
    if not isinstance(inventory, dict) or not isinstance(inventory.get("tenants"), list):
        raise RunbookError("Tenant inventory is malformed")
    if any(not isinstance(tenant, dict) for tenant in inventory["tenants"]):
        raise RunbookError("Tenant inventory contains malformed records")
    candidates = [tenant for tenant in inventory["tenants"] if
                  (tenant.get("applicationId") == FIXED_TENANT["applicationId"] or tenant.get("bankSlug") == "eib"
                   or tenant.get("primaryDomain") == "eib.korenet.cloud"
                   or tenant.get("adminDomain") == "eibadmin.korenet.cloud")]
    if len(candidates) > 1:
        raise RunbookError("Conflicting Emirates Islamic tenant records require independent repair")
    if candidates:
        tenant_id = verify_tenant(candidates[0])
        created = False
    else:
        response = api.request("POST", "/provision", FIXED_TENANT)
        if not isinstance(response, dict) or response.get("success") is not True:
            raise RunbookError("Tenant creation response did not confirm success")
        tenant_id = response.get("tenantId")
        if not isinstance(tenant_id, str) or not re.fullmatch(r"TNT-[a-fA-F0-9]{28}", tenant_id):
            raise RunbookError("Tenant creation response has no valid identifier")
        created = True
    persisted = api.request("GET", "/" + tenant_id)
    verify_tenant(persisted, tenant_id)
    return {"tenantId": tenant_id, "provisionSubmittedThisAttempt": created, "recordStatus": persisted["status"],
            "verification": "PERSISTED_RECORD_ONLY", "domainDeploymentVerified": False}


def publish_pack(api: TenantApi, container, parameters: dict, data: bytes) -> dict:
    tenant_id = verify_tenant(api.request("GET", "/" + parameters["tenantId"]), parameters["tenantId"])
    properties = container.get_container_properties()
    if "public_access" not in properties or properties["public_access"] is not None:
        raise RunbookError("Publication requires an existing private container")
    name = f"{tenant_id}/{PACK_SHA256}/{PACK_NAME}"
    blob = container.get_blob_client(name)
    from azure.core.exceptions import ResourceExistsError
    from azure.storage.blob import ContentSettings

    created = False
    if not blob.exists():
        try:
            blob.upload_blob(data, overwrite=False, metadata={"tenant": "eib", "sha256": PACK_SHA256},
                             content_settings=ContentSettings(content_type="application/zip"))
            created = True
        except ResourceExistsError:
            created = False
    properties = blob.get_blob_properties()
    if properties.size != len(data) or properties.metadata != {"tenant": "eib", "sha256": PACK_SHA256}:
        raise RunbookError("Existing or uploaded object does not match the reviewed release; it was not overwritten")
    digest = hashlib.sha256()
    received = 0
    for chunk in blob.download_blob().chunks():
        received += len(chunk)
        if received > MAX_PACK_BYTES:
            raise RunbookError("Published object exceeds read-back limit")
        digest.update(chunk)
    if received != len(data) or digest.hexdigest() != PACK_SHA256:
        raise RunbookError("Published object read-back failed; retained for investigation, not declared released")
    privacy = container.get_container_properties()
    if "public_access" not in privacy or privacy["public_access"] is not None:
        raise RunbookError("Container privacy changed during publication")
    return {"tenantId": tenant_id, "blobName": name, "packSha256": PACK_SHA256,
            "blobCreatedThisAttempt": created, "verification": "PRIVATE_BLOB_READBACK",
            "recipientAccessGranted": False, "publicUrlCreated": False}


def main() -> int:
    runbook_id = os.environ.get("KORENET_RUNBOOK_ID", "")
    if runbook_id not in {TENANT_RUNBOOK, PACK_RUNBOOK}:
        raise RunbookError("This handler must be dispatched by the registered executor")
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != f"CONFIRM RUNBOOK EXECUTION: {runbook_id}":
        raise RunbookError("Exact runbook confirmation phrase required")
    try:
        uuid.UUID(os.environ.get("KORENET_CORRELATION_ID", ""))
    except ValueError as error:
        raise RunbookError("Valid correlationId required") from error
    parameters = validate_parameters(runbook_id, json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")))
    data = pack_bytes() if runbook_id == PACK_RUNBOOK else None
    if not parameters.get("execute", False):
        print(json.dumps(outcome(runbook_id, mode="DRY_RUN", externalStateVerified=False,
                                 packSha256=PACK_SHA256 if data else None)))
        return 0
    from azure.identity import DefaultAzureCredential

    with DefaultAzureCredential() as credential:
        api = TenantApi(credential)
        if runbook_id == TENANT_RUNBOOK:
            result = provision_record(api)
        else:
            account = os.environ.get("EIB_WELCOME_STORAGE_ACCOUNT")
            if not account or parameters["storageAccount"] != account:
                raise RunbookError("Storage destination has not been bound by the deployment operator")
            from azure.storage.blob import ContainerClient

            with ContainerClient(f"https://{account}.blob.core.windows.net", "eib-onboarding", credential=credential,
                                 connection_timeout=10, read_timeout=60, retry_total=0) as container:
                result = publish_pack(api, container, parameters, data)
    print(json.dumps(outcome(runbook_id, mode="EXECUTE", **result)))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(json.dumps(outcome(os.environ.get("KORENET_RUNBOOK_ID", "UNKNOWN"), severity="ERROR",
                                 status="FAILED", errorType=type(error).__name__,
                                 message="Emirates Islamic workflow failed; inspect redacted executor evidence and persisted state before retrying",
                                 reason=str(error) if isinstance(error, RunbookError) else "External dependency or malformed input; raw exception details withheld",
                                 recovery="NO_AUTOMATIC_DELETE_OR_FINANCIAL_ROLLBACK",
                                 errorDelivery="EXECUTOR_FAILURE_AUDIT_AND_TEAMS")))
        raise SystemExit(2) from None
