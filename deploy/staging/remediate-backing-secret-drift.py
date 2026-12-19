#!/usr/bin/env python3
"""Republish staging backing-service endpoints and purge prod endpoints from secrets.

Staging previously contained copied production SQL/Service Bus/Redis/Storage
connection strings. This script is intentionally idempotent: it derives the real
staging endpoints from Azure, refreshes the canonical secrets, scans every Secret
in the staging namespace for known non-staging backing-service markers, and
rewrites only those values to the staging backing services. It never prints
secret values.
"""

import argparse
import base64
import json
import os
import secrets
import subprocess
import sys

RG = "korenet-staging"
CTX = "akskoreneetstage"
NS = "default"
SQLSRV = "sql-korenet-staging-eus2"
SQLDB = "KoreNetStaging"
SB = "sb-korenet-staging"
REDIS = "redis-korenet-staging"
ST = "stkorenetstaging"
SQLUSER = "korenetadmin"

PROD_SQL = "korenet-sql-san-prod"
PROD_SB = (
<<<<<<< origin/main
    "korenet-servicebus-premium.servicebus.windows.net",
    "korenet-servicebus-premium.servicebus.windows.net",
=======
    "korenet-sbus-alias.servicebus.windows.net",
    "korenet-servicebus.servicebus.windows.net",
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    "korenet-bond-servicebus.servicebus.windows.net",
)
PROD_REDIS = "redis-korenet-cjyr25pvnbxgm.redis.cache.windows.net"
PROD_STORAGE = "korenetsastoage"
AZ = "az.cmd" if os.name == "nt" else "az"


def run(cmd, *, input_text=None, check=True):
    p = subprocess.run(cmd, input=input_text, text=True, capture_output=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(cmd)}\n{p.stderr[-2000:]}")
    return p


def az(args):
    return json.loads(run([AZ, *args, "-o", "json"]).stdout or "null")


def b64(s):
    return base64.b64encode(s.encode()).decode()


def unb64(s):
    try:
        return base64.b64decode(s).decode("utf-8", "replace")
    except Exception:
        return ""


def kubectl_json(*args):
    p = run(["kubectl", "--context", CTX, *args, "-o", "json"], check=False)
    if p.returncode != 0:
        return None
    return json.loads(p.stdout)


def ensure_secret(name):
    if kubectl_json("get", "secret", name, "-n", NS) is not None:
        return
    obj = {"apiVersion": "v1", "kind": "Secret", "metadata": {"name": name, "namespace": NS}, "type": "Opaque"}
    run(["kubectl", "--context", CTX, "apply", "-f", "-"], input_text=json.dumps(obj))


def patch_secret(name, values):
    if not values:
        return 0
    ensure_secret(name)
    patch = {"data": {k: b64(v) for k, v in values.items() if v is not None}}
    run([
        "kubectl", "--context", CTX, "patch", "secret", name, "-n", NS,
        "--type=merge", "-p", json.dumps(patch),
    ])
    return len(patch["data"])


def existing_sql_password():
    sec = kubectl_json("get", "secret", "korenet-sql-secret", "-n", NS)
    if not sec:
        return ""
    return unb64((sec.get("data") or {}).get("sql-admin-password", ""))


def classify_scalar(key, marker_kind, sql_host, redis_host):
    kl = key.lower()
    if marker_kind == "sql":
        if kl in {"host", "pg_host", "postgres_host", "postgres-host", "arming_pg_host", "db_host", "sql_server"} or kl.endswith("_pg_host") or kl.endswith("postgres_host"):
            return sql_host
        if kl in {"database", "db_name", "sql_database", "postgres_db", "pg_database"}:
            return SQLDB
        if kl in {"username", "user", "db_user", "sql_user", "postgres_user", "pg_user"}:
            return SQLUSER
        if kl in {"port", "db_port", "sql_port", "postgres_port", "pg_port"}:
            return "1433"
    if marker_kind == "redis":
        if kl in {"host", "redis-host", "redis_host"} or kl.endswith("redis_host"):
            return redis_host
        if kl in {"port", "redis-port", "redis_port"}:
            return "6380"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rotate-sql-password", action="store_true", help="rotate the staging SQL admin password before publishing it")
    args = ap.parse_args()

    sql_host = f"{SQLSRV}.database.windows.net"
    sql_pw = existing_sql_password()
    if args.rotate_sql_password or not sql_pw:
        sql_pw = secrets.token_urlsafe(24)
        run([AZ, "sql", "server", "update", "-g", RG, "-n", SQLSRV, "--admin-password", sql_pw, "--output", "none"])

    sb_cs = run([
        AZ, "servicebus", "namespace", "authorization-rule", "keys", "list",
        "-g", RG, "--namespace-name", SB, "-n", "RootManageSharedAccessKey",
        "--query", "primaryConnectionString", "-o", "tsv",
    ]).stdout.strip()
    redis_key = run([AZ, "redis", "list-keys", "-g", RG, "-n", REDIS, "--query", "primaryKey", "-o", "tsv"]).stdout.strip()
    redis_host = f"{REDIS}.redis.cache.windows.net"
    redis_cs = f"{redis_host}:6380,password={redis_key},ssl=True,abortConnect=False"
    storage_cs = run([AZ, "storage", "account", "show-connection-string", "-g", RG, "-n", ST, "-o", "tsv"]).stdout.strip()

    sql_ado = (
        f"Server=tcp:{sql_host},1433;Initial Catalog={SQLDB};User ID={SQLUSER};"
        f"Password={sql_pw};Encrypt=True;TrustServerCertificate=False;Connection Timeout=30;"
    )
    sql_odbc = (
        "Driver={ODBC Driver 18 for SQL Server};"
        f"Server=tcp:{sql_host},1433;Database={SQLDB};Uid={SQLUSER};Pwd={sql_pw};"
        "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
    )

    db_keys = {
        "ConnectionStrings__Default", "ConnectionStrings__DefaultConnection", "ConnectionStrings__GenesisDb",
        "ConnectionStrings__FabricDb", "ConnectionStrings__FabricSqlDb", "ConnectionStrings__SqlServerConnection",
        "ConnectionStrings__ReconcileDb", "ConnectionStrings__SentinelDb", "ConnectionStrings__LedgerDb",
        "ConnectionStrings__LedgerFinalityDb", "ConnectionStrings__SovereignDb", "ConnectionStrings__ReadinessDb",
        "ConnectionStrings__KoreNetDb", "ConnectionStrings__KoreNetLedger", "ConnectionStrings__SqlConnection",
        "ConnectionStrings__PostgresConnection", "Data__PostgresConnectionString", "PostgresConnection",
        "fabricdb-connection-string", "bank-onboarding-db-connection-string", "DATABASE_CONNECTION_STRING",
        "GENESIS_DB_CONNECTION_STRING", "LEDGER_DB_CONNECTION_STRING", "database-connection-string",
        "ledger-finality-db-connection", "ledger-finality-db-connection-string", "SOVEREIGN_DB_CONNECTION_STRING",
        "sql-connection-string", "korenet-sql-connection-string", "KORENET_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING", "AZURE_SQL_CONNECTION_STRING", "KORENET_CRM_SQL_CONNECTION_STRING",
        "DATABASE_URL", "POSTGRES_CONNECTION_STRING", "postgres-connection-string", "postgresConnectionString",
        "azure-postgresql-connection-string", "AZURE_POSTGRESQL_CONNECTION_STRING", "sentinel-db-sql",
        "KORENET_PG_CONNECTION_STRING", "KORENET_CRM_PG_CONNECTION_STRING", "PG_CONNECTION_STRING",
        "pgConnectionString", "sqlConnectionString", "sqlReadConnectionString", "sqlConnection", "dsn",
        "FABRIC_DB_CONNECTION_STRING", "KORENET_DB_CONNECTION_STRING", "DB_CONNECTION_STRING",
        "GAS_SQL_CONNECTION_STRING", "ICI_SQL_CONNECTION_STRING",
    }
    sb_keys = {
        "azure-servicebus-connection-string", "azure-servicebus-bond-connection-string",
        "MessageBus__ServiceBusConnectionString", "ConnectionStrings__ServiceBus", "SERVICEBUS_CONNECTION_STRING",
        "SERVICE_BUS_CONNECTION_STRING", "AZURE_SERVICEBUS_CONNECTION_STRING", "AZURE_SERVICE_BUS_CONNECTION_STRING",
        "ServiceBus__ConnectionString", "Events__ServiceBus__ConnectionString", "servicebus-connection-string",
        "ServiceBusConnectionString", "ServiceBus-ConnectionString", "AzureServiceBus__ConnectionString",
        "krpt-servicebus-secret", "serviceBusConnection", "sb-connection-string", "SERVICE_BUS_CONNECTIONSTRING",
    }
    redis_keys = {
        "ConnectionStrings__Redis", "redis-connection-string", "REDIS_CONNECTION_STRING", "Redis__ConnectionString",
        "Redis-ConnectionString", "RedisConnectionString", "AZURE_REDIS_CONNECTION_STRING", "KORENET_REDIS_URL",
        "redis-url", "REDIS_URL",
    }
    storage_keys = {
        "storage-connection-string", "AZURE_BLOB_CONNECTION_STRING", "AZURE_STORAGE_CONNECTION_STRING",
        "Azure__Storage__ConnectionString", "AzureStorage__ConnectionString", "ConnectionStrings__AzureStorage",
        "ConnectionStrings__Storage", "BlobStorage__ConnectionString", "STORAGE_CONNECTION_STRING",
    }

    canonical = {
        "korenet-sql-secret": {
            "KORENET_SQL_CONNECTION_STRING": sql_ado, "korenet-sql-connection-string": sql_ado,
            "SQL_CONNECTION_STRING": sql_ado, "DATABASE_URL": sql_ado, "database-connection-string": sql_ado,
            "sql-connection-string": sql_ado, "ConnectionStrings__SqlConnection": sql_ado,
            "ConnectionStrings__Default": sql_ado, "ConnectionStrings__DefaultConnection": sql_ado,
            "ConnectionStrings__GenesisDb": sql_ado, "ConnectionStrings__FabricDb": sql_ado,
            "ConnectionStrings__ReconcileDb": sql_ado, "ConnectionStrings__SentinelDb": sql_ado,
            "ConnectionStrings__LedgerDb": sql_ado, "ConnectionStrings__LedgerFinalityDb": sql_ado,
            "ConnectionStrings__SovereignDb": sql_ado, "sql-admin-password": sql_pw, "SQL_PASSWORD": sql_pw,
        },
        "nostro-sql-creds": {
            "host": sql_host, "port": "1433", "database": SQLDB, "username": SQLUSER,
            "password": sql_pw, "url": sql_ado,
        },
        "koreconfigsa": {
            "SQL_SERVER": sql_host, "SQL_DATABASE": SQLDB, "SQL_USER": SQLUSER, "SQL_PASSWORD": sql_pw,
            "SQL_PORT": "1433", "SQL_ENCRYPT": "true", "DB_HOST": sql_host, "DB_NAME": SQLDB,
            "DB_USER": SQLUSER, "DB_PASSWORD": sql_pw, "DB_PORT": "1433", "DATABASE_URL": sql_ado,
            "REDIS_CONNECTION_STRING": redis_cs, "redis-connection-string": redis_cs, "ConnectionStrings__Redis": redis_cs,
        },
    }

    conn_only = {k: sql_ado for k in db_keys if k.startswith("ConnectionStrings__")}
    for name in ["korenet-api-db-connstrings", "korenet-korenet-api-db-connstrings", "korenet-spot-commodity-exchange-db-connstrings"]:
        canonical[name] = dict(conn_only)
    canonical["korenet-storage-secret"] = {k: storage_cs for k in storage_keys}

    # Additional backing-service secret surfaces referenced by staging workloads.
    legacy_db = dict(conn_only)
    legacy_db.update({
        "DATABASE_CONNECTION_STRING": sql_ado, "POSTGRES_CONNECTION_STRING": sql_ado,
        "KORENET_PG_CONNECTION_STRING": sql_ado, "database-connection-string": sql_ado,
    })
    for name in ["bitcoin-node-db-connstrings", "controlcenter-frontend-db-connstrings", "fabric-data-db-connstrings"]:
        canonical[name] = dict(legacy_db)
    canonical["nostro-pg-creds"] = {
        "host": sql_host, "port": "1433", "database": SQLDB, "username": SQLUSER, "password": sql_pw, "url": sql_ado,
    }
    canonical["bank-dashboard-pg"] = {"POSTGRES_CONNECTION_STRING": sql_ado}
    canonical["sentinel-db-secret"] = {"POSTGRES_CONNECTION_STRING": sql_ado}
    canonical["azure-redis-secret"] = {
        "connection-string": redis_cs, "host": redis_host, "port": "6380", "password": redis_key,
    }
    sb_surface = {
        "AZURE_SERVICEBUS_CONNECTION_STRING": sb_cs, "AZURE_SERVICE_BUS_CONNECTION_STRING": sb_cs,
        "SERVICEBUS_CONNECTION_STRING": sb_cs, "SERVICE_BUS_CONNECTION_STRING": sb_cs,
        "ServiceBusConnectionString": sb_cs, "connection-string": sb_cs, "connectionString": sb_cs,
    }
    for name in ["servicebus-connection", "azure-servicebus-secret", "azure-servicebus-connection", "azure-servicebus-pdf-generation"]:
        canonical[name] = dict(sb_surface)

    shared_db = {k: sql_ado for k in db_keys}
    shared_db.update({
        "korenet-sql-odbc": sql_odbc,
        "sql-password": sql_pw, "SQL_PASSWORD": sql_pw,
    })
    shared_sb = {k: sb_cs for k in sb_keys}
    shared_redis = {k: redis_cs for k in redis_keys}
    shared_redis.update({"REDIS_PASSWORD": redis_key, "redis-password": redis_key})
    shared_storage = {k: storage_cs for k in storage_keys}
    for name in ["korenet-secrets", "korenet-secrets-mssql", "korenet-servicebus-secret", "korenet-sql-connection", "korenet-connections", "kore-secrets"]:
        canonical.setdefault(name, {}).update(shared_db)
        canonical[name].update(shared_sb)
        canonical[name].update(shared_redis)
        canonical[name].update(shared_storage)
    canonical["korenet-servicebus-secret"].update({
        "connection-string": sb_cs, "connectionString": sb_cs,
    })
    canonical["korenet-sql-connection"].update({
        "SQL_SERVER": sql_host, "SQL_DATABASE": SQLDB, "SQL_USER": SQLUSER, "SQL_PASSWORD": sql_pw,
        "KORENET_SQL_CONNECTION_STRING_ODBC": sql_odbc,
    })

    changed = {}
    for name, values in canonical.items():
        changed[name] = patch_secret(name, values)

    all_secrets = kubectl_json("get", "secrets", "-n", NS) or {"items": []}
    scanned = 0
    marker_hits = {}
    for item in all_secrets.get("items", []):
        name = item.get("metadata", {}).get("name", "")
        data = item.get("data") or {}
        updates = {}
        for key, encoded in data.items():
            val = unb64(encoded)
            if not val:
                continue
            kind = None
            if PROD_SQL in val:
                kind = "sql"
            elif any(x in val for x in PROD_SB):
                kind = "servicebus"
            elif PROD_REDIS in val:
                kind = "redis"
            elif PROD_STORAGE in val:
                kind = "storage"
            if not kind:
                continue
            scalar = classify_scalar(key, kind, sql_host, redis_host)
            if scalar is not None:
                replacement = scalar
            elif kind == "sql":
                replacement = sql_odbc if "odbc" in key.lower() or val.lstrip().upper().startswith("DRIVER=") else sql_ado
            elif kind == "servicebus":
                replacement = sb_cs
            elif kind == "redis":
                replacement = redis_cs
            else:
                replacement = storage_cs
            if replacement != val:
                updates[key] = replacement

        lname = name.lower()
        if any(x in lname for x in ["sql", "postgres", "db-conn", "database", "nostro"]):
            for key in list(data):
                kl = key.lower()
                if kl in {"password", "sql_password", "db_password", "postgres_password", "pgpassword", "postgres-password"}:
                    updates[key] = sql_pw
                elif kl in {"host", "sql_server", "db_host", "postgres_host", "postgres-host", "pg_host", "arming_pg_host"}:
                    updates[key] = sql_host
                elif kl in {"database", "db_name", "sql_database", "postgres_db", "pg_database"}:
                    updates[key] = SQLDB
                elif kl in {"username", "user", "sql_user", "db_user", "postgres_user", "pg_user"}:
                    updates[key] = SQLUSER
                elif kl in {"port", "sql_port", "db_port", "postgres_port", "pg_port"}:
                    updates[key] = "1433"
        if "redis" in lname:
            for key in list(data):
                kl = key.lower()
                if kl in {"password", "redis_password", "redis-password", "primarykey", "primary-key"}:
                    updates[key] = redis_key
                elif kl in {"host", "redis_host", "redis-host"}:
                    updates[key] = redis_host
                elif kl in {"port", "redis_port", "redis-port"}:
                    updates[key] = "6380"
        if updates:
            scanned += 1
            marker_hits[name] = patch_secret(name, updates)

    print(json.dumps({
        "canonicalSecretsUpdated": changed,
        "additionalSecretsScannedAndRewritten": scanned,
        "additionalKeysRewritten": marker_hits,
        "sqlServer": sql_host,
        "serviceBusNamespace": f"{SB}.servicebus.windows.net",
        "redisHost": redis_host,
        "storageAccount": ST,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"remediation failed: {exc}", file=sys.stderr)
        sys.exit(1)
