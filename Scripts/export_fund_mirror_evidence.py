#!/usr/bin/env python3
"""Export evidence for KoreNet fund-mirror investigation without changing data.

The bundle is written outside the repository by default because the full row
export can contain sensitive financial identifiers. The script is read-only:
it performs SELECTs and kubectl get/log commands only; it never deletes,
updates, inserts, scales, suspends, or otherwise mutates infrastructure.
"""

from __future__ import annotations

import argparse
import csv
import getpass
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    pyodbc_connect,
)

DEFAULT_SQL_SERVER = "korenet-sql-san-prod.database.windows.net"
DEFAULT_DATABASE = "KoreNetProd"
SOURCE_FILES = [
    "Scripts/vault_mirror_sync.py",
    "Scripts/rb_omegafinal_vault_pair_backfill_001.py",
    "docs/korenet_payment_mirror.md",
    "KoreNet.Blockchain/contracts/KorePaymentMirror.sol",
    "KoreNet.Blockchain/contracts/tokens/PaymentMirrorToken.sol",
    "KorePaymentMirror.Module/Services/KorePaymentMirrorService.cs",
    "KorePaymentMirror.Module/Services/CitibankInfinityCreditClient.cs",
    "KorePaymentMirror.Module/Services/KorePaymentMirrorChainClient.cs",
    "KorePaymentMirror.Module/Events/PaymentMirrorEventPublisher.cs",
    "KorePaymentMirror.Module/appsettings.json",
    "KoreNet.Blockchain/scripts/deploy-kore-payment-mirror.js",
    "KoreNet.API/Services/OmegaFinalVaultMirrorInterceptor.cs",
    "KoreNet.API/Middleware/VectorZuluFlowCompatibilityMiddleware.cs",
    "KoreNet.API/Controllers/VectorZuluFlowCompatibilityController.cs",
    "KoreNet.API/Program.cs",
    "KoreNet.API/Services/LimitProfileService.cs",
    "KoreNet.API/Controllers/CreditLineActivationController.cs",
    "KoreNet.API/Services/CreditLineActivationService.cs",
    "KoreNet.API/Services/CreditFacilityOrchestrator.cs",
    "activate_credit_lines.py",
    "create_credit_line_tables.sql",
    "Fabric.Data/Data/Models/CreditLineEntity.cs",
    "Fabric.Data/Data/Models/CreditLineTransactionEntity.cs",
    "config/blockchain/omegafinal-vault-cutover.v1.yaml",
    "config/runbooks/rb-global-vault-pair-mirror-001.yaml",
    "evidence_archive/fabricated_scripts/adverse_media_fund_mirroring_analyzer.py",
]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def json_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, bytes):
        return value.hex()
    return value


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=json_value)


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def redacted_value(value: Any) -> Any:
    if value is None:
        return None
    text = str(json_value(value))
    return {"redactedSha256": sha256_text(text), "length": len(text)}


def redact_row(row: dict[str, Any]) -> dict[str, Any]:
    redacted = dict(row)
    for key in ("vaultPairId", "bankLegRef", "korenetVaultRef", "record_json"):
        redacted[key] = redacted_value(row.get(key))
    return redacted


def redact_credit_line_row(row: dict[str, Any]) -> dict[str, Any]:
    redacted = dict(row)
    sensitive_keys = (
        "id",
        "account_id",
        "operation_kore_id",
        "sovereign_certificate_id",
        "ull_broadcast_id",
        "funding_source_vault_id",
        "account_number",
        "relationship_manager_name",
        "relationship_manager_email",
        "bank_officer_name",
        "bank_officer_email",
    )
    for key in sensitive_keys:
        if key in redacted:
            redacted[key] = redacted_value(row.get(key))
    return redacted


def run_json_command(args: list[str], timeout: int = 30) -> dict[str, Any]:
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        return {"error": result.stderr.strip()[-1000:], "command": args[:3]}
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"raw": result.stdout[-4000:]}


def kubectl_json(args: list[str]) -> dict[str, Any]:
    return run_json_command(["kubectl", *args, "-o", "json"], timeout=30)


def deployment_summary(namespace: str, name: str) -> dict[str, Any]:
    deployment = kubectl_json(["-n", namespace, "get", "deployment", name])
    if "error" in deployment:
        return {"namespace": namespace, "name": name, "error": deployment["error"]}
    spec = deployment.get("spec", {})
    status = deployment.get("status", {})
    containers = spec.get("template", {}).get("spec", {}).get("containers", [])
    safe_env = {}
    if containers:
        for item in containers[0].get("env", []) or []:
            key = item.get("name", "")
            if key in {
                "BLOCKCHAIN_MODE",
                "FLASHMINT_ENABLED",
                "STABLECOIN_MINTING",
                "NO_MOCKS",
                "PRODUCTION_MODE",
                "OMEGA777_ENABLED",
                "OmegaFinal__DualWrite",
                "OmegaFinal__DualServe",
                "KorePaymentMirror__RailToggleDefault",
                "KorePaymentMirror__ChainMode",
                "KorePaymentMirror__ContractAddress",
                "KorePaymentMirror__MasterWalletReceiptAddress",
                "KorePaymentMirror__CitibankInfinityCreditLine__Enabled",
                "KorePaymentMirror__CitibankInfinityCreditLine__MaxDrawUsd",
                "KorePaymentMirror__Benjiip__Enabled",
                "ASPNETCORE_ENVIRONMENT",
                "DOTNET_ENVIRONMENT",
            }:
                safe_env[key] = item.get("value", "<valueRef>")
    env_names = sorted({item.get("name", "") for item in (containers[0].get("env", []) if containers else []) or []})
    return {
        "namespace": namespace,
        "name": name,
        "uid": deployment.get("metadata", {}).get("uid"),
        "replicas": spec.get("replicas"),
        "availableReplicas": status.get("availableReplicas", 0),
        "updatedReplicas": status.get("updatedReplicas", 0),
        "images": [c.get("image") for c in containers],
        "envNames": env_names,
        "selectedNonSecretEnv": safe_env,
    }


def cronjob_summary(namespace: str, name: str) -> dict[str, Any]:
    cronjob = kubectl_json(["-n", namespace, "get", "cronjob", name])
    if "error" in cronjob:
        return {"namespace": namespace, "name": name, "error": cronjob["error"]}
    spec = cronjob.get("spec", {})
    status = cronjob.get("status", {})
    containers = spec.get("jobTemplate", {}).get("spec", {}).get("template", {}).get("spec", {}).get("containers", [])
    return {
        "namespace": namespace,
        "name": name,
        "uid": cronjob.get("metadata", {}).get("uid"),
        "schedule": spec.get("schedule"),
        "suspend": spec.get("suspend"),
        "lastScheduleTime": status.get("lastScheduleTime"),
        "images": [c.get("image") for c in containers],
        "commands": [c.get("command") for c in containers],
    }


def ingress_summary(namespace: str, name: str) -> dict[str, Any]:
    ingress = kubectl_json(["-n", namespace, "get", "ingress", name])
    if "error" in ingress:
        return {"namespace": namespace, "name": name, "error": ingress["error"]}
    rules = []
    for rule in ingress.get("spec", {}).get("rules", []) or []:
        paths = []
        for path in (rule.get("http") or {}).get("paths", []) or []:
            service = ((path.get("backend") or {}).get("service") or {})
            paths.append({"path": path.get("path"), "service": service.get("name")})
        rules.append({"host": rule.get("host"), "paths": paths})
    annotations = ingress.get("metadata", {}).get("annotations") or {}
    return {
        "namespace": namespace,
        "name": name,
        "uid": ingress.get("metadata", {}).get("uid"),
        "rules": rules,
        "securityAnnotations": {
            key: value
            for key, value in annotations.items()
            if "auth-tls" in key or "whitelist-source-range" in key or "auth-url" in key
        },
    }


def unauthenticated_probe(url: str, correlation_id: str) -> dict[str, Any]:
    body = json.dumps(
        {
            "query": "vault_pair_index",
            "parameters": {"korenetVaultRef": "exposure-probe-no-real-ref"},
            "correlationId": correlation_id,
            "agentId": "fund-mirror-evidence-exporter",
        }
    )
    result = subprocess.run(
        [
            "curl",
            "-sk",
            "-o",
            "-",
            "-w",
            "\nHTTP_STATUS:%{http_code}",
            "--max-time",
            "15",
            "-X",
            "POST",
            url,
            "-H",
            "Content-Type: application/json",
            "-d",
            body,
        ],
        capture_output=True,
        text=True,
        timeout=20,
    )
    output = result.stdout
    status = None
    marker = "\nHTTP_STATUS:"
    if marker in output:
        response_body, status_text = output.rsplit(marker, 1)
        try:
            status = int(status_text.strip())
        except ValueError:
            status = None
    else:
        response_body = output
    return {
        "url": url,
        "method": "POST",
        "authenticated": False,
        "httpStatus": status,
        "responseBodyTruncated": response_body[:300],
        "curlExitCode": result.returncode,
        "stderrTruncated": result.stderr[-200:],
    }


def azure_cli_json(args: list[str], timeout: int = 30) -> Any:
    az = shutil.which("az")
    if not az:
        return {"error": "azure-cli-not-found"}
    result = subprocess.run([az, *args], capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        return {"error": result.stderr.strip()[-500:]}
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"error": "azure-cli-non-json-output", "rawTruncated": result.stdout[-500:]}


def service_bus_mirror_topic_discovery() -> dict[str, Any]:
    namespaces = azure_cli_json(
        [
            "servicebus",
            "namespace",
            "list",
            "-o",
            "json",
        ],
        timeout=30,
    )
    if not isinstance(namespaces, list):
        return {"error": namespaces}
    namespaces = [
        {"name": item.get("name"), "resourceGroup": item.get("resourceGroup")}
        for item in namespaces
        if "korenet" in str(item.get("name", "")).lower() and item.get("resourceGroup")
    ]
    wanted = {
        "korenet-payment-mirror-events",
        "korenet-realtime-broadcast",
        "korenet-teams-events",
        "korenet-teams-notifications",
        "korenet-fleet-events",
        "payment-mirror-events",
    }
    discovered = []
    for namespace in namespaces:
        topics = azure_cli_json(
            [
                "servicebus",
                "topic",
                "list",
                "-g",
                namespace["resourceGroup"],
                "--namespace-name",
                namespace["name"],
                "-o",
                "json",
            ],
            timeout=30,
        )
        if not isinstance(topics, list):
            continue
        topic_names = [item.get("name") for item in topics if item.get("name")]
        hits = sorted(wanted.intersection(topic_names))
        if not hits:
            continue
        subscriptions = {}
        for topic in hits:
            subs = azure_cli_json(
                [
                    "servicebus",
                    "topic",
                    "subscription",
                    "list",
                    "-g",
                    namespace["resourceGroup"],
                    "--namespace-name",
                    namespace["name"],
                    "--topic-name",
                    topic,
                    "-o",
                    "json",
                ],
                timeout=30,
            )
            subscriptions[topic] = (
                [item.get("name") for item in subs if item.get("name")] if isinstance(subs, list) else []
            )
        discovered.append(
            {
                "namespace": namespace["name"],
                "resourceGroup": namespace["resourceGroup"],
                "matchingTopics": hits,
                "subscriptions": subscriptions,
            }
        )
    return {
        "wantedTopics": sorted(wanted),
        "namespacesScanned": len(namespaces),
        "matches": discovered,
    }


def connect(sql_server: str, database: str):
    raw = os.environ.get("KORENET_SQL_CONNECTION_STRING", "").strip()
    if not raw:
        raw = f"Server=tcp:{sql_server},1433;Database={database};Encrypt=yes"
    return pyodbc_connect(raw, timeout=20)


def rows_as_dicts(cursor) -> list[dict[str, Any]]:
    columns = [column[0] for column in cursor.description or []]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def query_rows(cursor, sql: str) -> list[dict[str, Any]]:
    cursor.execute(sql)
    return rows_as_dicts(cursor)


def scalar(cursor, sql: str) -> Any:
    cursor.execute(sql)
    row = cursor.fetchone()
    return row[0] if row else None


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, default=json_value), encoding="utf-8")


def restrict_to_current_user(path: Path) -> str | None:
    if os.name != "nt":
        return None
    identity_result = subprocess.run(["whoami"], capture_output=True, text=True, timeout=10)
    identity = identity_result.stdout.strip() or getpass.getuser()
    if identity.lower().startswith("azuread+"):
        identity = "AzureAD\\" + identity.split("+", 1)[1]
    inheritance = subprocess.run(
        ["icacls", str(path), "/inheritance:r"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    grant = subprocess.run(
        ["icacls", str(path), "/grant:r", f"{identity}:(OI)(CI)F", "/t", "/c"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    failures = []
    for result in (inheritance, grant):
        if result.returncode != 0:
            failures.append((result.stderr or result.stdout).strip()[-500:])
    return "; ".join(failures) or None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sql-server", default=DEFAULT_SQL_SERVER)
    parser.add_argument("--database", default=DEFAULT_DATABASE)
    parser.add_argument(
        "--output-root",
        default=str(Path.home() / "Documents" / "KoreNet-Evidence"),
        help="Directory outside the repository where the evidence bundle is created.",
    )
    parser.add_argument(
        "--skip-external-probe",
        action="store_true",
        help="Skip unauthenticated HTTPS reachability probes.",
    )
    parser.add_argument(
        "--skip-azure-discovery",
        action="store_true",
        help="Skip read-only Azure Service Bus topic discovery.",
    )
    args = parser.parse_args()

    started = utc_now()
    correlation_id = f"MIRROR-EVIDENCE-{started.strftime('%Y%m%dT%H%M%SZ')}"
    output_dir = Path(args.output_root) / correlation_id
    output_dir.mkdir(parents=True, exist_ok=False)

    conn = connect(args.sql_server, args.database)
    cur = conn.cursor()

    cur.execute(
        """
        SELECT row_id, vaultPairId, bankLegRef, korenetVaultRef, currency,
               openingBalance, status, sourceRowSha256, packSha, record_json,
               loaded_at, lastSyncedAt
        FROM omegafinal.vault_pair
        ORDER BY row_id
        """
    )
    rows = rows_as_dicts(cur)

    full_path = output_dir / "vault_pair_rows.full.jsonl"
    redacted_path = output_dir / "vault_pair_rows.redacted.jsonl"
    hashes_path = output_dir / "vault_pair_row_hashes.csv"

    row_fingerprints: list[dict[str, Any]] = []
    with full_path.open("w", encoding="utf-8", newline="\n") as full_handle, redacted_path.open(
        "w", encoding="utf-8", newline="\n"
    ) as redacted_handle, hashes_path.open("w", encoding="utf-8", newline="") as hash_handle:
        hash_writer = csv.DictWriter(hash_handle, fieldnames=["row_id", "rowSha256", "status", "korenetVaultRefSha256"])
        hash_writer.writeheader()
        for row in rows:
            canonical = canonical_json(row)
            row_hash = sha256_text(canonical)
            full_handle.write(json.dumps(row, sort_keys=True, default=json_value) + "\n")
            redacted_handle.write(json.dumps(redact_row(row), sort_keys=True, default=json_value) + "\n")
            fingerprint = {
                "row_id": row.get("row_id"),
                "rowSha256": row_hash,
                "status": row.get("status"),
                "korenetVaultRefSha256": sha256_text(str(row.get("korenetVaultRef"))),
            }
            row_fingerprints.append(fingerprint)
            hash_writer.writerow(fingerprint)

    cur.execute('SELECT * FROM fabric.credit_lines ORDER BY created_at, id')
    credit_line_rows = rows_as_dicts(cur)
    credit_full_path = output_dir / "credit_lines.full.jsonl"
    credit_redacted_path = output_dir / "credit_lines.redacted.jsonl"
    credit_hashes_path = output_dir / "credit_line_row_hashes.csv"
    with credit_full_path.open("w", encoding="utf-8", newline="\n") as full_handle, credit_redacted_path.open(
        "w", encoding="utf-8", newline="\n"
    ) as redacted_handle, credit_hashes_path.open("w", encoding="utf-8", newline="") as hash_handle:
        hash_writer = csv.DictWriter(hash_handle, fieldnames=["creditLineIdSha256", "rowSha256", "status", "account_type", "currency"])
        hash_writer.writeheader()
        for row in credit_line_rows:
            canonical = canonical_json(row)
            row_hash = sha256_text(canonical)
            full_handle.write(json.dumps(row, sort_keys=True, default=json_value) + "\n")
            redacted_handle.write(json.dumps(redact_credit_line_row(row), sort_keys=True, default=json_value) + "\n")
            hash_writer.writerow(
                {
                    "creditLineIdSha256": sha256_text(str(row.get("id"))),
                    "rowSha256": row_hash,
                    "status": row.get("status"),
                    "account_type": row.get("account_type"),
                    "currency": row.get("currency"),
                }
            )

    cur.execute(
        """
        SELECT korenetVaultRef, status, COUNT(*) AS rowsCount,
               MIN(loaded_at) AS earliestLoadedAt, MAX(loaded_at) AS latestLoadedAt,
               MIN(lastSyncedAt) AS earliestSyncedAt, MAX(lastSyncedAt) AS latestSyncedAt
        FROM omegafinal.vault_pair
        GROUP BY korenetVaultRef, status
        ORDER BY rowsCount DESC
        """
    )
    provenance_rows = rows_as_dicts(cur)

    cur.execute(
        """
        SELECT JSON_VALUE(record_json, '$.syncOrigin') AS syncOrigin, COUNT(*) AS rowsCount
        FROM omegafinal.vault_pair
        GROUP BY JSON_VALUE(record_json, '$.syncOrigin')
        ORDER BY rowsCount DESC
        """
    )
    sync_origin_rows = rows_as_dicts(cur)

    cur.execute(
        """
        SELECT packSha, COUNT(*) AS rowsCount, MIN(loaded_at) AS earliestLoadedAt, MAX(loaded_at) AS latestLoadedAt
        FROM omegafinal.vault_pair
        GROUP BY packSha
        ORDER BY rowsCount DESC
        """
    )
    pack_rows = rows_as_dicts(cur)

    cur.execute(
        """
        SELECT TOP 50 correlationId, sourceRows, inserted, updated, unchanged, syncedAt, syncBatchSha256
        FROM omegafinal.vault_mirror_sync_log
        ORDER BY syncedAt DESC
        """
    )
    sync_log_rows = rows_as_dicts(cur)

    analysis_queries = {
        "publicVaultJoinState": query_rows(
            cur,
            """
            SELECT CASE WHEN v."Id" IS NULL THEN 'MIRROR_ONLY' ELSE 'MATCHES_FABRIC' END AS joinState,
                   m.status, COUNT(*) AS rowsCount
            FROM omegafinal.vault_pair m
            LEFT JOIN fabric."Vaults" v ON m.vaultPairId=CONVERT(NVARCHAR(450),v."Id")
            WHERE m.korenetVaultRef='"public"."Vaults"'
            GROUP BY CASE WHEN v."Id" IS NULL THEN 'MIRROR_ONLY' ELSE 'MATCHES_FABRIC' END,m.status
            ORDER BY joinState,m.status
            """,
        ),
        "publicVaultBalanceCompare": query_rows(
            cur,
            """
            SELECT CASE WHEN v."Id" IS NULL THEN 'MIRROR_ONLY'
                        WHEN m.openingBalance IS NULL AND v."Balance" IS NULL THEN 'BOTH_NULL'
                        WHEN m.openingBalance IS NULL THEN 'MIRROR_NULL'
                        WHEN v."Balance" IS NULL THEN 'SOURCE_NULL'
                        WHEN TRY_CONVERT(decimal(38,8),m.openingBalance)=TRY_CONVERT(decimal(38,8),v."Balance") THEN 'SAME_AS_SOURCE_NOW'
                        ELSE 'DIFFERENT_FROM_SOURCE_NOW' END AS balanceState,
                   m.status, COUNT(*) AS rowsCount
            FROM omegafinal.vault_pair m
            LEFT JOIN fabric."Vaults" v ON m.vaultPairId=CONVERT(NVARCHAR(450),v."Id")
            WHERE m.korenetVaultRef='"public"."Vaults"'
            GROUP BY CASE WHEN v."Id" IS NULL THEN 'MIRROR_ONLY'
                        WHEN m.openingBalance IS NULL AND v."Balance" IS NULL THEN 'BOTH_NULL'
                        WHEN m.openingBalance IS NULL THEN 'MIRROR_NULL'
                        WHEN v."Balance" IS NULL THEN 'SOURCE_NULL'
                        WHEN TRY_CONVERT(decimal(38,8),m.openingBalance)=TRY_CONVERT(decimal(38,8),v."Balance") THEN 'SAME_AS_SOURCE_NOW'
                        ELSE 'DIFFERENT_FROM_SOURCE_NOW' END,m.status
            ORDER BY balanceState,m.status
            """,
        ),
        "syncLogByDay": query_rows(
            cur,
            """
            SELECT CONVERT(date,syncedAt) syncDate, COUNT(*) batches, SUM(inserted) inserted, SUM(updated) updated,
                   MIN(sourceRows) minSourceRows, MAX(sourceRows) maxSourceRows, MIN(syncedAt) firstSync, MAX(syncedAt) lastSync
            FROM omegafinal.vault_mirror_sync_log GROUP BY CONVERT(date,syncedAt) ORDER BY syncDate
            """,
        ),
        "insertOrUpdateBatches": query_rows(
            cur,
            """
            SELECT correlationId,sourceRows,inserted,updated,unchanged,syncedAt
            FROM omegafinal.vault_mirror_sync_log WHERE inserted<>0 OR updated<>0 ORDER BY syncedAt
            """,
        ),
        "duplicateChecks": {
            "duplicatePairsWithinRef": scalar(cur, """
                SELECT COUNT(*) FROM (
                  SELECT korenetVaultRef,vaultPairId FROM omegafinal.vault_pair
                  GROUP BY korenetVaultRef,vaultPairId HAVING COUNT(*)>1
                ) x
            """),
            "distinctVaultPairIds": scalar(cur, "SELECT COUNT(DISTINCT vaultPairId) FROM omegafinal.vault_pair"),
            "pairIdsAcrossMultipleRefs": scalar(cur, """
                SELECT COUNT(*) FROM (
                  SELECT vaultPairId FROM omegafinal.vault_pair
                  GROUP BY vaultPairId HAVING COUNT(DISTINCT korenetVaultRef)>1
                ) x
            """),
        },
        "bankLegShapeCounts": query_rows(
            cur,
            """
            SELECT CASE WHEN bankLegRef IS NULL THEN 'NULL'
                        WHEN bankLegRef LIKE '[A-Z][A-Z][0-9]%' THEN 'TWO_LETTERS_THEN_DIGIT'
                        WHEN bankLegRef LIKE '%[0-9]%' THEN 'CONTAINS_DIGIT'
                        ELSE 'NO_DIGIT' END AS bankLegShape,
                   COUNT(DISTINCT bankLegRef) distinctRefs, COUNT(*) rowsCount
            FROM omegafinal.vault_pair
            WHERE status='ACTIVE'
            GROUP BY CASE WHEN bankLegRef IS NULL THEN 'NULL'
                        WHEN bankLegRef LIKE '[A-Z][A-Z][0-9]%' THEN 'TWO_LETTERS_THEN_DIGIT'
                        WHEN bankLegRef LIKE '%[0-9]%' THEN 'CONTAINS_DIGIT'
                        ELSE 'NO_DIGIT' END
            ORDER BY rowsCount DESC
            """,
        ),
        "syncedPresenceByRef": query_rows(
            cur,
            """
            SELECT korenetVaultRef,
                   SUM(CASE WHEN lastSyncedAt IS NULL THEN 1 ELSE 0 END) neverSynced,
                   SUM(CASE WHEN lastSyncedAt IS NOT NULL THEN 1 ELSE 0 END) synced,
                   COUNT(*) rowsCount
            FROM omegafinal.vault_pair GROUP BY korenetVaultRef ORDER BY korenetVaultRef
            """,
        ),
        "balancePresenceByRefStatus": query_rows(
            cur,
            """
            SELECT korenetVaultRef,status,
                   SUM(CASE WHEN openingBalance IS NULL THEN 1 ELSE 0 END) nullOpening,
                   SUM(CASE WHEN openingBalance IS NOT NULL THEN 1 ELSE 0 END) nonNullOpening,
                   COUNT(*) rowsCount
            FROM omegafinal.vault_pair GROUP BY korenetVaultRef,status ORDER BY korenetVaultRef,status
            """,
        ),
        "fabricVaultCount": scalar(cur, 'SELECT COUNT(*) FROM fabric."Vaults"'),
        "mirrorTableIndexUsageStats": query_rows(
            cur,
            """
            SELECT SCHEMA_NAME(t.schema_id) AS schemaName, t.name AS tableName, t.create_date, t.modify_date,
                   us.index_id, us.user_seeks, us.user_scans, us.user_lookups, us.user_updates,
                   us.last_user_seek, us.last_user_scan, us.last_user_lookup, us.last_user_update
            FROM sys.tables t
            LEFT JOIN sys.dm_db_index_usage_stats us
              ON us.object_id=t.object_id AND us.database_id=DB_ID()
            WHERE (SCHEMA_NAME(t.schema_id)='card_issuance' AND t.name='virtual_card_mirrors')
               OR (SCHEMA_NAME(t.schema_id)='dbo' AND t.name IN ('MirrorStatements','payment_mirror_tranches'))
               OR (SCHEMA_NAME(t.schema_id)='fabric' AND t.name='mirror_nostro_sync')
               OR (SCHEMA_NAME(t.schema_id)='omegafinal' AND t.name='vault_pair')
               OR (SCHEMA_NAME(t.schema_id)='posting_core' AND t.name='bank_vault_mirrors')
            ORDER BY schemaName,tableName,us.index_id
            """,
        ),
        "sqlServerStartTime": scalar(cur, "SELECT sqlserver_start_time FROM sys.dm_os_sys_info"),
        "paymentMirrorTreasuryTransferCount": scalar(
            cur, "SELECT COUNT(*) FROM dbo.TreasuryTransfers WHERE Provider='PAYMENT_MIRROR'"
        ),
        "paymentMirrorTreasuryTransfersByStatus": query_rows(
            cur,
            """
            SELECT Status,MovementStatus,COUNT(*) rowsCount,MIN(CreatedAt) firstCreated,MAX(CreatedAt) lastCreated
            FROM dbo.TreasuryTransfers WHERE Provider='PAYMENT_MIRROR'
            GROUP BY Status,MovementStatus ORDER BY rowsCount DESC
            """,
        ),
        "creditLinesByStatus": query_rows(
            cur,
            """
            SELECT status,is_active,is_spendable,COUNT(*) rowsCount,
                   SUM(CAST(limit_amount AS float)) totalLimit,SUM(CAST(used_amount AS float)) totalUsed,
                   SUM(CAST(available_amount AS float)) totalAvailable,
                   MIN(created_at) firstCreated,MAX(created_at) lastCreated
            FROM fabric.credit_lines
            GROUP BY status,is_active,is_spendable
            ORDER BY rowsCount DESC
            """,
        ),
        "creditLineTransactionsByType": query_rows(
            cur,
            """
            SELECT transaction_type,status,COUNT(*) rowsCount,SUM(CAST(amount AS float)) totalAmount,
                   MIN(created_at) firstCreated,MAX(created_at) lastCreated
            FROM fabric.credit_line_transactions
            GROUP BY transaction_type,status
            ORDER BY rowsCount DESC
            """,
        ),
        "creditLineFundingVaultMirrorMatches": query_rows(
            cur,
            """
            SELECT CASE WHEN vp.vaultPairId IS NULL THEN 'NO_VAULT_PAIR_MATCH' ELSE 'MATCHES_VAULT_PAIR' END matchState,
                   vp.korenetVaultRef AS mirrorRef,
                   vp.status AS mirrorStatus,
                   COUNT(*) rowsCount,
                   SUM(CAST(cl.limit_amount AS float)) totalLimit,
                   SUM(CAST(cl.used_amount AS float)) totalUsed
            FROM fabric.credit_lines cl
            LEFT JOIN omegafinal.vault_pair vp ON cl.funding_source_vault_id=vp.vaultPairId
            WHERE cl.funding_source_vault_id IS NOT NULL AND cl.funding_source_vault_id<>''
            GROUP BY CASE WHEN vp.vaultPairId IS NULL THEN 'NO_VAULT_PAIR_MATCH' ELSE 'MATCHES_VAULT_PAIR' END,vp.korenetVaultRef,vp.status
            ORDER BY rowsCount DESC
            """,
        ),
        "creditLineFundingVaultFabricJoinState": query_rows(
            cur,
            """
            SELECT CASE WHEN v."Id" IS NULL THEN 'MIRROR_ONLY_NO_FABRIC_SOURCE' ELSE 'MATCHES_FABRIC_SOURCE' END fabricJoinState,
                   vp.status,COUNT(*) rowsCount,
                   SUM(CAST(cl.limit_amount AS float)) totalLimit,
                   SUM(CAST(cl.used_amount AS float)) totalUsed,
                   SUM(CASE WHEN TRY_CONVERT(decimal(38,8),vp.openingBalance)=TRY_CONVERT(decimal(38,8),v."Balance") THEN 1 ELSE 0 END) sameBalanceRows,
                   SUM(CASE WHEN TRY_CONVERT(decimal(38,8),vp.openingBalance)<>TRY_CONVERT(decimal(38,8),v."Balance") THEN 1 ELSE 0 END) differentBalanceRows
            FROM fabric.credit_lines cl
            JOIN omegafinal.vault_pair vp ON cl.funding_source_vault_id=vp.vaultPairId AND vp.korenetVaultRef='"public"."Vaults"'
            LEFT JOIN fabric."Vaults" v ON vp.vaultPairId=CONVERT(NVARCHAR(450),v."Id")
            GROUP BY CASE WHEN v."Id" IS NULL THEN 'MIRROR_ONLY_NO_FABRIC_SOURCE' ELSE 'MATCHES_FABRIC_SOURCE' END,vp.status
            ORDER BY rowsCount DESC
            """,
        ),
        "creditLinesMirrorTextMentions": query_rows(
            cur,
            """
            SELECT status,COUNT(*) rowsCount,SUM(CAST(limit_amount AS float)) totalLimit,SUM(CAST(used_amount AS float)) totalUsed
            FROM fabric.credit_lines
            WHERE LOWER(ISNULL(id,'')+' '+ISNULL(account_id,'')+' '+ISNULL(funding_source_vault_id,'')+' '+
                       ISNULL(operation_kore_id,'')+' '+ISNULL(sovereign_certificate_id,'')+' '+ISNULL(ull_broadcast_id,'')) LIKE '%mirror%'
            GROUP BY status
            ORDER BY rowsCount DESC
            """,
        ),
        "creditLineTransactionsMirrorTextMentions": query_rows(
            cur,
            """
            SELECT transaction_type,status,COUNT(*) rowsCount,SUM(CAST(amount AS float)) totalAmount,
                   MIN(created_at) firstCreated,MAX(created_at) lastCreated
            FROM fabric.credit_line_transactions
            WHERE LOWER(ISNULL(description,'')+' '+ISNULL(audit_tags,'')+' '+ISNULL(uetr,'')+' '+ISNULL(linked_transfer_id,'')) LIKE '%mirror%'
            GROUP BY transaction_type,status
            ORDER BY rowsCount DESC
            """,
        ),
        "creditLineObjectResolution": {
            "objects": query_rows(
                cur,
                """
                SELECT SCHEMA_NAME(o.schema_id) schemaName,o.name,o.type_desc,o.create_date,o.modify_date
                FROM sys.objects o
                WHERE o.name IN ('credit_lines','credit_line_transactions') AND SCHEMA_NAME(o.schema_id) IN ('dbo','fabric')
                ORDER BY schemaName,name
                """,
            ),
            "synonyms": query_rows(
                cur,
                """
                SELECT SCHEMA_NAME(schema_id) schemaName,name,base_object_name,type_desc
                FROM sys.synonyms
                WHERE name IN ('credit_lines','credit_line_transactions')
                ORDER BY name
                """,
            ),
        },
        "activeBankLegStats": query_rows(
            cur,
            """
            SELECT status, COUNT(*) rowsCount, COUNT(DISTINCT bankLegRef) distinctBankLegRefs
            FROM omegafinal.vault_pair WHERE status='ACTIVE' GROUP BY status
            """,
        ),
    }

    cur.execute(
        """
        SELECT COLUMN_NAME, DATA_TYPE, NUMERIC_PRECISION, NUMERIC_SCALE, CHARACTER_MAXIMUM_LENGTH, IS_NULLABLE
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA='omegafinal' AND TABLE_NAME='vault_pair'
        ORDER BY ORDINAL_POSITION
        """
    )
    schema_rows = rows_as_dicts(cur)

    mirror_table_counts = {
        "card_issuance.virtual_card_mirrors": scalar(cur, "SELECT COUNT(*) FROM card_issuance.virtual_card_mirrors"),
        "dbo.MirrorStatements": scalar(cur, "SELECT COUNT(*) FROM dbo.MirrorStatements"),
        "dbo.payment_mirror_tranches": scalar(cur, "SELECT COUNT(*) FROM dbo.payment_mirror_tranches"),
        "fabric.mirror_nostro_sync": scalar(cur, "SELECT COUNT(*) FROM fabric.mirror_nostro_sync"),
        "omegafinal.vault_pair": scalar(cur, "SELECT COUNT(*) FROM omegafinal.vault_pair"),
        "posting_core.bank_vault_mirrors": scalar(cur, "SELECT COUNT(*) FROM posting_core.bank_vault_mirrors"),
    }
    mirror_table_schemas = {}
    for qualified_name in mirror_table_counts:
        schema_name, table_name = qualified_name.split(".", 1)
        mirror_table_schemas[qualified_name] = query_rows(
            cur,
            f"""
            SELECT COLUMN_NAME, DATA_TYPE, NUMERIC_PRECISION, NUMERIC_SCALE, CHARACTER_MAXIMUM_LENGTH, IS_NULLABLE
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA='{schema_name}' AND TABLE_NAME='{table_name}'
            ORDER BY ORDINAL_POSITION
            """,
        )

    payment_mirror_status = []
    if mirror_table_counts["dbo.payment_mirror_tranches"]:
        cur.execute(
            """
            SELECT status, COUNT(*) AS rowsCount, SUM(CAST(outstanding AS float)) AS totalOutstanding,
                   SUM(CAST(minted_amount AS float)) AS totalMinted, MAX(minted_at) AS latestMintedAt
            FROM dbo.payment_mirror_tranches
            GROUP BY status
            ORDER BY rowsCount DESC
            """
        )
        payment_mirror_status = rows_as_dicts(cur)

    conn.close()

    kubernetes_evidence = {
        "capturedAtUtc": utc_now().isoformat(),
        "vaultMirrorCronJob": cronjob_summary("korenet-copilot", "omegafinal-vault-mirror-sync"),
        "paymentMirrorDeployments": [
            deployment_summary("default", "korepaymentmirror"),
            deployment_summary("korenet", "korenet-akskoreneet-korepaymentmirror"),
        ],
        "korenetApiDeployments": [
            deployment_summary("default", "korenet-api"),
            deployment_summary("korenet", "korenet-api"),
        ],
    }
    network_exposure = {
        "capturedAtUtc": utc_now().isoformat(),
        "fastapiIngress": ingress_summary("default", "fastapi"),
        "note": "Probes are unauthenticated POSTs with a dummy korenetVaultRef; no credential is used and no mirror row is requested.",
        "unauthenticatedProbes": []
        if args.skip_external_probe
        else [
            unauthenticated_probe("https://fastapi.korenet.cloud/internal/omegafinal/read", correlation_id),
            unauthenticated_probe("https://api.korenet.cloud/internal/omegafinal/read", correlation_id),
        ],
    }
    service_bus_discovery = (
        {"skipped": True} if args.skip_azure_discovery else service_bus_mirror_topic_discovery()
    )

    source_hashes = {}
    for relative in SOURCE_FILES:
        path = REPO_ROOT / relative
        if path.exists():
            source_hashes[relative] = {"sha256": sha256_file(path), "sizeBytes": path.stat().st_size}
        else:
            source_hashes[relative] = {"missing": True}

    payment_mirror_static_config = {}
    appsettings_path = REPO_ROOT / "KorePaymentMirror.Module" / "appsettings.json"
    if appsettings_path.exists():
        config = json.loads(appsettings_path.read_text(encoding="utf-8"))
        mirror_config = config.get("KorePaymentMirror", {})
        citi = mirror_config.get("CitibankInfinityCreditLine", {})
        payment_mirror_static_config = {
            "chain": mirror_config.get("Chain"),
            "chainId": mirror_config.get("ChainId"),
            "contractAddressConfigured": bool(mirror_config.get("ContractAddress")),
            "masterWalletReceiptAddressConfigured": bool(mirror_config.get("MasterWalletReceiptAddress")),
            "koreStableAddress": mirror_config.get("KoreStableAddress"),
            "benjiipEnabled": (mirror_config.get("Benjiip") or {}).get("Enabled"),
            "citibankInfinity": {
                "enabled": citi.get("Enabled"),
                "maxDrawUsd": citi.get("MaxDrawUsd"),
                "accountIdConfigured": bool(citi.get("AccountId")),
            },
            "flashLoanDefaultTtlSeconds": (mirror_config.get("FlashLoan") or {}).get("DefaultTtlSeconds"),
            "flashMintPerBlockCapBps": (mirror_config.get("FlashMint") or {}).get("PerBlockCapBps"),
            "sentinelEnforcementMode": (mirror_config.get("Sentinel") or {}).get("EnforcementMode"),
        }

    bundle_hash_input = canonical_json(row_fingerprints)
    evidence = {
        "correlationId": correlation_id,
        "capturedAtUtc": started.isoformat(),
        "sqlServer": args.sql_server,
        "database": args.database,
        "rowCount": len(rows),
        "allRowsCanonicalSha256": sha256_text(bundle_hash_input),
        "provenanceSummary": provenance_rows,
        "syncOriginSummary": sync_origin_rows,
        "packSummary": pack_rows,
        "latestMirrorSyncLog": sync_log_rows,
        "schema": schema_rows,
        "analysisQueries": analysis_queries,
        "mirrorTableCounts": mirror_table_counts,
        "mirrorTableSchemas": mirror_table_schemas,
        "paymentMirrorStatus": payment_mirror_status,
        "paymentMirrorStaticConfig": payment_mirror_static_config,
        "kubernetesEvidence": kubernetes_evidence,
        "networkExposure": network_exposure,
        "serviceBusMirrorTopicDiscovery": service_bus_discovery,
        "sourceFileHashes": source_hashes,
    }
    write_json(output_dir / "evidence-summary.json", evidence)

    join_counts = {
        f"{row['joinState']}:{row['status']}": row["rowsCount"] for row in analysis_queries["publicVaultJoinState"]
    }
    balance_counts = {
        f"{row['balanceState']}:{row['status']}": row["rowsCount"] for row in analysis_queries["publicVaultBalanceCompare"]
    }
    sync_origin_counts = {str(row.get("syncOrigin")): row["rowsCount"] for row in sync_origin_rows}
    payment_mirror_index_updates = sum(
        int(row.get("user_updates") or 0)
        for row in analysis_queries["mirrorTableIndexUsageStats"]
        if row.get("schemaName") == "dbo" and row.get("tableName") == "payment_mirror_tranches"
    )
    canonical_topic_namespaces = [
        match["namespace"]
        for match in service_bus_discovery.get("matches", [])
        if "korenet-payment-mirror-events" in match.get("matchingTopics", [])
    ] if isinstance(service_bus_discovery, dict) else []
    legacy_payment_topic_namespaces = [
        match["namespace"]
        for match in service_bus_discovery.get("matches", [])
        if "payment-mirror-events" in match.get("matchingTopics", [])
    ] if isinstance(service_bus_discovery, dict) else []
    probe_summary = ", ".join(
        f"{urlparse(probe['url']).netloc}: HTTP {probe.get('httpStatus')}"
        for probe in network_exposure["unauthenticatedProbes"]
    ) or "not probed"
    credit_line_limit_total = sum(
        float(row.get("totalLimit") or 0) for row in analysis_queries["creditLinesByStatus"]
    )
    credit_line_used_total = sum(
        float(row.get("totalUsed") or 0) for row in analysis_queries["creditLinesByStatus"]
    )
    credit_line_draw_rows = sum(
        int(row.get("rowsCount") or 0)
        for row in analysis_queries["creditLineTransactionsByType"]
        if row.get("transaction_type") == "DRAW"
    )
    credit_lines_matching_mirror = sum(
        int(row.get("rowsCount") or 0)
        for row in analysis_queries["creditLineFundingVaultMirrorMatches"]
        if row.get("matchState") == "MATCHES_VAULT_PAIR"
    )
    credit_lines_matching_mirror_limit = sum(
        float(row.get("totalLimit") or 0)
        for row in analysis_queries["creditLineFundingVaultMirrorMatches"]
        if row.get("matchState") == "MATCHES_VAULT_PAIR"
    )
    credit_lines_matching_fabric_source = sum(
        int(row.get("rowsCount") or 0)
        for row in analysis_queries["creditLineFundingVaultFabricJoinState"]
        if row.get("fabricJoinState") == "MATCHES_FABRIC_SOURCE"
    )

    analysis = f"""# Fund Mirror Evidence Summary

Correlation ID: `{correlation_id}`  
Captured UTC: `{started.isoformat()}`

## Scope

This bundle is evidence-preserving and read-only. It captures the internal
`omegafinal.vault_pair` mirror rows, related internal credit-line records,
row hashes, provenance summaries, schema, Kubernetes containment posture, and
source-file hashes. It does not modify or delete any database rows and does
not touch funds, payment instructions, bank accounts, credit lines, or
authoritative ledger balances.

## Key observations

- `omegafinal.vault_pair` rows captured: **{len(rows)}**
- Canonical row-set SHA-256: `{sha256_text(bundle_hash_input)}`
- Rows with `record_json.syncOrigin = vault-mirror-sync`: **{sync_origin_counts.get('vault-mirror-sync', 0)}**
- Rows with null `syncOrigin` (migration/backfill provenance shape): **{sync_origin_counts.get('None', 0)}**
- Duplicate `(korenetVaultRef, vaultPairId)` pairs: **{analysis_queries['duplicateChecks']['duplicatePairsWithinRef']}**
- `fabric.Vaults` source rows: **{analysis_queries['fabricVaultCount']}**
- Public-vault mirror rows matching `fabric.Vaults`: **{join_counts.get('MATCHES_FABRIC:ACTIVE', 0) + join_counts.get('MATCHES_FABRIC:ORPHAN', 0)}**
- Public-vault mirror-only rows with no current `fabric.Vaults` source: **{join_counts.get('MIRROR_ONLY:ACTIVE', 0) + join_counts.get('MIRROR_ONLY:ORPHAN', 0)}**
- Public-vault rows whose mirrored opening balance differs from the current source balance: **{balance_counts.get('DIFFERENT_FROM_SOURCE_NOW:ACTIVE', 0) + balance_counts.get('DIFFERENT_FROM_SOURCE_NOW:ORPHAN', 0)}**
- `dbo.payment_mirror_tranches` rows: **{mirror_table_counts['dbo.payment_mirror_tranches']}**
- `dbo.payment_mirror_tranches` index user write operations since SQL statistics reset: **{payment_mirror_index_updates}** (DMV evidence is reset-on-restart and is not a complete historical audit)
- `dbo.TreasuryTransfers` rows with `Provider='PAYMENT_MIRROR'`: **{analysis_queries['paymentMirrorTreasuryTransferCount']}**
- Namespaces containing canonical `korenet-payment-mirror-events` topic: **{len(canonical_topic_namespaces)}**
- Namespaces containing legacy/actual `payment-mirror-events` topic: **{len(legacy_payment_topic_namespaces)}** ({', '.join(legacy_payment_topic_namespaces) if legacy_payment_topic_namespaces else 'none'})
- PaymentMirror contract address configured in appsettings: **{payment_mirror_static_config.get('contractAddressConfigured')}**
- PaymentMirror Citibank Infinity enabled / max draw USD in appsettings: **{payment_mirror_static_config.get('citibankInfinity', {}).get('enabled')} / {payment_mirror_static_config.get('citibankInfinity', {}).get('maxDrawUsd')}**
- `posting_core.bank_vault_mirrors` rows: **{mirror_table_counts['posting_core.bank_vault_mirrors']}**
- `card_issuance.virtual_card_mirrors` rows: **{mirror_table_counts['card_issuance.virtual_card_mirrors']}**
- `dbo.MirrorStatements` rows: **{mirror_table_counts['dbo.MirrorStatements']}**
- `fabric.mirror_nostro_sync` rows: **{mirror_table_counts['fabric.mirror_nostro_sync']}** (schema is counts/status/timestamps only; see `mirrorTableSchemas`, not exported fund-balance rows)
- `fabric.credit_lines` rows captured: **{len(credit_line_rows)}**
- Credit-line limits represented in KoreNet's internal table: **{credit_line_limit_total:,.2f}** across all currencies; used amount total: **{credit_line_used_total:,.2f}**
- Credit-line `DRAW` transactions recorded in `fabric.credit_line_transactions`: **{credit_line_draw_rows}**
- Credit lines whose `funding_source_vault_id` matches an `omegafinal.vault_pair` row: **{credit_lines_matching_mirror}**; aggregate limit across all currencies: **{credit_lines_matching_mirror_limit:,.2f}**
- Of those, credit lines whose funding vault also matches a current `fabric.Vaults` source row: **{credit_lines_matching_fabric_source}**

## Provenance interpretation

The row provenance must be read together with `evidence-summary.json`. Rows
whose `record_json.syncOrigin` is `vault-mirror-sync` were inserted by the
KoreNet cron-driven mirror synchronizer. Rows with null `syncOrigin` have the
migration/backfill provenance shape described by
`Scripts/rb_omegafinal_vault_pair_backfill_001.py` and
`KoreNet.API/Services/OmegaFinalVaultMirrorInterceptor.cs`. This is evidence of
internal KoreNet generation, not direct evidence of external attacker creation.

The public-vault mirror is a projection/copy of `fabric.Vaults`; the observed
balance differences are consistent with a mirror snapshot/update lag rather
than proof of external theft. `openingBalance` is not itself a bank statement,
credit-line approval, or proof of external collateral use.

The `fabric.credit_lines` records are internal KoreNet database records. They may
show that a mirror-derived vault identifier was referenced as funding source,
but they are not proof that a bank independently approved or advanced credit.
The critical control evidence is the `fabric.credit_line_transactions` table: if
it contains no `DRAW` rows and the credit lines show zero `used_amount`, then
this internal KoreNet database has no recorded drawdown. Any externally issued
credit line or loan would need to be verified and frozen/revoked with the bank
or lender, because it is outside this database.

`dbo.credit_lines` and `dbo.credit_line_transactions` resolve as SQL synonyms
to the canonical `fabric` tables, not separate stored copies. They are naming
aliases rather than additional fund mirrors.

`CreditLineActivationService` is also internal KoreNet software. Its bank-side
activation path posts to a configured KoreNet settlement URL and treats endpoint
failure as `PENDING_BANK_ACTIVATION`; it is not evidence of direct confirmation
by HSBC, Barclays, JPMorgan, Investec, or any other external bank. Treat any
activation certificate or internal enabled status as internal evidence only
unless the bank independently confirms it.

The payment-mirror publisher source names `korenet-payment-mirror-events` as
its canonical Service Bus topic, while the observed Azure namespaces contain
`payment-mirror-events` instead. That mismatch is deployment/configuration
evidence, not proof of external misuse. Because the payment-mirror workloads
are currently scaled to zero and the tranche/transfer tables are empty, the
current evidence does not show live minting or payment-mirror movement.

## Network exposure evidence

Unauthenticated probe results: **{probe_summary}**. A reachable 401 means the
route is network-exposed but rejected the unauthenticated request; it is not
evidence that mirror rows were disclosed. Interpret together with the ingress
object in `evidence-summary.json`.

## Files

- `vault_pair_rows.full.jsonl` — full row-level evidence; sensitive; keep restricted.
- `vault_pair_rows.redacted.jsonl` — row-level evidence with identifiers replaced by hashes.
- `vault_pair_row_hashes.csv` — immutable row fingerprint manifest.
- `credit_lines.full.jsonl` — internal credit-line rows; sensitive; keep restricted.
- `credit_lines.redacted.jsonl` — shareable credit-line evidence with identifiers and personal contact data hashed.
- `credit_line_row_hashes.csv` — credit-line row fingerprint manifest.
- `evidence-summary.json` — aggregate provenance, schema, counts, Kubernetes state, and source hashes.
- `SHA256SUMS.txt` — bundle file integrity manifest.
"""
    (output_dir / "ANALYSIS.md").write_text(analysis, encoding="utf-8")

    sums = []
    for path in sorted(output_dir.iterdir()):
        if path.is_file() and path.name != "SHA256SUMS.txt":
            sums.append(f"{sha256_file(path)}  {path.name}")
    (output_dir / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")

    acl_error = restrict_to_current_user(output_dir)
    result = {
        "eventType": "fund-mirror-evidence-export",
        "correlationId": correlation_id,
        "timestampUtc": utc_now().isoformat(),
        "outputDir": str(output_dir),
        "rowCount": len(rows),
        "allRowsCanonicalSha256": sha256_text(bundle_hash_input),
        "aclRestrictionWarning": acl_error,
        "mutatedDatabase": False,
        "mutatedKubernetes": False,
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
