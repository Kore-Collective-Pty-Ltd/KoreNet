#!/usr/bin/env python3
"""Build the full korenet-secrets for STAGING and apply it.

Real staging endpoints (SB / Azure SQL / Storage / Redis) are read from the
existing staging secrets; everything else is a generated NON-PROD placeholder so
the korenet-api monolith clears CreateContainerConfigError. Backing services are
Azure-managed only; there is no in-cluster RabbitMQ, SQL Server or Redis.
"""

import base64
import json
import os
import secrets
import subprocess
import sys

CTX = "akskoreneetstage"
NS = "default"


def kubectl(args, input_bytes=None):
    return subprocess.run(
        ["kubectl", "--context", CTX, *args],
        input=input_bytes,
        capture_output=True,
    )


def get_secret_value(secret, key):
    r = kubectl(["get", "secret", secret, "-n", NS, "-o", f"jsonpath={{.data.{key}}}"])
    b64 = r.stdout.decode().strip()
    if not b64:
        return None
    return base64.b64decode(b64).decode()


def rand(n=32):
    return secrets.token_hex(n)


# --- pull the real endpoints we already provisioned ---
sql = get_secret_value("korenet-sql-secret", "KORENET_SQL_CONNECTION_STRING") or ""
sb = get_secret_value("korenet-servicebus-secret", "SERVICEBUS_CONNECTION_STRING") or ""
storage = (
    get_secret_value("korenet-storage-secret", "Azure__Storage__ConnectionString") or ""
)
redis_cs = get_secret_value("koreconfigsa", "REDIS_CONNECTION_STRING") or ""
if ".redis.cache.windows.net" not in redis_cs:
    sys.exit(
        "koreconfigsa/REDIS_CONNECTION_STRING is not an Azure Cache for Redis "
        "endpoint; run provision-backing-and-secrets.sh first"
    )
redis_pw = ""
if "password=" in redis_cs:
    redis_pw = redis_cs.split("password=", 1)[1].split(",", 1)[0]
sql_pw = ""
if "Password=" in sql:
    sql_pw = sql.split("Password=", 1)[1].split(";", 1)[0]

lick = rand(32)
jwt = rand(48)

# --- categorised key -> value map (all 87+ referenced keys) ---
values = {}

# DB connection strings -> real staging Azure SQL
db_keys = [
    "ConnectionStrings__Default",
    "ConnectionStrings__DefaultConnection",
    "ConnectionStrings__GenesisDb",
    "ConnectionStrings__LedgerFinalityDb",
    "ConnectionStrings__ReadinessDb",
    "ConnectionStrings__SentinelDb",
    "fabricdb-connection-string",
    "bank-onboarding-db-connection-string",
    "DATABASE_CONNECTION_STRING",
    "GENESIS_DB_CONNECTION_STRING",
    "LEDGER_DB_CONNECTION_STRING",
    "ConnectionStrings__LedgerDb",
    "ConnectionStrings__SovereignDb",
    "database-connection-string",
    "ledger-finality-db-connection",
    "ledger-finality-db-connection-string",
    "SOVEREIGN_DB_CONNECTION_STRING",
    "sql-connection-string",
    "korenet-sql-connection-string",
    "KORENET_SQL_CONNECTION_STRING",
    "SQL_CONNECTION_STRING",
    "AZURE_SQL_CONNECTION_STRING",
    "KORENET_CRM_SQL_CONNECTION_STRING",
    "ConnectionStrings__SqlConnection",
    "ConnectionStrings__FabricSqlDb",
    "ConnectionStrings__SqlServerConnection",
    "DATABASE_URL",
]
for k in db_keys:
    values[k] = sql

# Service Bus -> real
for k in [
    "azure-servicebus-connection-string",
    "azure-servicebus-bond-connection-string",
    "MessageBus__ServiceBusConnectionString",
    "ConnectionStrings__ServiceBus",
    "SERVICEBUS_CONNECTION_STRING",
    "SERVICE_BUS_CONNECTION_STRING",
    "ServiceBus__ConnectionString",
    "Events__ServiceBus__ConnectionString",
    "servicebus-connection-string",
]:
    values[k] = sb

# Storage -> real
for k in ["storage-connection-string", "AZURE_BLOB_CONNECTION_STRING"]:
    values[k] = storage

# Azure Cache for Redis; RabbitMQ is kept as an EMPTY key (not deleted) because
# workloads secretKeyRef it, and KoreNet.API treats empty as unset.
for k in [
    "ConnectionStrings__Redis",
    "redis-connection-string",
    "REDIS_CONNECTION_STRING",
]:
    values[k] = redis_cs
values["redis-password"] = redis_pw
values["REDIS_PASSWORD"] = redis_pw
values["ConnectionStrings__RabbitMQ"] = ""
values["Cosmos__ConnectionString"] = (
    "AccountEndpoint=https://staging-dev.documents.azure.com:443/;AccountKey="
    + base64.b64encode(rand(16).encode()).decode()
    + ";"
)

# JWT / LICK / crypto keys
for k in [
    "JWT__SecretKey",
    "JWT-API-KEY",
    "jwt-bearer",
    "jwt-key",
    "jwt-secret",
    "jwt-secret-key",
]:
    values[k] = jwt
for k in [
    "KORE-LICK-HMAC-KEY",
    "lick-secret-key",
    "korevault-hmac-key",
    "UNIVERSAL_LICK_HMAC_KEY",
]:
    values[k] = lick
values["korevault-jwt-secret"] = jwt
values["encryption-key"] = rand(32)
values["KORENET_SERVICE_SECRET"] = rand(32)
values["sql-admin-password"] = sql_pw
values["SQL_PASSWORD"] = sql_pw

# Azure identity / graph. The wrapper provisions a staging user-assigned
# managed identity and passes its client ID through STAGING_WORKLOAD_IDENTITY_CLIENT_ID.
# Client-secret values stay empty so the workload-identity path is authoritative;
# the tenant ID is non-secret metadata and reflects the real KoreNet tenant.
workload_identity_client_id = os.environ.get("STAGING_WORKLOAD_IDENTITY_CLIENT_ID", "")
for k in [
    "AZURE_CLIENT_ID",
    "azure-client-id",
    "azure-managed-identity-client-id",
    "MicrosoftGraph__ClientId",
]:
    values[k] = workload_identity_client_id
for k in [
    "AZURE_CLIENT_SECRET",
    "azure-client-secret",
    "MicrosoftGraph__ClientSecret",
]:
    values[k] = ""
for k in ["AZURE_TENANT_ID", "azure-tenant-id", "MicrosoftGraph__TenantId"]:
    values[k] = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
values["azure-managed-hsm-uri"] = "https://mhsm-staging.managedhsm.azure.net/"
values["azure-vault-uri"] = "https://kv-staging.vault.azure.net/"
values["appinsights-connection-string"] = (
    "InstrumentationKey=00000000-0000-0000-0000-000000000000"
)

# 30+ bot secrets -> generated placeholders
for bot in [
    "admiral-togo",
    "ananzi",
    "benjii",
    "bob-the-builder",
    "bryan-fury",
    "captain-benton",
    "general-benjii",
    "hachiko",
    "inspector-gadget",
    "king-kong",
    "koremesh",
    "lex",
    "lord-vader",
    "mass",
    "sentinel",
    "the-dominatrix",
    "the-jurist",
    "the-oracle",
    "the-scribe",
    "the-tart",
]:
    values[f"bot-secret-{bot}"] = rand(24)

# msteams bot + external APIs + bank details -> placeholders
placeholders = [
    "controlcenter-auth-token",
    "Cosmos__ConnectionString".lower(),
    "CRM_API_KEY",
    "CRM_PAYROLL_SERVICE_KEY",
    "ETHEREUM_PRIVATE_KEY",
    "hsm-signing-key-name",
    "INFURA_API_KEY",
    "JPM-ACCOUNT-NAME",
    "JPM-ACCOUNT-NUMBER",
    "JPM-ROUTING-NUMBER",
    "JPM-SWIFT-CODE",
    "KRAKEN_API_KEY",
    "KRAKEN_API_SECRET",
    "msteams-bot-app-id",
    "msteams-bot-app-password",
    "OVEX_JWT_TOKEN",
    "paylockx-api-key",
    "swift-gpi-api-key",
]
for k in placeholders:
    values.setdefault(k, "staging-dev-" + rand(8))
values["hsm-signing-key-name"] = "staging-signing-key"

# base URLs -> in-cluster/staging placeholders
values["KORENATION_BASE_URL"] = "http://korenation.default.svc.cluster.local:8000"
values["KORENOW_BASE_URL"] = "http://korenow.default.svc.cluster.local:8000"
values["SENTINEL_BASE_URL"] = "http://sentinel.default.svc.cluster.local:8000"
values["SNIFFSNIFF_BASE_URL"] = "http://sniff-sniff.default.svc.cluster.local:8000"

# --- merge into existing secret (preserve what's already there) ---
r = kubectl(["get", "secret", "korenet-secrets", "-n", NS, "-o", "json"])
existing = json.loads(r.stdout.decode()).get("data", {}) if r.returncode == 0 else {}

# Retired PostgreSQL-era aliases must not be re-published through envFrom.
for retired in ["KORENET_PG_CONNECTION_STRING", "KORENET_CRM_PG_CONNECTION_STRING"]:
    existing[retired] = None

added = 0
for k, v in values.items():
    if k not in existing:
        added += 1
    existing[k] = base64.b64encode(v.encode()).decode()

patch = json.dumps({"data": existing})
r = kubectl(
    ["patch", "secret", "korenet-secrets", "-n", NS, "--type=merge", "-p", patch]
)
print(r.stdout.decode().strip() or r.stderr.decode().strip())
print(f"total keys now={len(existing)} newly_added={added}")
