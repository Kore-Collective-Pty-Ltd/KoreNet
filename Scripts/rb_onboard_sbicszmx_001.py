#!/usr/bin/env python3
"""RB-ONBOARD-BBVAESMM-001 — onboard Standard Bank Eswatini (SBICSZMX) shadow substrate.

Completes the governed substrate for bank-sbicszmx on
aks-korenet-banks-westeurope: verifies the agent-node, hydrates/verifies
secrets, ensures the bbva-ledger-sync Service Bus subscription, ensures the
bbva-pairing-manifest secret on the central cluster, and upserts the three
railsync.bank_agent_node registry rows with production_enabled=0.

The mTLS edge gateway (edge-bbvaesmm) is NOT deployed by this runbook: it
requires bank-issued TLS + client-CA material which does not exist yet
(forbiddenMutations: credentialValues, ingress). The script reports the
gateway as PENDING_BANK_CERTS instead of fabricating secrets.

Idempotent. Dry-run by default; pass execute=true to mutate.

Usage (under the runbook executor):
  python Scripts/rb_onboard_bbvaesmm_001.py --params-file params.json
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

RUNBOOK_ID = "RB-ONBOARD-SBICSZMX-001"
BANK = "sbicszmx"
SLUG = "standard-bank-eswatini"
BIC = "SBICSZMX"
BANK_NAME = "standard-bank-eswatini"
BANK_ID = "STANDARD_BANK_ESWATINI"
NAMESPACE = "bank-sbicszmx"
REGION = "southafricanorth"
ENVIRONMENT = "production"
AGENT_DEPLOYMENT = "standard-bank-eswatini-agent-node"
AGENT_SERVICE = "standard-bank-eswatini-agent-node"
SB_SUBSCRIPTION = "sbicszmx-ledger-sync"
SB_BANK_KEY = "SBES"  # bankId value used in the Service Bus scope rule
PAIRING_SECRET_NAME = "standard-bank-eswatini-pairing-manifest"

DEFAULT_SUBSCRIPTION_ID = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
DEFAULT_TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
AZURE_MANAGEMENT_ENDPOINT = "https://management.azure.com"
AZURE_MANAGEMENT_SCOPE = "https://management.azure.com/.default"
AKS_API_VERSION = "2024-02-01"
SQL_SCOPE = "https://database.windows.net/.default"

# Bank cluster (southafricanorth)
DEFAULT_BANK_RG = "rg-korenet-banks-southafricanorth"
DEFAULT_BANK_CLUSTER = "aks-korenet-banks-southafricanorth"
# Central cluster (akskoreneet) — hosts the korenet namespace pairing secrets
DEFAULT_CENTRAL_RG = "korenetprod"
DEFAULT_CENTRAL_CLUSTER = "akskoreneet"
CENTRAL_NAMESPACE = "korenet"
PAIRING_SECRET_KEY = "pairing-manifest.json"

PAIRING_MANIFEST = {
    "allowedCommunicationScopes": ["treasury", "ops"],
    "allowedLedgerScopes": ["settlement", "reconciliation", "nostro", "vostro"],
    "allowedMessageTypes": [
        "PAYMENT",
        "SETTLEMENT",
        "LEDGER",
        "RECONCILIATION",
        "TREASURY",
        "OPS",
        "TECHNICAL",
        "SECURITY",
        "GOVERNANCE",
        "COMPLIANCE",
    ],
    "allowedOperations": [
        "PAYMENT_INSTRUCTION",
        "DELIVERY_STATUS",
        "GPI_TRACK",
        "LEDGER_SYNC",
        "RECONCILIATION",
        "SETTLEMENT_CONFIRM",
        "INSTRUCTION_INGEST",
        "ledger_observation",
    ],
    "allowedSettlementScopes": ["swift-mx", "pacs008", "rtn", "gpi"],
    "bankNodeId": "standard-bank-eswatini",
    "bankTenantId": "SBICSZMX-TENANT",
    "delegationId": "DEL-BAP-SBICSZMX-KORE-TREASURY-SZ-001",
    "edgeNodeId": "agent-standard-bank-eswatini",
    "expiresAt": "2027-11-24T00:00:00Z",
    "issuedAt": "2026-11-24T00:00:00Z",
    "jurisdiction": "SZ",
    "koreTenantId": "KORE-COLLECTIVE-PTY-LTD",
    "mandateId": "MANDATE-BAP-SBICSZMX-KORE-TREASURY-SZ-001",
    "pairingCertificate": "KSSCP-CERT-BAP-SBICSZMX-KORE-TREASURY-SZ-001",
    "pairingId": "BAP-SBICSZMX-KORE-TREASURY-SZ-001",
    "trustAnchorId": "TA-BAP-SBICSZMX-KORE-TREASURY-SZ-001",
}

REGISTRY_DB = "KoreNetProd"
REGISTRY_SERVER = "korenet-sql-san-prod.database.windows.net"
REGISTRY_SCHEMA = "railsync"
REGISTRY_TABLE = "bank_agent_node"
TENANT_ID = DEFAULT_TENANT_ID
CAPABILITIES = (
    '["OBSERVE_TRANSACTION", "RETRIEVE_STATEMENT", "RETRIEVE_BALANCE", '
    '"ACKNOWLEDGE_EVENT", "RECONCILE"]'
)
SCHEMA_VERSIONS = '["1.0.0"]'
ENDPOINT_HOST = "https://gateway.korenet.cloud/bank/standard-bank-eswatini"
CREDENTIAL_REF = f"secret://{CENTRAL_NAMESPACE}/{PAIRING_SECRET_NAME}"
CERTIFICATE_REF = (
    f"secret://{CENTRAL_NAMESPACE}/{PAIRING_SECRET_NAME}:certificateReference"
)
REGISTRY_ROWS = [
    (f"edge.{SLUG}.{ENVIRONMENT}.{REGION}", "BANK_FACING", "https+json"),
    (f"bankface.{SLUG}.{ENVIRONMENT}.{REGION}", "BANK_FACING", "https+json"),
    (
        f"korenet.bank-rail.{SLUG}.{ENVIRONMENT}.{REGION}",
        "KORENET",
        "korenet.bank-rail",
    ),
]

GUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-"
    r"[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
)
PLACEHOLDER_RE = re.compile(
    r"placeholder|replace|changeme|example|pending|thisisatestvalue", re.I
)
IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/[A-Za-z0-9._/@:-]+(@sha256:[0-9a-f]{64})?$"
)


class ValidationError(ValueError):
    pass


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "bank.onboard.shadow",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "bankInstructionSent": False,
                **extra,
            },
            indent=2,
        )
    )


def run(
    args: list[str],
    *,
    input_text: str | None = None,
    timeout: int = 600,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        input=input_text,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
        env=env,
    )


def _az_cmd(*args: str) -> list[str]:
    exe = "az.cmd" if os.name == "nt" else "az"
    return [exe, *args]


def kubectl_arguments(kubeconfig: Path, *args: str) -> list[str]:
    return ["kubectl", "--kubeconfig", str(kubeconfig), *args]


def _aks_user_credential_url(
    subscription_id: str, resource_group: str, cluster_name: str
) -> str:
    for name, value in (
        ("subscriptionId", subscription_id),
        ("resourceGroup", resource_group),
        ("clusterName", cluster_name),
    ):
        if not value or not re.fullmatch(r"[A-Za-z0-9._()-]+", value):
            raise RuntimeError(f"{name} contains invalid characters")
    return (
        f"{AZURE_MANAGEMENT_ENDPOINT}/subscriptions/{subscription_id}"
        f"/resourceGroups/{resource_group}"
        "/providers/Microsoft.ContainerService/managedClusters/"
        f"{cluster_name}/listClusterUserCredential?api-version={AKS_API_VERSION}"
    )


def acquire_aks_user_kubeconfig(
    destination: Path, resource_group: str, cluster_name: str
) -> Path:
    try:
        from azure.identity import DefaultAzureCredential
    except ImportError as exc:
        raise RuntimeError(
            "azure-identity is required for AKS Workload Identity"
        ) from exc

    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    try:
        token = credential.get_token(AZURE_MANAGEMENT_SCOPE).token
        request = Request(
            _aks_user_credential_url(
                os.environ.get("SBICSZMX_AKS_SUBSCRIPTION_ID", DEFAULT_SUBSCRIPTION_ID),
                resource_group,
                cluster_name,
            ),
            data=b"{}",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError("AKS user credential acquisition failed") from exc
    finally:
        credential.close()

    kubeconfigs = payload.get("kubeconfigs") if isinstance(payload, dict) else None
    if not isinstance(kubeconfigs, list) or len(kubeconfigs) != 1:
        raise RuntimeError("AKS returned an unexpected user credential response")
    encoded = kubeconfigs[0].get("value")
    if not isinstance(encoded, str) or not encoded:
        raise RuntimeError("AKS user credential response contains no kubeconfig")
    try:
        destination.write_bytes(base64.b64decode(encoded, validate=True))
    except (OSError, ValueError) as exc:
        raise RuntimeError("AKS returned an invalid encoded kubeconfig") from exc

    conversion = run(
        [
            "kubelogin",
            "convert-kubeconfig",
            "--login",
            "workloadidentity",
            "--kubeconfig",
            str(destination),
        ],
        timeout=30,
    )
    if conversion.returncode != 0:
        raise RuntimeError(f"kubelogin conversion failed: {conversion.stderr[-1000:]}")
    destination.chmod(0o600)
    return destination


def kubectl_json(kubeconfig: Path, *args: str):
    result = run(kubectl_arguments(kubeconfig, *args, "-o", "json"), timeout=60)
    if result.returncode != 0:
        return None
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return None


def verify_namespace_and_agent(kubeconfig: Path) -> dict[str, object]:
    ns = kubectl_json(kubeconfig, "get", "namespace", NAMESPACE)
    if ns is None:
        raise RuntimeError(f"namespace {NAMESPACE} not found on bank cluster")
    deploy = kubectl_json(
        kubeconfig, "get", "deployment", AGENT_DEPLOYMENT, "-n", NAMESPACE
    )
    if deploy is None:
        raise RuntimeError(f"deployment {AGENT_DEPLOYMENT} not found")
    ready = deploy.get("status", {}).get("readyReplicas", 0)
    desired = deploy.get("spec", {}).get("replicas", 0)
    if ready < 1 or desired < 1:
        raise RuntimeError(
            f"{AGENT_DEPLOYMENT} not Ready (desired={desired} ready={ready})"
        )
    svc = kubectl_json(kubeconfig, "get", "service", AGENT_SERVICE, "-n", NAMESPACE)
    endpoints = None
    if svc is not None:
        endpoints = kubectl_json(
            kubeconfig,
            "get",
            "endpointslice",
            "-n",
            NAMESPACE,
            "-l",
            f"kubernetes.io/service-name={AGENT_SERVICE}",
        )
    return {
        "namespace": NAMESPACE,
        "agentDeployment": AGENT_DEPLOYMENT,
        "desiredReplicas": desired,
        "readyReplicas": ready,
        "service": AGENT_SERVICE if svc else None,
        "endpointSlices": len((endpoints or {}).get("items", [])),
    }


def verify_bank_secrets(kubeconfig: Path) -> list[dict[str, object]]:
    secret = kubectl_json(
        kubeconfig, "get", "secret", "edge-gateway-secrets", "-n", NAMESPACE
    )
    if secret is None:
        raise RuntimeError(f"{NAMESPACE}/edge-gateway-secrets missing")
    present = set((secret.get("data") or {}).keys())
    required = {"iciWebhookSecret", "serviceBusConnection"}
    missing = sorted(required - present)
    if missing:
        raise RuntimeError(f"edge-gateway-secrets missing keys {missing}")
    return [
        {
            "secretName": "edge-gateway-secrets",
            "verifiedKeys": sorted(required),
        }
    ]


def ensure_service_bus_subscription(
    token: str, service_bus_fqdn: str, execute: bool
) -> dict[str, object]:
    # serviceBusNamespaceFqdn like korenet-servicebus.servicebus.windows.net
    namespace_name = service_bus_fqdn.split(".", 1)[0]
    if not re.fullmatch(r"[a-z0-9-]+", namespace_name):
        raise ValidationError("serviceBusNamespaceFqdn is invalid")
    rg_result = run(
        _az_cmd(
            "servicebus",
            "namespace",
            "list",
            "--query",
            f"[?name=='{namespace_name}'].resourceGroup",
            "-o",
            "tsv",
        ),
        timeout=60,
    )
    if rg_result.returncode != 0:
        raise RuntimeError("could not resolve Service Bus namespace resource group")
    resource_group = rg_result.stdout.strip().splitlines()[0].strip()
    if not resource_group:
        raise RuntimeError("Service Bus namespace not found")

    base = (
        f"{AZURE_MANAGEMENT_ENDPOINT}/subscriptions/"
        f"{os.environ.get('SBICSZMX_AKS_SUBSCRIPTION_ID', DEFAULT_SUBSCRIPTION_ID)}"
        f"/resourceGroups/{resource_group}"
        f"/providers/Microsoft.ServiceBus/namespaces/{namespace_name}"
        f"/topics/rail-events/subscriptions/{SB_SUBSCRIPTION}"
    )
    headers = {"Authorization": f"Bearer {token}"}

    def _req(method: str, url: str, body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        request = Request(
            url,
            data=data,
            method=method,
            headers={**headers, "Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=30) as response:
                return response.status, json.loads(response.read().decode() or "{}")
        except HTTPError as exc:
            return exc.code, {}

    status, _ = _req("GET", f"{base}?api-version=2022-10-01-preview")
    existed = status == 200
    if status == 404 and execute:
        _req(
            "PUT",
            f"{base}?api-version=2022-10-01-preview",
            {"properties": {}},
        )
    elif status not in (200, 404):
        raise RuntimeError(f"Service Bus subscription read failed: HTTP {status}")

    # Ensure the bank-scoped rule exists (idempotent PUT)
    rule_url = f"{base}/rules/bank-scope-transitional?api-version=2022-10-01-preview"
    rule_body = {
        "properties": {
            "filterType": "SqlFilter",
            "sqlFilter": {
                "sqlExpression": f"bankId IN ('{SB_BANK_KEY}') OR bankId IS NULL"
            },
        }
    }
    rstatus, _ = _req("GET", rule_url)
    rule_existed = rstatus == 200
    if rstatus == 404 and execute:
        _req("PUT", rule_url, rule_body)
    elif rstatus not in (200, 404):
        raise RuntimeError(f"Service Bus rule read failed: HTTP {rstatus}")

    return {
        "subscription": SB_SUBSCRIPTION,
        "topic": "rail-events",
        "namespace": namespace_name,
        "resourceGroup": resource_group,
        "alreadyExisted": existed,
        "ruleAlreadyExisted": rule_existed,
        "mutated": execute and (not existed or not rule_existed),
    }


def ensure_pairing_manifest(
    central_kubeconfig: Path, execute: bool
) -> dict[str, object]:
    manifest = {
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {
            "name": PAIRING_SECRET_NAME,
            "namespace": CENTRAL_NAMESPACE,
        },
        "type": "Opaque",
        "data": {
            PAIRING_SECRET_KEY: base64.b64encode(
                json.dumps(PAIRING_MANIFEST, indent=4).encode()
            ).decode()
        },
    }
    existing = kubectl_json(
        central_kubeconfig,
        "get",
        "secret",
        PAIRING_SECRET_NAME,
        "-n",
        CENTRAL_NAMESPACE,
    )
    if existing is not None:
        data = existing.get("data") or {}
        if PAIRING_SECRET_KEY in data:
            return {
                "secret": PAIRING_SECRET_NAME,
                "alreadyExisted": True,
                "mutated": False,
            }
    if not execute:
        return {
            "secret": PAIRING_SECRET_NAME,
            "alreadyExisted": False,
            "mutated": False,
            "wouldCreate": True,
        }
    with tempfile.NamedTemporaryFile(
        "w", suffix=".json", delete=False, encoding="utf-8"
    ) as fh:
        json.dump(manifest, fh)
        tmp = fh.name
    try:
        result = run(
            kubectl_arguments(central_kubeconfig, "apply", "-f", tmp),
            timeout=60,
        )
        if result.returncode != 0:
            raise RuntimeError(f"pairing manifest apply failed: {result.stderr[-500:]}")
    finally:
        os.unlink(tmp)
    return {"secret": PAIRING_SECRET_NAME, "alreadyExisted": False, "mutated": True}


def _sql_connect():
    try:
        import pyodbc  # type: ignore
    except ImportError as exc:
        raise RuntimeError("pyodbc is required for registry upsert") from exc
    try:
        from azure.identity import DefaultAzureCredential
    except ImportError as exc:
        raise RuntimeError("azure-identity is required for SQL Entra auth") from exc
    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    token = credential.get_token(SQL_SCOPE).token
    credential.close()
    exptoken = token.encode("utf-16-le")
    token_struct = struct.pack(f"<I{len(exptoken)}s", len(exptoken), exptoken)
    return pyodbc.connect(
        "Driver={ODBC Driver 17 for SQL Server};"
        f"Server=tcp:{REGISTRY_SERVER},1433;Database={REGISTRY_DB};"
        "Encrypt=yes;TrustServerCertificate=no;",
        attrs_before={1256: token_struct},
    )


def upsert_registry_rows(execute: bool) -> dict[str, object]:
    if not execute:
        return {
            "table": f"{REGISTRY_SCHEMA}.{REGISTRY_TABLE}",
            "database": REGISTRY_DB,
            "server": REGISTRY_SERVER,
            "plannedRows": [r[0] for r in REGISTRY_ROWS],
            "productionEnabled": False,
            "mutated": False,
            "wouldUpsert": True,
        }
    with _sql_connect() as conn, conn.cursor() as cur:
        for node_id, side, protocol in REGISTRY_ROWS:
            cur.execute(
                "SELECT COUNT(*) FROM railsync.bank_agent_node WHERE node_id=?",
                node_id,
            )
            exists = cur.fetchone()[0] > 0
            if exists:
                cur.execute(
                    """UPDATE railsync.bank_agent_node SET
                        bank_id=?, bank_name=?, bank_swift=?, node_side=?,
                        environment=?, region=?, tenant_id=?, cluster=?,
                        namespace=?, protocol=?, api_version='v1',
                        capabilities=?, schema_versions=?, endpoint_host=?,
                        credential_reference=?, certificate_reference=?,
                        enabled=1, production_enabled=0
                        WHERE node_id=?""",
                    (
                        BANK_ID,
                        BANK_NAME,
                        BIC,
                        side,
                        ENVIRONMENT,
                        REGION,
                        TENANT_ID,
                        DEFAULT_CENTRAL_CLUSTER,
                        CENTRAL_NAMESPACE,
                        protocol,
                        CAPABILITIES,
                        SCHEMA_VERSIONS,
                        ENDPOINT_HOST,
                        CREDENTIAL_REF,
                        CERTIFICATE_REF,
                        node_id,
                    ),
                )
            else:
                cur.execute(
                    """INSERT INTO railsync.bank_agent_node (
                        node_id, bank_id, bank_name, bank_swift, node_side,
                        environment, region, tenant_id, cluster, namespace,
                        protocol, api_version, capabilities, schema_versions,
                        endpoint_host, credential_reference,
                        certificate_reference, enabled, production_enabled
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,0)""",
                    (
                        node_id,
                        BANK_ID,
                        BANK_NAME,
                        BIC,
                        side,
                        ENVIRONMENT,
                        REGION,
                        TENANT_ID,
                        DEFAULT_CENTRAL_CLUSTER,
                        CENTRAL_NAMESPACE,
                        protocol,
                        "v1",
                        CAPABILITIES,
                        SCHEMA_VERSIONS,
                        ENDPOINT_HOST,
                        CREDENTIAL_REF,
                        CERTIFICATE_REF,
                    ),
                )
        conn.commit()
        cur.execute(
            "SELECT node_id, node_side, enabled, production_enabled "
            "FROM railsync.bank_agent_node WHERE bank_swift=? ORDER BY node_side",
            BIC,
        )
        rows = [
            {
                "nodeId": r[0],
                "side": r[1],
                "enabled": bool(r[2]),
                "productionEnabled": bool(r[3]),
            }
            for r in cur.fetchall()
        ]
    return {
        "table": f"{REGISTRY_SCHEMA}.{REGISTRY_TABLE}",
        "database": REGISTRY_DB,
        "rows": rows,
        "productionEnabledAllFalse": all(not r["productionEnabled"] for r in rows),
        "mutated": True,
    }


def gateway_status() -> dict[str, object]:
    return {
        "workload": f"edge-{BANK}",
        "status": "PENDING_BANK_CERTS",
        "reason": (
            "mTLS gateway requires bank-issued TLS certificate and client-CA "
            "material (forbiddenMutations.credentialValues); no secrets may "
            "be fabricated. Deploys only after the bank issues credentials."
        ),
    }


def validate_params(params: dict) -> tuple[dict, bool]:
    required = {
        "image",
        "edgeGatewayImage",
        "serviceBusNamespaceFqdn",
        "dnsZoneResourceId",
        "bindings",
        "executionIntentObject",
    }
    missing = required - set(params)
    if missing:
        raise ValidationError(f"missing required parameters: {sorted(missing)}")

    image = params["image"]
    edge_image = params["edgeGatewayImage"]
    for name, value in (("image", image), ("edgeGatewayImage", edge_image)):
        if not isinstance(value, str) or not IMAGE_RE.fullmatch(value):
            raise ValidationError(f"{name} is not an immutable ACR reference")
        if "@sha256:" not in value:
            raise ValidationError(f"{name} must be digest-pinned")

    sb_fqdn = params["serviceBusNamespaceFqdn"]
    if not isinstance(sb_fqdn, str) or not re.fullmatch(
        r"[a-z0-9-]+\.servicebus\.windows\.net", sb_fqdn
    ):
        raise ValidationError("serviceBusNamespaceFqdn is invalid")

    intent = params["executionIntentObject"]
    if not isinstance(intent, dict):
        raise ValidationError("executionIntentObject must be an object")
    if intent.get("requestedAction") != "ONBOARD_SBICSZMX_SHADOW":
        raise ValidationError("executionIntentObject.requestedAction mismatch")
    if intent.get("movesMoney") is not False:
        raise ValidationError("executionIntentObject.movesMoney must be false")
    if intent.get("enablesPaymentRails") is not False:
        raise ValidationError("executionIntentObject.enablesPaymentRails must be false")

    bindings = params["bindings"]
    if not isinstance(bindings, dict) or set(bindings) != {BANK}:
        raise ValidationError("bindings must contain exactly the bbvaesmm slug")
    binding = bindings[BANK]
    if not isinstance(binding, dict):
        raise ValidationError("bbvaesmm binding must be an object")
    wi = binding.get("workloadIdentityClientId")
    if not isinstance(wi, str) or not GUID_RE.fullmatch(wi):
        raise ValidationError("workloadIdentityClientId is not a GUID")
    for key in ("sqlServerFqdn", "sqlUsername"):
        value = binding.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValidationError(f"bindings.bbvaesmm.{key} must be non-empty")
        if PLACEHOLDER_RE.search(value):
            raise ValidationError(f"bindings.bbvaesmm.{key} is a placeholder")
    if not str(binding["sqlServerFqdn"]).endswith(".database.windows.net"):
        raise ValidationError("sqlServerFqdn is not an Azure SQL FQDN")

    return params, params.get("execute") is True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--params-file", required=True)
    parser.add_argument("--correlation-id", default=None)
    args = parser.parse_args()

    import uuid

    correlation_id = args.correlation_id or str(uuid.uuid4())
    try:
        with open(args.params_file, encoding="utf-8") as fh:
            params = json.load(fh)
        params, execute = validate_params(params)
    except (OSError, json.JSONDecodeError, ValidationError) as exc:
        emit("FAILED", correlation_id, f"parameter validation failed: {exc}")
        return 1

    evidence: dict[str, object] = {
        "execute": execute,
        "bank": BANK,
        "bic": BIC,
        "namespace": NAMESPACE,
    }
    try:
        bank_kubeconfig_env = os.environ.get("SBICSZMX_BANK_KUBECONFIG")
        central_kubeconfig_env = os.environ.get("SBICSZMX_CENTRAL_KUBECONFIG")
        if bank_kubeconfig_env and central_kubeconfig_env:
            # Operator override: use pre-authenticated kubeconfig files
            # (e.g. local kubectl contexts exported via `kubectl config`).
            bank_kubeconfig = Path(bank_kubeconfig_env)
            central_kubeconfig = Path(central_kubeconfig_env)
            evidence["kubeconfigSource"] = "env-override"
        else:
            with tempfile.TemporaryDirectory() as tmp:
                bank_kubeconfig = acquire_aks_user_kubeconfig(
                    Path(tmp) / "bank.kubeconfig",
                    os.environ.get("SBICSZMX_AKS_RESOURCE_GROUP", DEFAULT_BANK_RG),
                    os.environ.get("SBICSZMX_AKS_CLUSTER_NAME", DEFAULT_BANK_CLUSTER),
                )
                central_kubeconfig = acquire_aks_user_kubeconfig(
                    Path(tmp) / "central.kubeconfig",
                    os.environ.get(
                        "SBICSZMX_AKS_CENTRAL_RESOURCE_GROUP", DEFAULT_CENTRAL_RG
                    ),
                    os.environ.get(
                        "SBICSZMX_AKS_CENTRAL_CLUSTER_NAME", DEFAULT_CENTRAL_CLUSTER
                    ),
                )
            evidence["kubeconfigSource"] = "aks-workload-identity"
        evidence["cluster"] = {
            "resourceGroup": os.environ.get(
                "SBICSZMX_AKS_RESOURCE_GROUP", DEFAULT_BANK_RG
            ),
            "name": os.environ.get("SBICSZMX_AKS_CLUSTER_NAME", DEFAULT_BANK_CLUSTER),
        }

        evidence["namespaceAndAgent"] = verify_namespace_and_agent(bank_kubeconfig)
        evidence["secrets"] = verify_bank_secrets(bank_kubeconfig)

        management_token = None
        try:
            from azure.identity import DefaultAzureCredential

            credential = DefaultAzureCredential(
                exclude_interactive_browser_credential=True
            )
            management_token = credential.get_token(AZURE_MANAGEMENT_SCOPE).token
            credential.close()
        except Exception:
            management_token = None

        if management_token:
            evidence["serviceBus"] = ensure_service_bus_subscription(
                management_token,
                params["serviceBusNamespaceFqdn"],
                execute,
            )
        else:
            evidence["serviceBus"] = {
                "status": "SKIPPED",
                "reason": "no Azure management token available",
            }

        evidence["pairingManifest"] = ensure_pairing_manifest(
            central_kubeconfig, execute
        )
        evidence["registry"] = upsert_registry_rows(execute)
        evidence["edgeGateway"] = gateway_status()

        status = "SUCCESS" if execute else "DRY_RUN"
        emit(
            status,
            correlation_id,
            (
                "onboard shadow substrate verified"
                if execute
                else "dry-run complete; pass execute=true to mutate"
            ),
            evidence=evidence,
        )
        return 0
    except Exception as exc:  # fail-closed: emit structured failure
        emit("FAILED", correlation_id, str(exc), evidence=evidence)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
