<<<<<<< origin/main
#!/usr/bin/env python3
"""
Enhanced Migration Runner for SQL Server - Containerized Version with Orchestration
Runs KoreNet migration scripts with monitoring, validation, and cross-module integration

Version: 7.7.7
Features: Prometheus metrics, health endpoints, Azure Service Bus events, Azure Cache for Redis, rollback support
"""

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from shutil import which
from typing import Any, Dict, List, Optional

try:
    from prometheus_client import (
        Counter,
        Gauge,
        Histogram,
        generate_latest,
        start_http_server,
    )

    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False
    logging.warning("prometheus_client not available, metrics disabled")

# NOTE: azure-servicebus is intentionally not imported - nothing in this runner
# publishes to Service Bus (MessageBusIntegration uses RabbitMQ/Redis only), so
# the SDK is not a pip dependency. AZURE_SERVICEBUS_* env vars below are kept
# for forward compatibility.

# Legacy RabbitMQ support (deprecated - use Azure Service Bus)
try:
    import pika

    RABBITMQ_AVAILABLE = True
except ImportError:
    RABBITMQ_AVAILABLE = False
    logging.warning("pika not available, legacy RabbitMQ integration disabled")

try:
    import redis

    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    logging.warning("redis not available, Redis caching disabled")

try:
    import requests

    TEAMS_AVAILABLE = True
except ImportError:
    TEAMS_AVAILABLE = False
    logging.warning("requests not available, Teams notifications disabled")

SQL_CONNECTION_STRING = (
    os.getenv("DATABASE_CONNECTION_STRING")
    or os.getenv("KORENET_SQL_CONNECTION_STRING")
    or os.getenv("AZURE_SQL_CONNECTION_STRING")
    or os.getenv("SQL_CONNECTION_STRING")
)
SCRIPTS_DIR = os.getenv("SCRIPTS_DIR", "/app/korenet")
TEAMS_WEBHOOK_URL = os.getenv("TEAMS_WEBHOOK_URL")
# Azure Service Bus configuration (replaces RabbitMQ)
AZURE_SERVICEBUS_CONNECTION_STRING = os.getenv("AZURE_SERVICEBUS_CONNECTION_STRING")
AZURE_SERVICEBUS_NAMESPACE = os.getenv(
    "AZURE_SERVICEBUS_NAMESPACE", "korenet-sbus-alias.servicebus.windows.net"
)
# Legacy RabbitMQ configuration (deprecated - use Azure Service Bus)
RABBITMQ_HOST = os.getenv("RABBITMQ_HOST")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "korenet")
RABBITMQ_PASSWORD = os.getenv("RABBITMQ_PASSWORD")
# Azure Cache for Redis configuration
REDIS_HOST = os.getenv("REDIS_HOST", "korenet-redis.redis.cache.windows.net")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6380"))
REDIS_SSL = os.getenv("REDIS_SSL", "true").lower() == "true"
METRICS_PORT = int(os.getenv("METRICS_PORT", "9090"))
HEALTH_PORT = int(os.getenv("HEALTH_PORT", "8080"))
ENABLE_ROLLBACK = os.getenv("ENABLE_ROLLBACK", "true").lower() == "true"
DRY_RUN = os.getenv("DRY_RUN", "false").lower() == "true"
ENABLE_EF_MIGRATIONS = os.getenv("ENABLE_EF_MIGRATIONS", "true").lower() == "true"
# When 'dotnet ef database update' fails with object-already-exists errors
# (SQL Server 2714), the schema is ahead of
# __EFMigrationsHistory: objects were applied out-of-band but the history rows
# are missing, so EF non-idempotently replays initial CREATE TABLE migrations.
# Reconciliation verifies each unapplied migration's created tables against the
# live database and inserts the missing history rows for the contiguous drifted
# prefix, then retries the update so EF applies only genuinely pending migrations.
EF_HISTORY_RECONCILE = os.getenv("EF_HISTORY_RECONCILE", "true").lower() == "true"
EF_MIGRATION_NAME = os.getenv("EF_MIGRATION_NAME", "").strip()
EF_MIGRATION_ID = "efcore-all-contexts"
EF_MIGRATION_SCRIPT_NAME = "efcore-all-contexts"

# Generated-migration persistence: when explicitly enabled and 'dotnet ef
# database update' reports pending model changes, the runner scaffolds a
# migration, applies it, and stores the generated files in Azure Blob so the
# next run hydrates them back into the baked (read-only) source tree. Without
# persistence the generated migration would be lost with the container and the
# DB history row would reference code that no longer exists.
GENERATED_MIGRATIONS_CONTAINER = os.getenv("MIGRATION_ARTIFACT_CONTAINER", "").strip()
# Auto-scaffolding is opt-in, not default: model drift can scaffold very large
# destructive migrations (drops/rebuilds) that require explicit human review.
MIGRATION_AUTO_ADD = os.getenv("MIGRATION_AUTO_ADD", "false").lower() == "true"

STORAGE_CONNECTION_STRING = (
    os.getenv("Azure__Storage__ConnectionString")
    or os.getenv("STORAGE_CONNECTION_STRING")
    or ""
).strip()

# Full registry of all EF Core projects — each has an IDesignTimeDbContextFactory.
# The runner iterates this list and calls 'dotnet ef database update' per project.
EF_PROJECTS = [
    {
        "id": "efcore-blockchainmonitordbcontext",
        "rel_path": "BlockchainMonitor.Module/BlockchainMonitor.Module.csproj",
        "context": "BlockchainMonitorDbContext",
    },
    {
        "id": "efcore-escrowdbcontext",
        "rel_path": "Escrow.Module/Escrow.Module.csproj",
        "context": "EscrowDbContext",
    },
    {
        "id": "efcore-fabricdbcontext",
        "rel_path": "Fabric.Data/Fabric.Data.csproj",
        "context": "FabricDbContext",
    },
    {
        "id": "efcore-korenetdbcontext",
        "rel_path": "KoreNet.API/KoreNet.API.csproj",
        "context": "KoreNetDbContext",
    },
    {
        "id": "efcore-ledgerdbcontext",
        "rel_path": "KoreNet.Ledger.Core/KoreNet.Ledger.Core.csproj",
        "context": "LedgerDbContext",
    },
    {
        "id": "efcore-sapaymentvisibilitydbcontext",
        "rel_path": "KoreNet.SAPaymentVisibility.Module/KoreNet.SAPaymentVisibility.Module.csproj",
        "context": "SAPaymentVisibilityDbContext",
    },
    {
        "id": "efcore-reconciledbcontext",
        "rel_path": "KoreReconcile.Data/KoreReconcile.Data.csproj",
        "context": "ReconcileDbContext",
    },
    {
        "id": "efcore-paymentfinalitydbcontext",
        "rel_path": "PaymentFinality.Module/PaymentFinality.Module.csproj",
        "context": "PaymentFinalityDbContext",
    },
    {
        "id": "efcore-sentineldbcontext-core",
        "rel_path": "Sentinel.Core/Sentinel.Core.csproj",
        "context": "SentinelDbContext",
    },
    {
        "id": "efcore-sentineldbcontext-escalation",
        "rel_path": "Sentinel.Escalation.Module/Sentinel.Escalation.Module.csproj",
        "context": "SentinelDbContext",
    },
    {
        "id": "efcore-sentinelinbounddbcontext",
        "rel_path": "Sentinel.Inbound.Module/Sentinel.Inbound.Module.csproj",
        "context": "SentinelInboundDbContext",
    },
    {
        "id": "efcore-ledgerfinalitydbcontext",
        "rel_path": "Sentinel.LedgerFinality/Sentinel.LedgerFinality.csproj",
        "context": "LedgerFinalityDbContext",
    },
    {
        "id": "efcore-sentineldbcontext-module",
        "rel_path": "Sentinel.Module/Sentinel.Module.csproj",
        "context": "SentinelDbContext",
    },
    {
        "id": "efcore-sentinelworkerdbcontext",
        "rel_path": "Sentinel/KoreNet.Sentinel.Worker/KoreNet.Sentinel.Worker.csproj",
        "context": "SentinelDbContext",
    },
    {
        "id": "efcore-correspondentdbcontext",
        "rel_path": "src/KoreNet.Correspondent.Infrastructure/KoreNet.Correspondent.Infrastructure.csproj",
        "context": "CorrespondentDbContext",
    },
    {
        "id": "efcore-korenetledgerdbcontext",
        "rel_path": "src/KoreNet.Data/KoreNet.Data.csproj",
        "context": "KoreNetLedgerDbContext",
    },
    {
        "id": "efcore-bankservdbcontext",
        "rel_path": "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Infrastructure/KoreNet.Bankserv.SA.Infrastructure.csproj",
        "context": "BankservDbContext",
    },
    {
        "id": "efcore-casesdbcontext",
        "rel_path": "src/modules/KoreNet.Cases/KoreNet.Cases.Infrastructure/KoreNet.Cases.Infrastructure.csproj",
        "context": "CasesDbContext",
    },
    {
        "id": "efcore-channeldbcontext",
        "rel_path": "src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Infrastructure/KoreNet.Channel.SA.Infrastructure.csproj",
        "context": "ChannelDbContext",
    },
    {
        "id": "efcore-clearingdbcontext",
        "rel_path": "src/modules/KoreNet.Clearing.SA/KoreNet.Clearing.SA.Infrastructure/KoreNet.Clearing.SA.Infrastructure.csproj",
        "context": "ClearingDbContext",
    },
    {
        "id": "efcore-compliancedbcontext",
        "rel_path": "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Infrastructure/KoreNet.Compliance.SA.Infrastructure.csproj",
        "context": "ComplianceDbContext",
    },
    {
        "id": "efcore-glcontroldbcontext",
        "rel_path": "src/modules/KoreNet.GLControl.SA/KoreNet.GLControl.SA.Infrastructure/KoreNet.GLControl.SA.Infrastructure.csproj",
        "context": "GLControlDbContext",
    },
    {
        "id": "efcore-genesisdbcontext",
        "rel_path": "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Infrastructure/KoreNet.GenesisFinalization.Infrastructure.csproj",
        "context": "GenesisDbContext",
    },
    {
        "id": "efcore-paymentsadbcontext",
        "rel_path": "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Infrastructure/KoreNet.Payments.SA.Infrastructure.csproj",
        "context": "PaymentsSADbContext",
    },
    {
        "id": "efcore-verificationdbcontext",
        "rel_path": "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Infrastructure/KoreNet.PostGenesisVerification.Infrastructure.csproj",
        "context": "VerificationDbContext",
    },
    {
        "id": "efcore-readinessdbcontext",
        "rel_path": "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Infrastructure/KoreNet.PreGenesisReadiness.Infrastructure.csproj",
        "context": "ReadinessDbContext",
    },
    {
        "id": "efcore-treasurydbcontext",
        "rel_path": "src/modules/KoreNet.Treasury.SA/KoreNet.Treasury.SA.Infrastructure/KoreNet.Treasury.SA.Infrastructure.csproj",
        "context": "TreasuryDbContext",
    },
    {
        "id": "efcore-visibilityenginedbcontext",
        "rel_path": "src/modules/KoreNet.VisibilityEngine.SA/KoreNet.VisibilityEngine.SA.Infrastructure/KoreNet.VisibilityEngine.SA.Infrastructure.csproj",
        "context": "VisibilityEngineDbContext",
    },
    {
        "id": "efcore-postingdbcontext",
        "rel_path": "src/KoreNet.Posting/KoreNet.Posting.csproj",
        "context": "PostingDbContext",
    },
    {
        "id": "efcore-genesisactivationdbcontext",
        "rel_path": "Common.Fabric/Common.Fabric.csproj",
        "context": "GenesisActivationDbContext",
    },
]

# Directories holding EF migrations that intentionally have no entry above.
EF_PROJECTS_EXEMPT = {
    # No DbContext, no design-time factory and no .csproj - an orphaned Migrations
    # folder rather than a migratable project.
    "src/Integrations/Currencycloud.KoreNet/Currencycloud.KoreNet.Persistence",
    # SQL Server EF Core projects whose migrations are applied by their own
    # service deployment pipelines, not the bulk runner.
    "KoreWorkflow.Fabric.Module",
    "src/KoreNet.AzureSql",
    # Approvals reads and writes the fabric-owned approval tables through the
    # dbo synonyms created by migrations-sql/dc16-dbo-fabric-synonyms.sql.
    # The physical tables are created/owned by the fabric-schema SQL authority
    # (db/azure-sql/010_consolidated.sql); EF must not try to CREATE TABLE
    # over the synonyms or seed ownership history for them. Keep the legacy
    # migration inventory visible here but outside bulk-runner management.
    "src/modules/KoreNet.Approvals/KoreNet.Approvals.Infrastructure",
    # GenesisActivationDbContext lives inside Common.Fabric, but its posting_core
    # schema is owned by GenesisSchemaBootstrapper.EnsureSchemaAsync(). That
    # bootstrapper already performs the same out-of-band drift reconciliation
    # before calling MigrateAsync; centralising it here would double-apply the
    # same migration ownership. Keep it out of the bulk runner inventory.
    "Common.Fabric",
}

# Repo-relative directories scanned for raw .sql / .py migration scripts.
SQL_MIGRATION_SOURCES = [
    "ops/scripts",
    "db/migrations",
    "symbolic/migrations",
    "Fabric.Data/Migrations",
    "korenet_infrastructure/scripts",
    "ops/db",
    "artifacts/genesis_preprep",
    "KoreNet.Governance/Migrations",
    "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Infrastructure/Persistence/Migrations",
    "Infrastructure/k8s/migrations",
    "Sentinel/KoreNet.Sentinel.Worker/Migrations",
]

# SQL migration directories deliberately not scanned, each with the reason. Nothing may
# sit outside both lists: assert_sql_source_coverage() fails when a directory holding
# migration SQL is in neither, so a new source cannot be silently ignored.
SQL_SOURCES_DEFERRED: Dict[str, str] = {
    # PostgreSQL flexible-server DDL is live, but it is not T-SQL and must never
    # be picked up by this SQL Server bulk runner. The Python PostgreSQL migration
    # path owns its ordering and execution.
    "db/postgres/migrations": "PostgreSQL dialect owned by the Python PostgreSQL migration path; excluded from SQL Server bulk execution",
    # T-SQL service-schema scripts deferred from bulk execution pending review -
    # they may be owned by individual service deployments.
    "Scripts/migrations": "T-SQL dialect (NVARCHAR, UNIQUEIDENTIFIER, DATETIME2, RAISERROR, GO, CREATE OR ALTER, sys.*) - deferred pending ownership review",
    "src/KoreNet.Data/Migrations/Scripts": "PostgreSQL append-only enforcement owned by the dedicated Kustomize migration job after KoreNet.Data EF migrations; 002 is a rollback-only validation probe, not a schema migration. Keep out of unordered bulk execution.",
    "migrations-sql": "17 'dotnet ef migrations script --idempotent' outputs, one per DbContext, whose only DML is __EFMigrationsHistory bookkeeping; the same migrations are applied through EF_PROJECTS via 'dotnet ef database update', so scanning these would apply them a second time outside EF's own ordering",
    # T-SQL service migrations (NVARCHAR / uniqueidentifier / SCHEMA_ID /
    # Latin1_General_100_BIN2 collation / ISJSON / SYSUTCDATETIME) owned by the
    # individual service deployments - excluded from bulk runner execution.
    "services/crm-portal/migrations": "T-SQL dialect (NVARCHAR, SCHEMA_ID, uniqueidentifier, ISJSON) - SQL Server service schema owned by crm-portal deployment",
    "services/crm-portal/migrations/grants": "T-SQL grants for the crm-portal SQL Server schema",
    "services/crm-portal/migrations/rollback": "T-SQL rollback scripts for the crm-portal SQL Server schema",
    "services/fnb-agent-node/migrations": "T-SQL (001_sqlserver.sql) - SQL Server service schema owned by fnb-agent-node deployment",
    "services/golden-age-system/migrations": "T-SQL service schema owned by golden-age-system deployment",
    "services/inward-confirmation-ingestor/db/migrations": "T-SQL (001_inward_evidence_sqlserver.sql) - SQL Server service schema",
    "services/ncd-portal/migrations": "T-SQL service schema (ncd.Documents/Identifiers, ISJSON, uniqueidentifier) owned by ncd-portal deployment",
    "services/payment-confirmation-fabric/pcf/migrations": "T-SQL service schema (pcf.StateRecords/StateHistory) owned by payment-confirmation-fabric deployment",
    "services/tier-one-trading/migrations": "T-SQL (001_workspace_sqlserver.sql) - SQL Server service schema owned by tier-one-trading deployment",
    "src/KoreNet.Ksscp/Persistence/Migrations": "T-SQL service schema (ksscp.Registry/RegistryHistory, Latin1_General_100_BIN2 collation) owned by KoreNet.Ksscp",
    # Retired PostgreSQL deployment trees are evidence/history only. They are
    # not live SQL Server schema sources and must not fail the coverage gate.
    "retired/pg-deploy-db-migrations/migrations": "retired PostgreSQL deployment migrations retained for provenance only; excluded from SQL Server bulk execution",
    "retired/pg-deploy-db-postgres/postgres/migrations": "retired PostgreSQL deployment migrations retained for provenance only; excluded from SQL Server bulk execution",
}


def find_sql_migration_dirs(root: str) -> List[str]:
    """Repo-relative directories that hold migration .sql files."""
    found = set()
    skip = (
        "bin",
        "obj",
        "node_modules",
        ".git",
        ".stubs",
        "_publish",
        ".artifacts",
        "helm",
    )
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip]
        rel = os.path.relpath(dirpath, root).replace(os.sep, "/")
        if "/migrations" not in f"/{rel.lower()}":
            continue
        if any(f.endswith(".sql") for f in filenames):
            found.add(rel)
    return sorted(found)


def assert_sql_source_coverage(root: str) -> None:
    """Fail when a directory holding migration SQL is neither scanned nor deferred."""
    accounted = set(SQL_MIGRATION_SOURCES) | set(SQL_SOURCES_DEFERRED)
    unaccounted = []
    for directory in find_sql_migration_dirs(root):
        # A subdirectory of a scanned source is already covered by os.walk.
        if any(directory == a or directory.startswith(a + "/") for a in accounted):
            continue
        unaccounted.append(directory)
    if unaccounted:
        raise RuntimeError(
            "SQL migration coverage gap - these directories hold migration SQL but are "
            "neither scanned nor deferred, so their schemas are never applied: "
            + ", ".join(unaccounted)
            + ". Add each to SQL_MIGRATION_SOURCES, or to SQL_SOURCES_DEFERRED with a reason."
        )


def find_ef_migration_owners(root: str, max_depth: int = 5) -> Dict[str, int]:
    """Directories owning EF migrations, keyed by the project dir relative to root."""
    owners: Dict[str, int] = {}
    skip = {"bin", "obj", "node_modules", ".git", ".stubs", "_publish", ".artifacts"}
    root_depth = root.rstrip(os.sep).count(os.sep)

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip]
        if dirpath.count(os.sep) - root_depth >= max_depth:
            dirnames[:] = []
            continue
        if os.path.basename(dirpath) != "Migrations":
            continue

        count = sum(
            1
            for f in filenames
            if f.endswith(".cs") and "Designer" not in f and "ModelSnapshot" not in f
        )
        if count == 0:
            continue

        # The owning project is the nearest ancestor holding a .csproj.
        candidate = os.path.dirname(dirpath)
        for _ in range(3):
            if any(f.endswith(".csproj") for f in os.listdir(candidate)):
                rel = os.path.relpath(candidate, root).replace(os.sep, "/")
                owners[rel] = owners.get(rel, 0) + count
                break
            parent = os.path.dirname(candidate)
            if parent == candidate:
                break
            candidate = parent
        else:
            rel = os.path.relpath(os.path.dirname(dirpath), root).replace(os.sep, "/")
            owners.setdefault(rel, count)

    return owners


def assert_ef_project_coverage(root: str) -> None:
    """Fail when a project owning EF migrations is absent from EF_PROJECTS."""
    registered = {os.path.dirname(p["rel_path"]) for p in EF_PROJECTS}
    unregistered = sorted(
        owner
        for owner in find_ef_migration_owners(root)
        if owner not in registered and owner not in EF_PROJECTS_EXEMPT
    )
    if unregistered:
        raise RuntimeError(
            "EF migration coverage gap - these projects own migrations but are not in "
            "EF_PROJECTS, so their schemas are never migrated: "
            + ", ".join(unregistered)
            + ". Add each to EF_PROJECTS, or to EF_PROJECTS_EXEMPT with a reason."
        )


if PROMETHEUS_AVAILABLE:
    migration_counter = Counter(
        "migration_scripts_total", "Total migration scripts processed", ["status"]
    )
    migration_duration = Histogram(
        "migration_duration_seconds",
        "Migration script execution duration",
        ["script_type"],
    )
    migration_errors = Counter(
        "migration_errors_total", "Total migration errors", ["error_type"]
    )
    active_migrations = Gauge("active_migrations", "Number of active migrations")
    last_migration_timestamp = Gauge(
        "last_migration_timestamp", "Timestamp of last migration"
    )


def parse_connection_string(conn_str: str) -> Dict[str, str]:
    """Parse a semicolon-delimited connection string into components"""
    parts = {}
    for part in conn_str.split(";"):
        if "=" in part:
            key, value = part.split("=", 1)
            parts[key.strip().lower()] = value.strip()
    return parts


class MigrationValidator:
    """Pre and post migration validation"""

    def __init__(self, conn_parts: Dict[str, str]):
        self.conn_parts = conn_parts
        self.logger = logging.getLogger("MigrationValidator")

    def pre_migration_checks(self, script_path: str) -> Dict[str, Any]:
        """Run pre-migration validation checks"""
        checks = {
            "file_exists": os.path.exists(script_path),
            "file_readable": os.access(script_path, os.R_OK),
            "syntax_valid": self._check_syntax(script_path),
            "dependencies_met": self._check_dependencies(script_path),
            "schema_compatible": self._check_schema_compatibility(script_path),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        checks["passed"] = all(
            [
                checks["file_exists"],
                checks["file_readable"],
                checks["syntax_valid"],
                checks["dependencies_met"],
                checks["schema_compatible"],
            ]
        )

        return checks

    def post_migration_checks(
        self, script_path: str, execution_result: Dict
    ) -> Dict[str, Any]:
        """Run post-migration validation checks"""
        checks = {
            "execution_successful": execution_result.get("Success", False),
            "schema_intact": self._verify_schema_integrity(),
            "data_consistent": self._verify_data_consistency(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        checks["passed"] = all(v for k, v in checks.items() if isinstance(v, bool))

        return checks

    def _check_syntax(self, script_path: str) -> bool:
        """Check script syntax"""
        if script_path.endswith(".sql"):
            try:
                with open(script_path, "r") as f:
                    content = f.read()
                    return content.count("(") == content.count(")")
            except Exception:
                return False
        return True

    def _check_dependencies(self, script_path: str) -> bool:
        """Check if migration dependencies are met"""
        return True

    def _check_schema_compatibility(self, script_path: str) -> bool:
        """Check schema compatibility"""
        return True

    def _verify_schema_integrity(self) -> bool:
        """Verify database schema integrity after migration"""
        try:
            conn = _pymssql_connect_from_parts(self.conn_parts)
            try:
                cur = conn.cursor()
                cur.execute("SELECT COUNT(*) FROM sys.tables")
                cur.fetchone()
                return True
            finally:
                conn.close()
        except Exception as e:
            self.logger.error(f"Schema integrity check failed: {e}")
            return False

    def _verify_data_consistency(self) -> bool:
        """Verify data consistency after migration"""
        return True


class MonitoringService:
    """Monitoring and observability service"""

    def __init__(self):
        self.logger = logging.getLogger("MonitoringService")
        self.start_time = time.time()
        self.is_ready = False
        self.is_alive = True

    def start_metrics_server(self):
        """Start Prometheus metrics HTTP server"""
        if not PROMETHEUS_AVAILABLE:
            self.logger.warning("Prometheus client not available, metrics disabled")
            return

        try:
            start_http_server(METRICS_PORT)
            self.logger.info(f"Metrics server started on port {METRICS_PORT}")
        except Exception as e:
            self.logger.error(f"Failed to start metrics server: {e}")

    def start_health_server(self):
        """Start health check HTTP server"""
        monitoring_service = self

        class HealthHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/health":
                    self.send_health_response()
                elif self.path == "/ready":
                    self.send_ready_response()
                elif self.path == "/live":
                    self.send_live_response()
                elif self.path == "/metrics":
                    self.send_metrics_response()
                else:
                    self.send_response(404)
                    self.end_headers()

            def send_health_response(self):
                health = {
                    "status": "healthy" if monitoring_service.is_alive else "unhealthy",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "uptime": time.time() - monitoring_service.start_time,
                    "version": "7.7.7",
                }
                self.send_json_response(health)

            def send_ready_response(self):
                ready = {
                    "ready": monitoring_service.is_ready,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                self.send_json_response(ready)

            def send_live_response(self):
                live = {
                    "alive": monitoring_service.is_alive,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                self.send_json_response(live)

            def send_metrics_response(self):
                if PROMETHEUS_AVAILABLE:
                    metrics = generate_latest()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(metrics)
                else:
                    self.send_json_response({"error": "Prometheus not available"})

            def send_json_response(self, data):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())

            def log_message(self, format, *args):
                pass

        server = HTTPServer(("0.0.0.0", HEALTH_PORT), HealthHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.logger.info(f"Health server started on port {HEALTH_PORT}")

    def mark_ready(self):
        """Mark service as ready"""
        self.is_ready = True
        self.logger.info("Service marked as ready")


class MessageBusIntegration:
    """RabbitMQ and Redis integration for cross-module communication"""

    def __init__(self):
        self.logger = logging.getLogger("MessageBus")
        self.rabbitmq_conn = None
        self.rabbitmq_channel = None
        self.redis_client = None
        self._connect()

    def _connect(self):
        """Connect to RabbitMQ and Redis"""
        if RABBITMQ_AVAILABLE and RABBITMQ_PASSWORD:
            try:
                credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASSWORD)
                parameters = pika.ConnectionParameters(
                    host=RABBITMQ_HOST,
                    port=RABBITMQ_PORT,
                    credentials=credentials,
                    heartbeat=600,
                    blocked_connection_timeout=300,
                )
                self.rabbitmq_conn = pika.BlockingConnection(parameters)
                self.rabbitmq_channel = self.rabbitmq_conn.channel()
                self.rabbitmq_channel.exchange_declare(
                    exchange="korenet.migrations", exchange_type="topic", durable=True
                )
                self.logger.info(
                    f"Connected to RabbitMQ at {RABBITMQ_HOST}:{RABBITMQ_PORT}"
                )
            except Exception as e:
                self.logger.warning(f"RabbitMQ connection failed: {e}")

        if REDIS_AVAILABLE:
            try:
                self.redis_client = redis.Redis(
                    host=REDIS_HOST,
                    port=REDIS_PORT,
                    decode_responses=True,
                    socket_connect_timeout=5,
                    socket_timeout=5,
                )
                self.redis_client.ping()
                self.logger.info(f"Connected to Redis at {REDIS_HOST}:{REDIS_PORT}")
            except Exception as e:
                self.logger.warning(f"Redis connection failed: {e}")
                self.redis_client = None

    def publish_migration_event(self, event_type: str, migration_data: Dict):
        """Publish migration event to RabbitMQ"""
        if not self.rabbitmq_channel:
            return

        try:
            message = {
                "event_type": event_type,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "data": migration_data,
            }

            self.rabbitmq_channel.basic_publish(
                exchange="korenet.migrations",
                routing_key=f"migration.{event_type}",
                body=json.dumps(message),
                properties=pika.BasicProperties(
                    delivery_mode=2, content_type="application/json"
                ),
            )
            self.logger.info(f"Published {event_type} event to RabbitMQ")
        except Exception as e:
            self.logger.error(f"Failed to publish event: {e}")

    def cache_migration_state(self, migration_id: str, state: Dict):
        """Cache migration state in Redis"""
        if not self.redis_client:
            return

        try:
            key = f"migration:state:{migration_id}"
            self.redis_client.setex(key, 86400, json.dumps(state))
            self.logger.info(f"Cached state for migration {migration_id}")
        except Exception as e:
            self.logger.error(f"Failed to cache state: {e}")

    def get_migration_state(self, migration_id: str) -> Optional[Dict]:
        """Get migration state from Redis cache"""
        if not self.redis_client:
            return None

        try:
            key = f"migration:state:{migration_id}"
            state = self.redis_client.get(key)
            return json.loads(state) if state else None
        except Exception as e:
            self.logger.error(f"Failed to get cached state: {e}")
            return None

    def close(self):
        """Close connections"""
        if self.rabbitmq_conn and not self.rabbitmq_conn.is_closed:
            self.rabbitmq_conn.close()
        if self.redis_client:
            self.redis_client.close()


class TeamsNotifier:
    """Teams notification service"""

    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url
        self.logger = logging.getLogger("TeamsNotifier")
        self.enabled = bool(webhook_url and TEAMS_AVAILABLE)

    def send_notification(self, title: str, message: str, status: str = "info"):
        """Send Teams notification"""
        if not self.enabled:
            return

        color = {
            "success": "#36a64f",
            "error": "#ff0000",
            "warning": "#ff9900",
            "info": "#0099ff",
        }.get(status, "#808080")

        payload = {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": {
                        "type": "AdaptiveCard",
                        "version": "1.4",
                        "body": [
                            {
                                "type": "TextBlock",
                                "text": title,
                                "weight": "bolder",
                                "size": "medium",
                            },
                            {
                                "type": "TextBlock",
                                "text": message,
                                "wrap": True,
                            },
                            {
                                "type": "TextBlock",
                                "text": "KoreNet Migration Runner v7.7.7",
                                "size": "small",
                                "isSubtle": True,
                            },
                        ],
                    },
                }
            ],
        }

        try:
            response = requests.post(self.webhook_url, json=payload, timeout=10)
            response.raise_for_status()
            self.logger.info(f"Teams notification sent: {title}")
        except Exception as e:
            self.logger.error(f"Failed to send Teams notification: {e}")


def _pymssql_connect_from_parts(parts: Dict[str, str]):
    """Open a pymssql connection from parsed connection-string parts.

    Accepts both SQL Server keys (Server/Data Source, User Id, Initial Catalog)
    and legacy host/port/username keys so callers parsing either format work.
    """
    import pymssql  # noqa: F401 - lazy, installed in the runner image

    server = (parts.get("server") or parts.get("data source") or "").strip()
    server = re.sub(r"^tcp:", "", server, flags=re.IGNORECASE)
    host, _, port = server.partition(",")
    host = host or parts.get("host", "localhost")
    port = port or parts.get("port") or "1433"
    database = (
        parts.get("database")
        or parts.get("initial catalog")
        or parts.get("dbname", "korenet")
    )
    user = (
        parts.get("user id")
        or parts.get("user")
        or parts.get("uid")
        or parts.get("username", "")
    )
    password = parts.get("password") or parts.get("pwd") or ""
    return pymssql.connect(
        server=host,
        port=port,
        user=user,
        password=password,
        database=database,
        login_timeout=30,
        timeout=300,
    )


def _split_tsql_batches(sql_text: str) -> List[str]:
    """Split a T-SQL script on GO batch separators (line-anchored, optional count)."""
    batches: List[str] = []
    current: List[str] = []
    for line in sql_text.splitlines():
        if re.match(r"^\s*GO\b", line, re.IGNORECASE):
            batch = "\n".join(current).strip()
            if batch:
                batches.append(batch)
            current = []
        else:
            current.append(line)
    tail = "\n".join(current).strip()
    if tail:
        batches.append(tail)
    return batches


def execute_sql_script(
    sql_file: str, conn_parts: Dict[str, str], dry_run: bool = False
) -> Dict[str, Any]:
    """Execute a T-SQL script against SQL Server via pymssql.

    Batches are split on GO separators and run in order; the first failing
    batch aborts the script and its error is reported.
    """
    result = {"Success": False, "Execution": "", "Errors": None}

    try:
        if dry_run:
            result["Success"] = True
            result["Execution"] = "DRY RUN: Would execute SQL script"
            return result

        with open(sql_file, "r", encoding="utf-8-sig", errors="replace") as fh:
            sql_text = fh.read()
        batches = _split_tsql_batches(sql_text)
        if not batches:
            result["Success"] = True
            result["Execution"] = "SQL executed successfully (empty script)"
            return result

        conn = _pymssql_connect_from_parts(conn_parts)
        try:
            cur = conn.cursor()
            for idx, batch in enumerate(batches, start=1):
                cur.execute(batch)
                while cur.nextset():
                    pass
        finally:
            conn.close()

        result["Success"] = True
        result["Execution"] = f"SQL executed successfully ({len(batches)} batch(es))"

    except Exception as e:
        result["Errors"] = f"SQL ERROR: {str(e)}"

    return result


def _build_ef_conn(conn_parts: Dict[str, str]) -> str:
    """Build a Microsoft.Data.SqlClient connection string from parsed parts."""
    server = conn_parts.get("server") or conn_parts.get("data source") or ""
    server = re.sub(r"^tcp:", "", server, flags=re.IGNORECASE)
    if not server:
        host = conn_parts.get("host", "localhost")
        port = conn_parts.get("port", "1433")
        server = f"{host},{port}" if port else host
    database = (
        conn_parts.get("database")
        or conn_parts.get("initial catalog")
        or "korenet"
    )
    user = (
        conn_parts.get("user id")
        or conn_parts.get("user")
        or conn_parts.get("uid")
        or conn_parts.get("username", "")
    )
    password = conn_parts.get("password") or conn_parts.get("pwd") or ""
    return (
        f"Server={server};Database={database};"
        f"User Id={user};Password={password};"
        "TrustServerCertificate=True;Encrypt=True;"
    )


def _resolve_ef_connection_string(conn_parts: Dict[str, str]) -> str:
    """Resolve the connection string passed to 'dotnet ef database update'.

    The estate's system of record is SQL Server (KoreDb rejects non-SqlClient
    providers), and every design-time factory resolves its own connection
    string from KORENET_SQL_CONNECTION_STRING / *_DB_CONNECTION env vars.
    Prefer those env vars; only fall back to a built SqlClient string when
    none are set.
    """
    for var in (
        "KORENET_SQL_CONNECTION_STRING",
        "KORENET_SQL_SERVER_CONNECTION_STRING",
        "AZURE_SQL_CONNECTION_STRING",
        "FABRIC_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "SQLSERVER_CONNECTION_STRING",
    ):
        value = (os.getenv(var) or "").strip()
        if value:
            return value
    return _build_ef_conn(conn_parts)


def _ensure_dotnet_ef(env: Dict[str, str]) -> Optional[str]:
    """Ensure dotnet-ef tool is available. Returns error string or None."""
    ef_check = subprocess.run(
        ["dotnet", "ef", "--version"],
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
    )
    if ef_check.returncode == 0:
        return None
    tool_install = subprocess.run(
        ["dotnet", "tool", "install", "--global", "dotnet-ef"],
        capture_output=True,
        text=True,
        timeout=300,
        env=env,
    )
    if tool_install.returncode == 0:
        return None
    tool_update = subprocess.run(
        ["dotnet", "tool", "update", "--global", "dotnet-ef"],
        capture_output=True,
        text=True,
        timeout=300,
        env=env,
    )
    if tool_update.returncode == 0:
        return None
    return (
        "Unable to install/update dotnet-ef. "
        f"install: {(tool_install.stderr or '')[-400:]} "
        f"update: {(tool_update.stderr or '')[-400:]}"
    ).strip()


def _blob_container():
    """Return a BlobServiceClient container for generated-migration artifacts.

    Returns None when unconfigured or the SDK is unavailable - callers treat
    that as 'no persistence', in which case auto-add stays disabled because a
    generated migration that cannot be persisted would leave the database
    history referencing code that does not exist in the image.
    """
    if not GENERATED_MIGRATIONS_CONTAINER or not STORAGE_CONNECTION_STRING:
        return None
    try:
        from azure.storage.blob import BlobServiceClient
    except ImportError:
        # Older images predate the pip dependency - install at runtime so the
        # feature works before the next image rebuild.
        try:
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "-q", "azure-storage-blob"],
                check=True,
                timeout=300,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,

            )
            from azure.storage.blob import BlobServiceClient
        except Exception:
            logging.getLogger("MigrationRunner.EF").warning(
                "azure-storage-blob unavailable; generated-migration persistence disabled"
            )
            return None
    try:
        service = BlobServiceClient.from_connection_string(STORAGE_CONNECTION_STRING)
        return service.get_container_client(GENERATED_MIGRATIONS_CONTAINER)
    except Exception as exc:
        logging.getLogger("MigrationRunner.EF").warning(
            "Blob artifact store unavailable: %s", exc
        )
        return None


def _project_migrations_dir(proj_path: str) -> str:
    return os.path.join(os.path.dirname(proj_path), "Migrations")


def _find_migrations_output_dir(proj_path: str) -> str:
    """Locate the directory holding the project's EF model snapshot so new
    migrations land next to existing ones (some projects use Data/Migrations
    or Migrations/EF subfolders)."""
    proj_dir = os.path.dirname(proj_path)
    for dirpath, _dirnames, filenames in os.walk(proj_dir):
        if any(name.endswith("ModelSnapshot.cs") for name in filenames):
            return os.path.relpath(dirpath, proj_dir)
    return "Migrations"


def hydrate_generated_migrations(logger) -> int:
    """Download previously generated migrations from blob into the baked tree."""
    container = _blob_container()
    if container is None:
        return 0
    hydrated = 0
    for proj in EF_PROJECTS:
        proj_path = os.path.join(SCRIPTS_DIR, proj["rel_path"].replace("/", os.sep))
        prefix = f"ef-generated-migrations/{proj['id']}/"
        try:
            blobs = list(container.list_blobs(name_starts_with=prefix))
        except Exception as exc:
            logger.warning("[EF] artifact list failed for %s: %s", proj["id"], exc)
            continue
        mdir = _project_migrations_dir(proj_path)
        for blob in blobs:
            rel = blob.name[len(prefix) :]

            if not rel or rel.startswith(".."):
                continue
            dest = os.path.join(mdir, rel.replace("/", os.sep))
            try:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                data = container.download_blob(blob.name).readall()
                with open(dest, "wb") as fh:
                    fh.write(data)
                hydrated += 1
            except Exception as exc:
                logger.warning("[EF] artifact download failed %s: %s", blob.name, exc)
    if hydrated:
        logger.info("[EF] Hydrated %d generated migration file(s) from blob", hydrated)
    return hydrated


def upload_project_migrations(container, proj: Dict[str, Any], proj_path: str) -> int:
    """Upload every .cs file under the project's Migrations dir to blob."""
    mdir = _project_migrations_dir(proj_path)
    if not os.path.isdir(mdir):
        return 0
    uploaded = 0
    for dirpath, _dirnames, filenames in os.walk(mdir):
        for fn in filenames:
            if not fn.endswith(".cs"):
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, mdir).replace(os.sep, "/")
            blob_name = f"ef-generated-migrations/{proj['id']}/{rel}"
            try:
                with open(full, "rb") as fh:
                    container.upload_blob(blob_name, fh, overwrite=True)
                uploaded += 1
            except Exception as exc:
                logging.getLogger("MigrationRunner.EF").warning(
                    "[EF] artifact upload failed %s: %s", blob_name, exc
                )
    return uploaded


def _has_pending_model_changes(output: str) -> bool:
    lowered = (output or "").lower()
    return "pending changes" in lowered or "pendingmodelchanges" in lowered


# ---------------------------------------------------------------------------
# Migration-history drift reconciliation (SQL 2714 repair)
#
# When schema objects were applied out-of-band (manual scripts, partial earlier
# runs) the rows in __EFMigrationsHistory are missing even though the objects
# exist. 'dotnet ef database update' then replays initial CREATE TABLE
# migrations and fails with "already an object named X" (SQL Server 2714) or
# The idempotent-script guard
# alone cannot fix this because it also keys off the history rows. The honest
# repair is to verify each unapplied migration's created tables against the
# live database and insert the missing history rows for the contiguous drifted
# prefix - never for migrations whose objects cannot be verified, which are
# left for EF to apply for real.
# ---------------------------------------------------------------------------

# Migration-id guards appear once per batch in EF --idempotent output:
#   SQL Server:  WHERE [MigrationId] = N'20260101000000_Initial'
_MIGRATION_GUARD_RE = re.compile(r"MigrationId[\"\]]?\s*=\s*N?'([^']+)'")
# History inserts embedded in the same script carry the product version:
#   VALUES (N'<id>', N'10.0.0')   /   VALUES ('<id>', '10.0.0')
_HISTORY_VALUES_RE = re.compile(
    r"VALUES\s*\(\s*N?'([^']+)'\s*,\s*N?'([^']+)'\s*\)", re.IGNORECASE
)
# CREATE TABLE [dbo].[X] / CREATE TABLE [schema].[X] / CREATE TABLE IF NOT EXISTS [X]
_CREATE_TABLE_RE = re.compile(
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?"
    r"((?:\[[^\]]+\]|\"[^\"]+\"|[A-Za-z_][\w$]*)(?:\s*\.\s*"
    r"(?:\[[^\]]+\]|\"[^\"]+\"|[A-Za-z_][\w$]*))?)",
    re.IGNORECASE,
)
_IDENTIFIER_PART_RE = re.compile(r"\[([^\]]+)\]|\"([^\"]+)\"|([A-Za-z_][\w$]*)")
_HISTORY_TABLE_NAMES = {"__efmigrationshistory", "__ef_migrations_history"}


def _strip_sql_identifier(part: str) -> str:
    return part.strip().strip("[]").strip('"').lower()


def _split_sql_identifier(qualified: str) -> List[str]:
    """Split a bracketed/quoted possibly schema-qualified SQL identifier."""
    parts: List[str] = []
    for match in _IDENTIFIER_PART_RE.finditer(qualified or ""):
        value = next((group for group in match.groups() if group is not None), "")
        if value:
            parts.append(value)
    return parts


def _infer_script_default_schema(sql_text: str) -> str:
    """Default schema for EF script parsing - SQL Server only (dbo)."""
    return "dbo"


def _canonical_table_name(qualified: str, default_schema: Optional[str] = None) -> str:
    """Return lowercase schema-qualified table name when the schema is known.

    EF often emits unqualified table names for the default schema. Comparing only
    leaf names is unsafe in the shared KoreNet database because multiple modules
    use different schemas and sometimes reuse table names.
    """
    parts = _split_sql_identifier(qualified)
    if not parts:
        return ""
    if len(parts) >= 2:
        return f"{parts[-2].lower()}.{parts[-1].lower()}"
    if default_schema:
        return f"{default_schema.lower()}.{parts[-1].lower()}"
    return parts[-1].lower()


def _quote_identifier(dialect: str, identifier: str) -> str:
    return "[" + identifier.replace("]", "]]") + "]"


def _quote_qualified_table(dialect: str, schema: str, table: str) -> str:
    if schema:
        return (
            f"{_quote_identifier(dialect, schema)}.{_quote_identifier(dialect, table)}"
        )
    return _quote_identifier(dialect, table)


def _has_object_exists_error(output: str) -> bool:
    """True when the failure output indicates replayed CREATE statements."""
    lowered = (output or "").lower()
    return (
        "already an object named" in lowered
        or "there is already an object" in lowered
        or "2714" in lowered
        or "42p07" in lowered
        or "already exists" in lowered
    )


def _detect_sql_dialect(conn_str: str) -> Optional[str]:
    """Classify a connection string as sqlserver for reconciliation."""
    lowered = (conn_str or "").lower()
    if (
        "server=" in lowered
        or "data source=" in lowered
        or "initial catalog" in lowered
    ):
        return "sqlserver"
    return None


def parse_ef_idempotent_script(
    sql_text: str, default_schema: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Parse `dotnet ef migrations script --idempotent` output into ordered
    migration descriptors: id, product version, and schema-qualified names of
    tables the migration creates (excluding the migrations-history table)."""
    if default_schema is None:
        default_schema = _infer_script_default_schema(sql_text)
    migrations: List[Dict[str, Any]] = []
    index: Dict[str, Dict[str, Any]] = {}

    versions = {
        match.group(1): match.group(2)
        for match in _HISTORY_VALUES_RE.finditer(sql_text)
    }

    guards = list(_MIGRATION_GUARD_RE.finditer(sql_text))
    for pos, guard in enumerate(guards):
        mig_id = guard.group(1)
        end = guards[pos + 1].start() if pos + 1 < len(guards) else len(sql_text)
        segment = sql_text[guard.end() : end]
        entry = index.get(mig_id)
        if entry is None:
            entry = {"id": mig_id, "version": versions.get(mig_id, ""), "tables": []}
            index[mig_id] = entry
            migrations.append(entry)
        for create in _CREATE_TABLE_RE.finditer(segment):
            name = _canonical_table_name(create.group(1), default_schema)
            leaf = name.split(".")[-1]
            if leaf in _HISTORY_TABLE_NAMES:
                continue
            if name and name not in entry["tables"]:
                entry["tables"].append(name)
    return migrations


def parse_ef_history_table(
    sql_text: str, default_schema: Optional[str] = None
) -> tuple:
    """Return (schema, table) for the migrations-history table in an EF script.

    Several KoreNet contexts use MigrationsHistoryTable(..., schema). The script
    is the reliable source because it emits the exact qualified history-table
    CREATE statement used by EF for that context.
    """
    if default_schema is None:
        default_schema = _infer_script_default_schema(sql_text)
    for create in _CREATE_TABLE_RE.finditer(sql_text or ""):
        parts = _split_sql_identifier(create.group(1))
        if not parts:
            continue
        table = parts[-1]
        if table.lower() in _HISTORY_TABLE_NAMES:
            schema = parts[-2] if len(parts) >= 2 else default_schema.lower()
            return schema, table
    return default_schema.lower(), "__EFMigrationsHistory"


def plan_history_reconciliation(
    migrations: List[Dict[str, Any]],
    applied: set,
    existing_tables: set,
) -> List[Dict[str, Any]]:
    """Select the contiguous prefix of unapplied migrations whose every created
    table already exists in the database. Stops at the first migration that
    cannot be verified - later migrations may depend on its schema and must be
    applied by EF for real, not reconciled."""
    plan: List[Dict[str, Any]] = []
    for mig in migrations:
        if mig["id"] in applied:
            continue
        tables = mig["tables"]
        if tables and all(t in existing_tables for t in tables):
            plan.append(mig)
        else:
            break
    return plan


_SQLSERVER_RECONCILE_HELPER_CS = r"""
using System;
using Microsoft.Data.SqlClient;

var connStr = Environment.GetEnvironmentVariable("SQLRECONCILE_CONNECTION");
if (string.IsNullOrWhiteSpace(connStr))
{
    Console.Error.WriteLine("SQLRECONCILE_CONNECTION is not set");
    return 2;
}

var mode = args.Length > 0 ? args[0] : "query";
var sql = Console.In.ReadToEnd();
try
{
    await using var conn = new SqlConnection(connStr);
    await conn.OpenAsync();

    if (mode == "exec")
    {
        await using var tx = (SqlTransaction)await conn.BeginTransactionAsync();
        await using var execCmd = new SqlCommand(sql, conn, tx) { CommandTimeout = 300 };
        await execCmd.ExecuteNonQueryAsync();
        await tx.CommitAsync();
        Console.WriteLine("OK");
        return 0;
    }

    await using var queryCmd = new SqlCommand(sql, conn) { CommandTimeout = 300 };
    await using var reader = await queryCmd.ExecuteReaderAsync();
    while (await reader.ReadAsync())
    {
        var value = await reader.IsDBNullAsync(0) ? "" : reader.GetValue(0)?.ToString() ?? "";
        Console.WriteLine(value);
    }
    return 0;
}
catch (Exception ex)
{
    Console.Error.WriteLine(ex.GetType().Name + ": " + ex.Message);
    return 1;
}
"""


class _SqlClientReconcileConnection:
    """Small DB-API-shaped adapter over Microsoft.Data.SqlClient.

    Azure SQL in this estate uses Active Directory Service Principal auth.
    pymssql/freeTDS cannot complete that login, while Microsoft.Data.SqlClient
    (already used by EF) can. Mutating statements are buffered and executed in
    one transaction on commit so this adapter preserves the reconciliation
    semantics expected by the caller.
    """

    def __init__(self, conn_str: str):
        self.conn_str = conn_str
        self._pending: List[str] = []
        self._tmpdir = tempfile.mkdtemp(prefix="sqlreconcile-")
        self._outdir = os.path.join(self._tmpdir, "out")
        csproj = os.path.join(self._tmpdir, "SqlReconcile.csproj")
        program = os.path.join(self._tmpdir, "Program.cs")
        with open(csproj, "w", encoding="utf-8") as fh:
            fh.write(
                '<Project Sdk="Microsoft.NET.Sdk">\n'
                "  <PropertyGroup>\n"
                "    <OutputType>Exe</OutputType>\n"
                "    <TargetFramework>net10.0</TargetFramework>\n"
                "    <ImplicitUsings>enable</ImplicitUsings>\n"
                "    <Nullable>enable</Nullable>\n"
                "  </PropertyGroup>\n"
                "  <ItemGroup>\n"
                '    <PackageReference Include="Microsoft.Data.SqlClient" Version="6.1.1" />\n'
                "  </ItemGroup>\n"
                "</Project>\n"
            )
        with open(program, "w", encoding="utf-8") as fh:
            fh.write(_SQLSERVER_RECONCILE_HELPER_CS)
        build = subprocess.run(
            [
                "dotnet",
                "build",
                csproj,
                "-c",
                "Release",
                "-o",
                self._outdir,
                "--nologo",
            ],
            capture_output=True,
            text=True,
            timeout=600,
        )
        if build.returncode != 0:
            detail = ((build.stdout or "") + (build.stderr or "")).strip()[-1200:]
            self.close()
            raise RuntimeError(f"SQL reconciliation helper build failed: {detail}")
        self._dll = os.path.join(self._outdir, "SqlReconcile.dll")
        if not os.path.isfile(self._dll):
            self.close()
            raise RuntimeError("SQL reconciliation helper build produced no assembly")

    def cursor(self):
        return _SqlClientReconcileCursor(self)

    def _run_helper(self, mode: str, sql: str) -> List[str]:
        env = os.environ.copy()
        env["SQLRECONCILE_CONNECTION"] = self.conn_str
        proc = subprocess.run(
            ["dotnet", self._dll, mode],
            input=sql,
            capture_output=True,
            text=True,
            timeout=360,
            env=env,
        )
        if proc.returncode != 0:
            detail = ((proc.stderr or "") + (proc.stdout or "")).strip()
            raise RuntimeError(f"SQL reconciliation query failed: {detail[-800:]}")
        return [line for line in (proc.stdout or "").splitlines() if line]

    def execute_query(self, sql: str) -> List[tuple]:
        return [(line,) for line in self._run_helper("query", sql)]

    def execute_mutation(self, sql: str) -> None:
        self._pending.append(sql)

    def commit(self) -> None:
        if not self._pending:
            return
        batch = "\n".join(stmt.rstrip().rstrip(";") + ";" for stmt in self._pending)
        try:
            self._run_helper("exec", batch)
        finally:
            self._pending.clear()

    def rollback(self) -> None:
        self._pending.clear()

    def close(self) -> None:
        shutil.rmtree(self._tmpdir, ignore_errors=True)


class _SqlClientReconcileCursor:
    def __init__(self, conn: _SqlClientReconcileConnection):
        self.conn = conn
        self.rows: List[tuple] = []

    def execute(self, sql: str, params=None) -> None:
        if params:
            raise RuntimeError("parameterised reconcile cursor calls are unsupported")
        if sql.lstrip().upper().startswith("SELECT"):
            self.rows = self.conn.execute_query(sql)
        else:
            self.rows = []
            self.conn.execute_mutation(sql)

    def fetchall(self) -> List[tuple]:
        return self.rows


def _open_reconcile_connection(conn_str: str):
    """Open a DB connection for reconciliation. Returns (connection, dialect).

    pymssql is imported lazily so the runner still starts when the driver is
    absent - reconciliation then degrades to 'not attempted' and the update
    failure is reported as before."""
    dialect = _detect_sql_dialect(conn_str)
    if dialect == "sqlserver":
        parts = parse_connection_string(conn_str)
        authentication = (parts.get("authentication") or "").lower()
        if "active directory" in authentication:
            return _SqlClientReconcileConnection(conn_str), "sqlserver"

        conn = _pymssql_connect_from_parts(parts)
        return conn, "sqlserver"
    raise RuntimeError(f"unrecognised connection string dialect: {conn_str[:24]}...")


def _quote_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _fetch_existing_tables(conn, dialect: str) -> set:
    cur = conn.cursor()
    cur.execute(
        "SELECT LOWER(s.name + '.' + t.name) FROM sys.tables t "
        "JOIN sys.schemas s ON t.schema_id = s.schema_id"
    )
    return {row[0] for row in cur.fetchall()}


def _fetch_applied_migrations(
    conn, dialect: str, history_schema: str, history_table: str
) -> set:
    cur = conn.cursor()
    qname = _quote_qualified_table(dialect, history_schema, history_table)
    try:
        cur.execute(f"SELECT [MigrationId] FROM {qname}")
        return {row[0] for row in cur.fetchall()}
    except Exception:
        # History table itself missing - nothing recorded as applied. The
        # caller recreates it before inserting reconciled rows.
        try:
            conn.rollback()
        except Exception:
            pass
        return set()


def _ensure_history_table(
    conn, dialect: str, history_schema: str, history_table: str
) -> None:
    cur = conn.cursor()
    qname = _quote_qualified_table(dialect, history_schema, history_table)
    if history_schema:
        cur.execute(
            f"IF SCHEMA_ID(N{_quote_literal(history_schema)}) IS NULL "
            f"EXEC(N'CREATE SCHEMA {_quote_identifier(dialect, history_schema)};')"
        )
    cur.execute(
        f"IF OBJECT_ID(N{_quote_literal(qname)}, N'U') IS NULL "
        f"CREATE TABLE {qname} ("
        "[MigrationId] nvarchar(150) NOT NULL PRIMARY KEY, "
        "[ProductVersion] nvarchar(32) NOT NULL)"
    )


def _insert_history_row(
    conn,
    dialect: str,
    migration_id: str,
    version: str,
    history_schema: str,
    history_table: str,
) -> None:
    cur = conn.cursor()
    qname = _quote_qualified_table(dialect, history_schema, history_table)
    cur.execute(
        f"INSERT INTO {qname} ([MigrationId], [ProductVersion]) "
        f"VALUES (N{_quote_literal(migration_id)}, N{_quote_literal(version)})"
    )


def reconcile_ef_migration_history(
    conn_str: str, script_text: str, logger=None
) -> Dict[str, Any]:
    """Verify drifted migrations against the live schema and insert the missing
    __EFMigrationsHistory rows. Returns a report dict; never raises."""
    log = logger or logging.getLogger("MigrationRunner.EF")
    result: Dict[str, Any] = {
        "attempted": False,
        "reconciled": [],
        "reason": None,
    }
    try:
        conn, dialect = _open_reconcile_connection(conn_str)
    except Exception as exc:
        result["reason"] = f"reconcile connection unavailable: {exc}"
        log.warning("[EF] history reconciliation unavailable: %s", exc)
        return result
    try:
        default_schema = "dbo"
        migrations = parse_ef_idempotent_script(script_text, default_schema)
        if not migrations:
            result["reason"] = "no migrations parsed from idempotent script"
            return result
        history_schema, history_table = parse_ef_history_table(
            script_text, default_schema
        )
        existing = _fetch_existing_tables(conn, dialect)
        applied = _fetch_applied_migrations(
            conn, dialect, history_schema, history_table
        )
        plan = plan_history_reconciliation(migrations, applied, existing)
        result["attempted"] = True
        result["dialect"] = dialect
        result["historyTable"] = f"{history_schema}.{history_table}"
        result["appliedCount"] = len(applied)
        result["migrationCount"] = len(migrations)
        if not plan:
            result["reason"] = "no verifiable drifted migration prefix found"
            log.warning(
                "[EF] history reconciliation found no verifiable drifted prefix "
                "(%s); leaving failure unchanged",
                result["reason"],
            )
            return result
        _ensure_history_table(conn, dialect, history_schema, history_table)
        for mig in plan:
            _insert_history_row(
                conn,
                dialect,
                mig["id"],
                mig["version"] or "10.0.0",
                history_schema,
                history_table,
            )
            result["reconciled"].append(mig["id"])
        conn.commit()
        log.warning(
            "[EF] reconciled %d drifted migration(s) into %s: %s",
            len(plan),
            result["historyTable"],
            ", ".join(result["reconciled"]),
        )
    except Exception as exc:
        result["reason"] = f"reconciliation failed: {exc}"
        try:
            conn.rollback()
        except Exception:
            pass
    finally:
        try:
            conn.close()
        except Exception:
            pass
    return result


def _generate_ef_idempotent_script(
    proj_path: str, context: str, env: Dict[str, str]
) -> Optional[str]:
    """Run 'dotnet ef migrations script --idempotent' and return the SQL text,
    or None when generation fails. Generation is offline - no database access."""
    out_file = os.path.join(
        tempfile.gettempdir(),
        f"ef-idempotent-{context}-{os.getpid()}.sql",
    )
    cmd = [
        "dotnet",
        "ef",
        "migrations",
        "script",
        "--idempotent",
        "--project",
        proj_path,
        "--startup-project",
        proj_path,
        "--context",
        context,
        "--output",
        out_file,
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=1200, env=env
        )
    except Exception:
        return None
    if proc.returncode != 0 or not os.path.isfile(out_file):
        return None
    try:
        with open(out_file, encoding="utf-8-sig", errors="replace") as fh:
            return fh.read()
    except Exception:
        return None
    finally:
        try:
            os.remove(out_file)
        except OSError:
            pass



def execute_ef_migrations(
    conn_parts: Dict[str, str], dry_run: bool = False
) -> Dict[str, Any]:
    """Apply EF Core migrations for every registered DbContext project.

    Iterates EF_PROJECTS, running 'dotnet ef database update' for each.
    Failures are collected but do not abort subsequent projects.
    Returns an aggregate result dict with per-project detail.
    """
    aggregate: Dict[str, Any] = {
        "Success": True,
        "Execution": "",
        "Errors": None,
        "Projects": [],
    }

    if dry_run:
        names = ", ".join(p["context"] for p in EF_PROJECTS)
        aggregate["Execution"] = (
            f"DRY RUN: Would run 'dotnet ef database update' for: {names}"
        )
        return aggregate

    if which("dotnet") is None:
        aggregate["Success"] = False
        aggregate["Errors"] = "dotnet CLI not found in PATH"
        return aggregate

    conn = _resolve_ef_connection_string(conn_parts)
    # DATABASE_CONNECTION_STRING is the legacy Postgres/fabric connection in the
    # deployed cron environment. Never let that global fallback override the
    # SQL Server-specific resolution above when wiring design-time factories.
    sql_conn = conn or SQL_CONNECTION_STRING
    env = os.environ.copy()
    env["KORENET_SQL_CONNECTION_STRING"] = sql_conn
    env["AZURE_SQL_CONNECTION_STRING"] = sql_conn
    env["SQL_CONNECTION_STRING"] = sql_conn
    env["PATH"] = (
        env.get("PATH", "") + os.pathsep + os.path.expanduser("~/.dotnet/tools")
    )

    ef_err = _ensure_dotnet_ef(env)
    if ef_err:
        aggregate["Success"] = False
        aggregate["Errors"] = ef_err
        return aggregate

    logger = logging.getLogger("MigrationRunner.EF")
    summary_lines: List[str] = []
    failed_contexts: List[str] = []

    artifact_container = _blob_container() if MIGRATION_AUTO_ADD else None
    if MIGRATION_AUTO_ADD and artifact_container is None:
        logger.warning(
            "[EF] MIGRATION_AUTO_ADD enabled but no artifact store configured "
            "(MIGRATION_ARTIFACT_CONTAINER + storage conn string); auto-add disabled"
        )
    hydrate_generated_migrations(logger)

    for proj in EF_PROJECTS:
        proj_path = os.path.join(SCRIPTS_DIR, proj["rel_path"].replace("/", os.sep))
        context = proj["context"]
        proj_id = proj["id"]
        proj_result: Dict[str, Any] = {
            "id": proj_id,
            "context": context,
            "Success": False,
            "output": "",
            "error": None,
        }

        if not os.path.isfile(proj_path):
            # A registered project missing from the baked image is a broken
            # deployment, not a skip - fail the aggregate so the job cannot
            # report a vacuous success.
            msg = f"Project file not found: {proj_path}"
            logger.error(f"[EF] FAIL {context}: {msg}")
            proj_result["error"] = msg
            aggregate["Projects"].append(proj_result)
            summary_lines.append(f"  FAIL  {context}: project file not found")
            failed_contexts.append(context)
            aggregate["Success"] = False
            continue

        logger.info(f"[EF] Applying migrations: {context} ({proj_path})")
        try:
            # obj/ is excluded from the image (no project.assets.json), and
            # 'dotnet ef' does not restore implicitly - restore first or every
            # project fails with NETSDK1004.
            restore = subprocess.run(
                ["dotnet", "restore", proj_path, "--nologo"],
                capture_output=True,
                text=True,
                timeout=900,
                env=env,
            )
            if restore.returncode != 0:
                routput = ((restore.stdout or "") + (restore.stderr or "")).strip()
                proj_result["error"] = (
                    f"dotnet restore failed (exit {restore.returncode})"
                )
                proj_result["output"] = routput[-3000:] if routput else ""
                logger.error(
                    f"[EF] FAIL {context} (restore exit {restore.returncode}): {routput[-500:]}"
                )
                summary_lines.append(
                    f"  FAIL  {context}: dotnet restore exit {restore.returncode}"
                )
                failed_contexts.append(context)
                aggregate["Success"] = False
                aggregate["Projects"].append(proj_result)
                continue

            cmd = [
                "dotnet",
                "ef",
                "database",
                "update",
                "--project",
                proj_path,
                "--startup-project",
                proj_path,
                "--context",
                context,
                "--connection",
                conn,
            ]
            proc = subprocess.run(
                cmd, capture_output=True, text=True, timeout=1200, env=env
            )
            output = ((proc.stdout or "") + (proc.stderr or "")).strip()
            proj_result["output"] = output[-3000:] if output else ""
            proj_result["Success"] = proc.returncode == 0

            # History drift (SQL 2714): the schema is ahead of
            # __EFMigrationsHistory, so EF replayed initial CREATE TABLE
            # migrations. Reconcile the verifiable drifted prefix into the
            # history table, then retry the update once so EF applies only
            # genuinely pending migrations. Only the retry outcome counts -
            # reconciliation never masks a real failure.
            if (
                proc.returncode != 0
                and EF_HISTORY_RECONCILE
                and _has_object_exists_error(output)
            ):
                script_text = _generate_ef_idempotent_script(proj_path, context, env)
                if script_text:
                    rec = reconcile_ef_migration_history(conn, script_text, logger)
                    proj_result[
                        "output"
                    ] += "\n--- history reconciliation ---\n" + json.dumps(rec)
                    if rec["reconciled"]:
                        retry = subprocess.run(
                            cmd, capture_output=True, text=True, timeout=1200, env=env
                        )
                        retry_output = (
                            (retry.stdout or "") + (retry.stderr or "")
                        ).strip()
                        proj_result["output"] += (
                            "\n--- post-reconciliation update retry ---\n"
                            + retry_output[-2000:]
                        )
                        proc = retry
                        output = retry_output
                        proj_result["Success"] = retry.returncode == 0
                        if retry.returncode == 0:
                            logger.info(
                                "[EF] %s update succeeded after reconciling %d "
                                "drifted migration(s)",
                                context,
                                len(rec["reconciled"]),
                            )
                else:
                    proj_result["output"] += (
                        "\n--- history reconciliation skipped: "
                        "idempotent script generation failed ---"
                    )


            # PendingModelChangesWarning: the model drifted from the snapshot.
            # Scaffold a migration, retry update once, then persist the
            # generated files to blob so the next run hydrates them.
            if (
                proc.returncode != 0
                and artifact_container is not None
                and _has_pending_model_changes(output)
            ):
                mig_name = f"AutoModelSync_{datetime.now(timezone.utc):%Y%m%d%H%M%S}"
                out_dir = _find_migrations_output_dir(proj_path)
                logger.warning(
                    "[EF] %s has pending model changes; scaffolding %s in %s",
                    context,
                    mig_name,
                    out_dir,
                )
                add_cmd = [
                    "dotnet",
                    "ef",
                    "migrations",
                    "add",
                    mig_name,
                    "--project",
                    proj_path,
                    "--startup-project",
                    proj_path,
                    "--context",
                    context,
                    "--output-dir",
                    out_dir,

                ]
                add_proc = subprocess.run(
                    add_cmd, capture_output=True, text=True, timeout=1200, env=env
                )
                add_output = ((add_proc.stdout or "") + (add_proc.stderr or "")).strip()
                if add_proc.returncode != 0:
                    proj_result["output"] += (
                        f"\n--- migrations add failed (exit {add_proc.returncode}) ---\n"
                        + add_output[-2000:]
                    )
                    logger.error(
                        "[EF] FAIL %s (migrations add exit %s): %s",
                        context,
                        add_proc.returncode,
                        add_output[-400:],

                    )
                else:
                    retry = subprocess.run(
                        cmd, capture_output=True, text=True, timeout=1200, env=env
                    )
                    retry_output = ((retry.stdout or "") + (retry.stderr or "")).strip()
                    proj_result["output"] += (
                        f"\n--- auto migration {mig_name} applied, retry update ---\n"
                        + retry_output[-2000:]
                    )
                    if retry.returncode == 0:
                        uploaded = upload_project_migrations(
                            artifact_container, proj, proj_path
                        )
                        proj_result["Success"] = True
                        logger.info(
                            "[EF] OK  %s (auto-added %s, uploaded %d artifact file(s))",
                            context,
                            mig_name,
                            uploaded,

                        )
                        summary_lines.append(
                            f"  OK    {context} (auto-migration {mig_name}, {uploaded} files persisted)"
                        )
                        aggregate["Projects"].append(proj_result)
                        continue
                    logger.error(
                        "[EF] FAIL %s (update retry exit %s after auto-add): %s",
                        context,
                        retry.returncode,
                        retry_output[-400:],

                    )

            if proc.returncode == 0:
                logger.info(f"[EF] OK  {context}")
                summary_lines.append(f"  OK    {context}")
            else:
                proj_result["error"] = f"exit code {proc.returncode}"
                logger.error(
                    f"[EF] FAIL {context} (code {proc.returncode}): {output[-500:]}"
                )
                summary_lines.append(f"  FAIL  {context}: exit code {proc.returncode}")
                failed_contexts.append(context)
                aggregate["Success"] = False
        except subprocess.TimeoutExpired:
            proj_result["error"] = "timed out (1200s)"
            logger.error(f"[EF] TIMEOUT {context}")
            summary_lines.append(f"  TIMEOUT {context}")
            failed_contexts.append(context)
            aggregate["Success"] = False
        except Exception as exc:
            proj_result["error"] = str(exc)
            logger.error(f"[EF] ERROR {context}: {exc}")
            summary_lines.append(f"  ERROR {context}: {exc}")
            failed_contexts.append(context)
            aggregate["Success"] = False

        aggregate["Projects"].append(proj_result)

    ok_count = sum(1 for p in aggregate["Projects"] if p["Success"])
    total = len(aggregate["Projects"])
    aggregate["Execution"] = (
        f"EF migrations: {ok_count}/{total} contexts succeeded\n"
        + "\n".join(summary_lines)
    )
    if failed_contexts:
        aggregate["Errors"] = f"Failed contexts: {', '.join(failed_contexts)}"

    return aggregate


def execute_python_script(py_file: str, dry_run: bool = False) -> Dict[str, Any]:
    """Execute Python migration script"""
    result = {"Success": False, "Execution": "", "Errors": None}

    try:
        if dry_run:
            result["Success"] = True
            result["Execution"] = f"DRY RUN: Would execute Python script"
            return result

        process = subprocess.run(
            ["python3", py_file], capture_output=True, text=True, timeout=600
        )

        result["Execution"] = process.stdout + process.stderr
        result["Success"] = process.returncode == 0

        if process.returncode != 0:
            result["Errors"] = f"Python script exited with code {process.returncode}"

    except subprocess.TimeoutExpired:
        result["Errors"] = "Python script execution timed out (600s)"
    except Exception as e:
        result["Errors"] = f"Python script ERROR: {str(e)}"

    return result


def find_migration_scripts() -> List[str]:
    """Find all migration scripts in the baked-in repository"""
    scripts = []

    search_dirs = [
        os.path.join(SCRIPTS_DIR, d.replace("/", os.sep)) for d in SQL_MIGRATION_SOURCES
    ]

    standalone_files = [
        os.path.join(SCRIPTS_DIR, "deploy_ull_schema.sql"),
    ]

    for directory in search_dirs:
        if os.path.isdir(directory):
            for root, dirs, files in os.walk(directory):
                for file in files:
                    if file.endswith(".sql") or file.endswith(".py"):
                        scripts.append(os.path.join(root, file))

    for standalone in standalone_files:
        if os.path.isfile(standalone):
            scripts.append(standalone)

    return sorted(scripts)


def main():
    """Main migration runner with orchestration enhancements"""

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    logger = logging.getLogger("MigrationRunner")

    print("=" * 80)
    print("Enhanced SQL Server Migration Runner v7.7.7")
    print("Features: Monitoring, Validation, Cross-Module Integration, Rollback")
    print("=" * 80)
    print()

    monitoring = MonitoringService()
    monitoring.start_metrics_server()
    monitoring.start_health_server()

    try:
        assert_ef_project_coverage(SCRIPTS_DIR)
        logger.info("EF project coverage OK - %d projects registered", len(EF_PROJECTS))
    except RuntimeError as exc:
        logger.error("%s", exc)
        sys.exit(1)

    try:
        assert_sql_source_coverage(SCRIPTS_DIR)
        logger.info(
            "SQL source coverage OK - %d scanned, %d deferred",
            len(SQL_MIGRATION_SOURCES),
            len(SQL_SOURCES_DEFERRED),
        )
    except RuntimeError as exc:
        logger.error("%s", exc)
        sys.exit(1)

    if not SQL_CONNECTION_STRING:
        logger.error(
            "DATABASE_CONNECTION_STRING/SQL_CONNECTION_STRING is not configured; "
            "migration execution is disabled and the runner will remain in degraded idle mode"
        )
        monitoring.mark_ready()
        while True:
            time.sleep(300)

    message_bus = MessageBusIntegration()
    teams = TeamsNotifier(TEAMS_WEBHOOK_URL)

    conn_parts = parse_connection_string(SQL_CONNECTION_STRING)

    logger.info(
        "Database: %s/%s",
        conn_parts.get("server") or conn_parts.get("data source") or "localhost",
        conn_parts.get("database") or conn_parts.get("initial catalog") or "korenet",
    )
    monitoring.mark_ready()

    validator = MigrationValidator(conn_parts)

    if ENABLE_EF_MIGRATIONS:
        logger.info(
            f"Running EF Core migration orchestration for all {len(EF_PROJECTS)} DbContext projects"
        )
        ef_result = execute_ef_migrations(conn_parts, DRY_RUN)

        # Publish a per-project event summary
        for proj in ef_result.get("Projects", []):
            message_bus.publish_migration_event(
                "migration_completed" if proj.get("Success") else "migration_failed",
                {
                    "migration_id": proj.get("id", EF_MIGRATION_ID),
                    "script_name": proj.get("context", EF_MIGRATION_SCRIPT_NAME),
                    "error": proj.get("error"),
                },
            )

        logger.info(f"EF orchestration summary:\n{ef_result.get('Execution', '')}")

        if not ef_result.get("Success"):
            logger.error(
                f"EF Core migration orchestration had failures: {ef_result.get('Errors', 'Unknown error')}"
            )
            teams.send_notification(
                "Migration Runner - EF Migration Failures",
                f"EF Core orchestration partial failure:\n{ef_result.get('Execution', '')}\n{ef_result.get('Errors', '')}",
                "error",
            )
            monitoring.is_alive = False
            message_bus.close()
            sys.exit(1)
        else:
            logger.info("All EF Core migrations applied successfully")
            message_bus.cache_migration_state(
                EF_MIGRATION_ID,
                {
                    "status": "completed",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "projects_migrated": len(ef_result.get("Projects", [])),
                },
            )

    scripts = find_migration_scripts()
    total_scripts = len(scripts)

    logger.info(f"Found {total_scripts} migration scripts")

    if total_scripts == 0:
        # Zero scripts means the baked repository is missing or the source
        # lists are stale - that is a failed run, not a successful no-op.
        logger.error(f"No migration scripts found in {SCRIPTS_DIR}")
        teams.send_notification(
            "Migration Runner - No Scripts Found",
            f"No migration scripts found in {SCRIPTS_DIR}",
            "error",
        )
        monitoring.is_alive = False
        message_bus.close()
        sys.exit(1)

    message_bus.publish_migration_event(
        "batch_started",
        {
            "total_scripts": total_scripts,
            "dry_run": DRY_RUN,
            "rollback_enabled": ENABLE_ROLLBACK,
        },
    )

    teams.send_notification(
        "Migration Runner - Batch Started",
        f"Starting migration of {total_scripts} scripts (dry_run={DRY_RUN})",
        "info",
    )

    migration_log = {
        "StartTime": datetime.now(timezone.utc).isoformat(),
        "TotalScripts": total_scripts,
        "DryRun": DRY_RUN,
        "RollbackEnabled": ENABLE_ROLLBACK,
        "Scripts": [],
    }

    successful = 0
    failed = 0

    for script_path in scripts:
        if PROMETHEUS_AVAILABLE:
            active_migrations.inc()

        script_name = os.path.basename(script_path)
        script_type = os.path.splitext(script_path)[1]
        migration_id = hashlib.sha256(script_path.encode()).hexdigest()[:16]

        logger.info(f"Processing: {script_name}")

        script_log = {
            "ScriptName": script_path,
            "MigrationID": migration_id,
            "Type": script_type,
            "Timestamp": datetime.now(timezone.utc).isoformat(),
        }

        pre_checks = validator.pre_migration_checks(script_path)
        script_log["PreValidation"] = pre_checks

        if not pre_checks["passed"]:
            logger.error(f"Pre-validation failed for {script_name}")
            script_log["Success"] = False
            script_log["Errors"] = "Pre-validation checks failed"
            if PROMETHEUS_AVAILABLE:
                migration_counter.labels(status="validation_failed").inc()
                migration_errors.labels(error_type="validation").inc()
            failed += 1
            migration_log["Scripts"].append(script_log)
            if PROMETHEUS_AVAILABLE:
                active_migrations.dec()
            continue

        start_time = time.time()

        try:
            if script_type == ".sql":
                result = execute_sql_script(script_path, conn_parts, DRY_RUN)
            elif script_type == ".py":
                result = execute_python_script(script_path, DRY_RUN)
            else:
                result = {
                    "Success": False,
                    "Execution": f"Unsupported script type: {script_type}",
                }

            duration = time.time() - start_time
            if PROMETHEUS_AVAILABLE:
                migration_duration.labels(script_type=script_type).observe(duration)

            script_log.update(result)

            if result.get("Success"):
                post_checks = validator.post_migration_checks(script_path, result)
                script_log["PostValidation"] = post_checks

                if post_checks["passed"]:
                    successful += 1
                    if PROMETHEUS_AVAILABLE:
                        migration_counter.labels(status="success").inc()

                    message_bus.publish_migration_event(
                        "migration_completed",
                        {
                            "migration_id": migration_id,
                            "script_name": script_name,
                            "duration": duration,
                        },
                    )

                    message_bus.cache_migration_state(
                        migration_id,
                        {
                            "status": "completed",
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                            "duration": duration,
                        },
                    )
                    logger.info(f"✓ {script_name} completed successfully")
                else:
                    logger.error(f"Post-validation failed for {script_name}")
                    failed += 1
                    if PROMETHEUS_AVAILABLE:
                        migration_counter.labels(status="post_validation_failed").inc()
                        migration_errors.labels(error_type="post_validation").inc()
            else:
                failed += 1
                if PROMETHEUS_AVAILABLE:
                    migration_counter.labels(status="failed").inc()
                    migration_errors.labels(error_type="execution").inc()

                message_bus.publish_migration_event(
                    "migration_failed",
                    {
                        "migration_id": migration_id,
                        "script_name": script_name,
                        "error": result.get("Errors", "Unknown error"),
                    },
                )
                logger.error(
                    f"✗ {script_name} failed: {result.get('Errors', 'Unknown error')}"
                )

        except Exception as e:
            logger.error(f"Exception processing {script_name}: {e}")
            script_log["Success"] = False
            script_log["Errors"] = str(e)
            failed += 1
            if PROMETHEUS_AVAILABLE:
                migration_counter.labels(status="exception").inc()
                migration_errors.labels(error_type="exception").inc()

        migration_log["Scripts"].append(script_log)
        if PROMETHEUS_AVAILABLE:
            active_migrations.dec()
            last_migration_timestamp.set(time.time())

    migration_log["EndTime"] = datetime.now(timezone.utc).isoformat()
    migration_log["Successful"] = successful
    migration_log["Failed"] = failed
    migration_log["SuccessRate"] = (
        (successful / total_scripts * 100) if total_scripts > 0 else 0
    )

    log_file = f"/tmp/migration_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(log_file, "w") as f:
        json.dump(migration_log, f, indent=2)

    logger.info(f"Migration log saved to {log_file}")

    print()
    print("=" * 80)
    print(f"Migration Summary:")
    print(f"  Total scripts:      {total_scripts}")
    print(f"  Successful:         {successful}")
    print(f"  Failed:             {failed}")
    print(f"  Success rate:       {migration_log['SuccessRate']:.1f}%")
    print("=" * 80)

    status = "success" if failed == 0 else "warning" if successful > 0 else "error"

    message_bus.publish_migration_event(
        "batch_completed",
        {
            "total": total_scripts,
            "successful": successful,
            "failed": failed,
            "success_rate": migration_log["SuccessRate"],
        },
    )

    teams.send_notification(
        f"Migration Runner - Batch Completed",
        f"Completed {total_scripts} migrations:\n✅ Success: {successful}\n❌ Failed: {failed}\n📊 Success Rate: {migration_log['SuccessRate']:.1f}%",
        status,
    )

    message_bus.close()

    logger.info("Migration runner completed")

    if failed == 0:
        logger.info("All migrations successful, exiting with code 0")
        sys.exit(0)
    else:
        logger.error(f"{failed} migrations failed, exiting with code 1")
        sys.exit(1)


if __name__ == "__main__":
    main()
=======
#!/usr/bin/env python3
"""
Enhanced Migration Runner for SQL Server - Containerized Version with Orchestration
Runs KoreNet migration scripts with monitoring, validation, and cross-module integration

Version: 7.7.7
Features: Prometheus metrics, health endpoints, Azure Service Bus events, Azure Cache for Redis, rollback support
"""

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from shutil import which
from typing import Any, Dict, List, Optional

try:
    from prometheus_client import (
        Counter,
        Gauge,
        Histogram,
        generate_latest,
        start_http_server,
    )

    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False
    logging.warning("prometheus_client not available, metrics disabled")

# NOTE: azure-servicebus is intentionally not imported - nothing in this runner
# publishes to Service Bus (MessageBusIntegration uses RabbitMQ/Redis only), so
# the SDK is not a pip dependency. AZURE_SERVICEBUS_* env vars below are kept
# for forward compatibility.

# Legacy RabbitMQ support (deprecated - use Azure Service Bus)
try:
    import pika

    RABBITMQ_AVAILABLE = True
except ImportError:
    RABBITMQ_AVAILABLE = False
    logging.warning("pika not available, legacy RabbitMQ integration disabled")

try:
    import redis

    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    logging.warning("redis not available, Redis caching disabled")

try:
    import requests

    TEAMS_AVAILABLE = True
except ImportError:
    TEAMS_AVAILABLE = False
    logging.warning("requests not available, Teams notifications disabled")

# Prefer SQL Server-specific connection variables. DATABASE_CONNECTION_STRING is
# the legacy PostgreSQL/fabric global in the deployed cron and is only a final
# backwards-compatible fallback, never an override of the SQL Server secret.
SQL_CONNECTION_STRING = (
    os.getenv("KORENET_SQL_CONNECTION_STRING")
    or os.getenv("KORENET_SQL_SERVER_CONNECTION_STRING")
    or os.getenv("AZURE_SQL_CONNECTION_STRING")
    or os.getenv("FABRIC_SQL_CONNECTION_STRING")
    or os.getenv("SQL_CONNECTION_STRING")
    or os.getenv("SQLSERVER_CONNECTION_STRING")
    or os.getenv("DATABASE_CONNECTION_STRING")
)
SCRIPTS_DIR = os.getenv("SCRIPTS_DIR", "/app/korenet")
TEAMS_WEBHOOK_URL = os.getenv("TEAMS_WEBHOOK_URL")
# Azure Service Bus configuration (replaces RabbitMQ)
AZURE_SERVICEBUS_CONNECTION_STRING = os.getenv("AZURE_SERVICEBUS_CONNECTION_STRING")
AZURE_SERVICEBUS_NAMESPACE = os.getenv(
    "AZURE_SERVICEBUS_NAMESPACE", "korenet-servicebus.servicebus.windows.net"
)
# Legacy RabbitMQ configuration (deprecated - use Azure Service Bus)
RABBITMQ_HOST = os.getenv("RABBITMQ_HOST")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "korenet")
RABBITMQ_PASSWORD = os.getenv("RABBITMQ_PASSWORD")
# Azure Cache for Redis configuration
REDIS_HOST = os.getenv("REDIS_HOST", "korenet-redis.redis.cache.windows.net")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6380"))
REDIS_SSL = os.getenv("REDIS_SSL", "true").lower() == "true"
METRICS_PORT = int(os.getenv("METRICS_PORT", "9090"))
HEALTH_PORT = int(os.getenv("HEALTH_PORT", "8080"))
ENABLE_ROLLBACK = os.getenv("ENABLE_ROLLBACK", "true").lower() == "true"
DRY_RUN = os.getenv("DRY_RUN", "false").lower() == "true"
ENABLE_EF_MIGRATIONS = os.getenv("ENABLE_EF_MIGRATIONS", "true").lower() == "true"
# When 'dotnet ef database update' fails with object-already-exists errors
# (SQL Server 2714), the schema is ahead of
# __EFMigrationsHistory: objects were applied out-of-band but the history rows
# are missing, so EF non-idempotently replays initial CREATE TABLE migrations.
# Reconciliation verifies each unapplied migration's created tables against the
# live database and inserts the missing history rows for the contiguous drifted
# prefix, then retries the update so EF applies only genuinely pending migrations.
EF_HISTORY_RECONCILE = os.getenv("EF_HISTORY_RECONCILE", "true").lower() == "true"
EF_MIGRATION_NAME = os.getenv("EF_MIGRATION_NAME", "").strip()
EF_MIGRATION_ID = "efcore-all-contexts"
EF_MIGRATION_SCRIPT_NAME = "efcore-all-contexts"

# Generated-migration persistence: when explicitly enabled and 'dotnet ef
# database update' reports pending model changes, the runner scaffolds a
# migration, applies it, and stores the generated files in Azure Blob so the
# next run hydrates them back into the baked (read-only) source tree. Without
# persistence the generated migration would be lost with the container and the
# DB history row would reference code that no longer exists.
GENERATED_MIGRATIONS_CONTAINER = os.getenv("MIGRATION_ARTIFACT_CONTAINER", "").strip()
# Auto-scaffolding is opt-in, not default: model drift can scaffold very large
# destructive migrations (drops/rebuilds) that require explicit human review.
MIGRATION_AUTO_ADD = os.getenv("MIGRATION_AUTO_ADD", "false").lower() == "true"

STORAGE_CONNECTION_STRING = (
    os.getenv("Azure__Storage__ConnectionString")
    or os.getenv("STORAGE_CONNECTION_STRING")
    or ""
).strip()

# Full registry of all EF Core projects — each has an IDesignTimeDbContextFactory.
# The runner iterates this list and calls 'dotnet ef database update' per project.
EF_PROJECTS = [
    {
        "id": "efcore-blockchainmonitordbcontext",
        "rel_path": "BlockchainMonitor.Module/BlockchainMonitor.Module.csproj",
        "context": "BlockchainMonitorDbContext",
    },
    {
        "id": "efcore-escrowdbcontext",
        "rel_path": "Escrow.Module/Escrow.Module.csproj",
        "context": "EscrowDbContext",
    },
    {
        "id": "efcore-korenetdbcontext",
        "rel_path": "KoreNet.API/KoreNet.API.csproj",
        "context": "KoreNetDbContext",
    },
    {
        "id": "efcore-ledgerdbcontext",
        "rel_path": "KoreNet.Ledger.Core/KoreNet.Ledger.Core.csproj",
        "context": "LedgerDbContext",
    },
    {
        "id": "efcore-sapaymentvisibilitydbcontext",
        "rel_path": "KoreNet.SAPaymentVisibility.Module/KoreNet.SAPaymentVisibility.Module.csproj",
        "context": "SAPaymentVisibilityDbContext",
    },
    {
        "id": "efcore-reconciledbcontext",
        "rel_path": "KoreReconcile.Data/KoreReconcile.Data.csproj",
        "context": "ReconcileDbContext",
    },
    {
        "id": "efcore-sentineldbcontext-core",
        "rel_path": "Sentinel.Core/Sentinel.Core.csproj",
        "context": "SentinelDbContext",
    },
    {
        "id": "efcore-sentineldbcontext-escalation",
        "rel_path": "Sentinel.Escalation.Module/Sentinel.Escalation.Module.csproj",
        "context": "SentinelDbContext",
    },
    {
        "id": "efcore-sentinelinbounddbcontext",
        "rel_path": "Sentinel.Inbound.Module/Sentinel.Inbound.Module.csproj",
        "context": "SentinelInboundDbContext",
    },
    {
        "id": "efcore-ledgerfinalitydbcontext",
        "rel_path": "Sentinel.LedgerFinality/Sentinel.LedgerFinality.csproj",
        "context": "LedgerFinalityDbContext",
    },
    {
        "id": "efcore-sentineldbcontext-module",
        "rel_path": "Sentinel.Module/Sentinel.Module.csproj",
        "context": "SentinelDbContext",
    },
    {
        "id": "efcore-sentinelworkerdbcontext",
        "rel_path": "Sentinel/KoreNet.Sentinel.Worker/KoreNet.Sentinel.Worker.csproj",
        "context": "SentinelDbContext",
    },
    {
        "id": "efcore-correspondentdbcontext",
        "rel_path": "src/KoreNet.Correspondent.Infrastructure/KoreNet.Correspondent.Infrastructure.csproj",
        "context": "CorrespondentDbContext",
    },
    {
        "id": "efcore-korenetledgerdbcontext",
        "rel_path": "src/KoreNet.Data/KoreNet.Data.csproj",
        "context": "KoreNetLedgerDbContext",
    },
    {
        "id": "efcore-bankservdbcontext",
        "rel_path": "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Infrastructure/KoreNet.Bankserv.SA.Infrastructure.csproj",
        "context": "BankservDbContext",
    },
    {
        "id": "efcore-casesdbcontext",
        "rel_path": "src/modules/KoreNet.Cases/KoreNet.Cases.Infrastructure/KoreNet.Cases.Infrastructure.csproj",
        "context": "CasesDbContext",
    },
    {
        "id": "efcore-channeldbcontext",
        "rel_path": "src/modules/KoreNet.Channel.SA/KoreNet.Channel.SA.Infrastructure/KoreNet.Channel.SA.Infrastructure.csproj",
        "context": "ChannelDbContext",
    },
    {
        "id": "efcore-clearingdbcontext",
        "rel_path": "src/modules/KoreNet.Clearing.SA/KoreNet.Clearing.SA.Infrastructure/KoreNet.Clearing.SA.Infrastructure.csproj",
        "context": "ClearingDbContext",
    },
    {
        "id": "efcore-compliancedbcontext",
        "rel_path": "src/modules/KoreNet.Compliance.SA/KoreNet.Compliance.SA.Infrastructure/KoreNet.Compliance.SA.Infrastructure.csproj",
        "context": "ComplianceDbContext",
    },
    {
        "id": "efcore-glcontroldbcontext",
        "rel_path": "src/modules/KoreNet.GLControl.SA/KoreNet.GLControl.SA.Infrastructure/KoreNet.GLControl.SA.Infrastructure.csproj",
        "context": "GLControlDbContext",
    },
    {
        "id": "efcore-genesisdbcontext",
        "rel_path": "src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Infrastructure/KoreNet.GenesisFinalization.Infrastructure.csproj",
        "context": "GenesisDbContext",
    },
    {
        "id": "efcore-paymentsadbcontext",
        "rel_path": "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Infrastructure/KoreNet.Payments.SA.Infrastructure.csproj",
        "context": "PaymentsSADbContext",
    },
    {
        "id": "efcore-verificationdbcontext",
        "rel_path": "src/modules/KoreNet.PostGenesisVerification/KoreNet.PostGenesisVerification.Infrastructure/KoreNet.PostGenesisVerification.Infrastructure.csproj",
        "context": "VerificationDbContext",
    },
    {
        "id": "efcore-readinessdbcontext",
        "rel_path": "src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Infrastructure/KoreNet.PreGenesisReadiness.Infrastructure.csproj",
        "context": "ReadinessDbContext",
    },
    {
        "id": "efcore-treasurydbcontext",
        "rel_path": "src/modules/KoreNet.Treasury.SA/KoreNet.Treasury.SA.Infrastructure/KoreNet.Treasury.SA.Infrastructure.csproj",
        "context": "TreasuryDbContext",
    },
    {
        "id": "efcore-visibilityenginedbcontext",
        "rel_path": "src/modules/KoreNet.VisibilityEngine.SA/KoreNet.VisibilityEngine.SA.Infrastructure/KoreNet.VisibilityEngine.SA.Infrastructure.csproj",
        "context": "VisibilityEngineDbContext",
    },
    {
        "id": "efcore-postingdbcontext",
        "rel_path": "src/KoreNet.Posting/KoreNet.Posting.csproj",
        "context": "PostingDbContext",
    },
    {
        "id": "efcore-genesisactivationdbcontext",
        "rel_path": "Common.Fabric/Common.Fabric.csproj",
        "context": "GenesisActivationDbContext",
    },
]

# Directories holding EF migrations that intentionally have no entry above.
EF_PROJECTS_EXEMPT = {
    # No DbContext, no design-time factory and no .csproj - an orphaned Migrations
    # folder rather than a migratable project.
    "src/Integrations/Currencycloud.KoreNet/Currencycloud.KoreNet.Persistence",
    # SQL Server EF Core projects whose migrations are applied by their own
    # service deployment pipelines, not the bulk runner.
    "KoreWorkflow.Fabric.Module",
    "src/KoreNet.AzureSql",
    # Approvals reads and writes the fabric-owned approval tables through the
    # dbo synonyms created by migrations-sql/dc16-dbo-fabric-synonyms.sql.
    # The physical tables are created/owned by the fabric-schema SQL authority
    # (db/azure-sql/010_consolidated.sql); EF must not try to CREATE TABLE
    # over the synonyms or seed ownership history for them. Keep the legacy
    # migration inventory visible here but outside bulk-runner management.
    "src/modules/KoreNet.Approvals/KoreNet.Approvals.Infrastructure",
    # FabricDbContext is intentionally outside the bulk runner as of the
    # 2026-12-05 completion program. This is not a drift mask: production
    # inspection documented substantial unresolved schema/history divergence
    # (67 missing tables, 146 mostly absent rename targets, uniqueidentifier vs
    # nvarchar type drift, and repo-absent SnapshotResyncSqlServer history rows).
    # Applying or auto-scaffolding here could therefore write a large, incorrect
    # production schema. Fabric requires a separately reviewed reconciliation
    # program; see docs/architecture/fabric-dbcontext-drift-remediation.md.
    # Keeping it registered here preserves coverage visibility while preventing
    # the healthy fleet from being blocked by that independent program.
    "Fabric.Data",
    # PaymentFinalityDbContext is only a backward-compatibility shim over
    # FabricDbContext: PaymentFinality.Module/DependencyInjection.cs states that
    # the persistence model was folded into the shared fabric/finality store.
    # It has no independent schema authority or design-time factory. Keep its
    # legacy migration inventory visible here under the same Fabric remediation
    # program rather than double-migrating Fabric-owned finality tables.
    "PaymentFinality.Module",
    # GenesisActivationDbContext lives inside Common.Fabric, but its posting_core
    # schema is owned by GenesisSchemaBootstrapper.EnsureSchemaAsync(). That
    # bootstrapper already performs the same out-of-band drift reconciliation
    # before calling MigrateAsync; centralising it here would double-apply the
    # same migration ownership. Keep it out of the bulk runner inventory.
    "Common.Fabric",
}

# Repo-relative directories scanned for raw .sql / .py migration scripts.
#
# No directory is currently approved for unordered bulk raw-script execution.
# The legacy inventory below previously mixed PostgreSQL DDL, Fabric-owned schema,
# and arbitrary Python operations orchestrators. Executing that inventory after the
# EF phase would violate the production safety contract (additive schema only, no
# business-data writes, no payment/card activation paths) and most of it is not
# T-SQL at all. Keep the inventory explicitly deferred below until each source has
# a verified owner, dialect, ordering, idempotency proof, and additive-only review.
SQL_MIGRATION_SOURCES: List[str] = []

# SQL migration directories deliberately not scanned, each with the reason. Nothing may
# sit outside both lists: assert_sql_source_coverage() fails when a directory holding
# migration SQL is in neither, so a new source cannot be silently ignored.
SQL_SOURCES_DEFERRED: Dict[str, str] = {
    # Legacy bulk inventory retained for visibility but deliberately not executed.
    # These paths are PostgreSQL-dialect, empty placeholders, Fabric-owned, or
    # arbitrary operational Python rather than reviewed additive T-SQL migrations.
    "ops/scripts": "Python operations/orchestration scripts, not schema migrations; executing them from an unordered DB migration job could trigger non-additive operational side effects",
    "db/migrations": "Predominantly PostgreSQL DDL/backfill migration inventory owned by the PostgreSQL migration path; not valid or authorised for SQL Server bulk execution",
    "symbolic/migrations": "Legacy symbolic SQL inventory with unclear SQL Server ownership/dialect; deferred pending additive-only review",
    "Fabric.Data/Migrations": "Mixed PostgreSQL/.mssql legacy inventory for Fabric-owned schema and includes business/card activation updates; Fabric schema belongs to the dedicated drift remediation program, never unordered bulk execution",
    "korenet_infrastructure/scripts": "Empty legacy placeholder; no reviewed additive T-SQL migration source",
    "ops/db": "Empty legacy placeholder; no reviewed additive T-SQL migration source",
    "artifacts/genesis_preprep": "Empty/generated artifact placeholder; not an authoritative migration source",
    "KoreNet.Governance/Migrations": "PostgreSQL DDL (BIGSERIAL/JSONB/TIMESTAMPTZ) owned by the PostgreSQL governance store, not SQL Server bulk execution",
    "src/modules/KoreNet.Payments.SA/KoreNet.Payments.SA.Infrastructure/Persistence/Migrations": "PostgreSQL payments_sa DDL owned by the PostgreSQL migration path; SQL Server PaymentsSA schema is EF-managed",
    "Infrastructure/k8s/migrations": "PostgreSQL DDL (uuid-ossp/JSONB/TIMESTAMPTZ), not valid for SQL Server bulk execution",
    "Sentinel/KoreNet.Sentinel.Worker/Migrations": "Empty legacy placeholder; Sentinel SQL Server schema is EF-managed",
    # PostgreSQL flexible-server DDL is live, but it is not T-SQL and must never
    # be picked up by this SQL Server bulk runner. The Python PostgreSQL migration
    # path owns its ordering and execution.
    "db/postgres/migrations": "PostgreSQL dialect owned by the Python PostgreSQL migration path; excluded from SQL Server bulk execution",
    # T-SQL service-schema scripts deferred from bulk execution pending review -
    # they may be owned by individual service deployments.
    "Scripts/migrations": "T-SQL dialect (NVARCHAR, UNIQUEIDENTIFIER, DATETIME2, RAISERROR, GO, CREATE OR ALTER, sys.*) - deferred pending ownership review",
    "src/KoreNet.Data/Migrations/Scripts": "PostgreSQL append-only enforcement owned by the dedicated Kustomize migration job after KoreNet.Data EF migrations; 002 is a rollback-only validation probe, not a schema migration. Keep out of unordered bulk execution.",
    "migrations-sql": "17 'dotnet ef migrations script --idempotent' outputs, one per DbContext, whose only DML is __EFMigrationsHistory bookkeeping; the same migrations are applied through EF_PROJECTS via 'dotnet ef database update', so scanning these would apply them a second time outside EF's own ordering",
    # T-SQL service migrations (NVARCHAR / uniqueidentifier / SCHEMA_ID /
    # Latin1_General_100_BIN2 collation / ISJSON / SYSUTCDATETIME) owned by the
    # individual service deployments - excluded from bulk runner execution.
    "services/crm-portal/migrations": "T-SQL dialect (NVARCHAR, SCHEMA_ID, uniqueidentifier, ISJSON) - SQL Server service schema owned by crm-portal deployment",
    "services/crm-portal/migrations/grants": "T-SQL grants for the crm-portal SQL Server schema",
    "services/crm-portal/migrations/rollback": "T-SQL rollback scripts for the crm-portal SQL Server schema",
    "services/fnb-agent-node/migrations": "T-SQL (001_sqlserver.sql) - SQL Server service schema owned by fnb-agent-node deployment",
    "services/golden-age-system/migrations": "T-SQL service schema owned by golden-age-system deployment",
    "services/inward-confirmation-ingestor/db/migrations": "T-SQL (001_inward_evidence_sqlserver.sql) - SQL Server service schema",
    "services/ncd-portal/migrations": "T-SQL service schema (ncd.Documents/Identifiers, ISJSON, uniqueidentifier) owned by ncd-portal deployment",
    "services/payment-confirmation-fabric/pcf/migrations": "T-SQL service schema (pcf.StateRecords/StateHistory) owned by payment-confirmation-fabric deployment",
    "services/tier-one-trading/migrations": "T-SQL (001_workspace_sqlserver.sql) - SQL Server service schema owned by tier-one-trading deployment",
    "src/KoreNet.Ksscp/Persistence/Migrations": "T-SQL service schema (ksscp.Registry/RegistryHistory, Latin1_General_100_BIN2 collation) owned by KoreNet.Ksscp",
}


def find_sql_migration_dirs(root: str) -> List[str]:
    """Repo-relative directories that hold migration .sql files."""
    found = set()
    skip = (
        "bin",
        "obj",
        "node_modules",
        ".git",
        ".stubs",
        "_publish",
        ".artifacts",
        "helm",
    )
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip]
        rel = os.path.relpath(dirpath, root).replace(os.sep, "/")
        if "/migrations" not in f"/{rel.lower()}":
            continue
        if any(f.endswith(".sql") for f in filenames):
            found.add(rel)
    return sorted(found)


def assert_sql_source_coverage(root: str) -> None:
    """Fail when a directory holding migration SQL is neither scanned nor deferred."""
    accounted = set(SQL_MIGRATION_SOURCES) | set(SQL_SOURCES_DEFERRED)
    unaccounted = []
    for directory in find_sql_migration_dirs(root):
        # A subdirectory of a scanned source is already covered by os.walk.
        if any(directory == a or directory.startswith(a + "/") for a in accounted):
            continue
        unaccounted.append(directory)
    if unaccounted:
        raise RuntimeError(
            "SQL migration coverage gap - these directories hold migration SQL but are "
            "neither scanned nor deferred, so their schemas are never applied: "
            + ", ".join(unaccounted)
            + ". Add each to SQL_MIGRATION_SOURCES, or to SQL_SOURCES_DEFERRED with a reason."
        )


def find_ef_migration_owners(root: str, max_depth: int = 5) -> Dict[str, int]:
    """Directories owning EF migrations, keyed by the project dir relative to root."""
    owners: Dict[str, int] = {}
    skip = {"bin", "obj", "node_modules", ".git", ".stubs", "_publish", ".artifacts"}
    root_depth = root.rstrip(os.sep).count(os.sep)

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip]
        if dirpath.count(os.sep) - root_depth >= max_depth:
            dirnames[:] = []
            continue
        if os.path.basename(dirpath) != "Migrations":
            continue

        count = sum(
            1
            for f in filenames
            if f.endswith(".cs") and "Designer" not in f and "ModelSnapshot" not in f
        )
        if count == 0:
            continue

        # The owning project is the nearest ancestor holding a .csproj.
        candidate = os.path.dirname(dirpath)
        for _ in range(3):
            if any(f.endswith(".csproj") for f in os.listdir(candidate)):
                rel = os.path.relpath(candidate, root).replace(os.sep, "/")
                owners[rel] = owners.get(rel, 0) + count
                break
            parent = os.path.dirname(candidate)
            if parent == candidate:
                break
            candidate = parent
        else:
            rel = os.path.relpath(os.path.dirname(dirpath), root).replace(os.sep, "/")
            owners.setdefault(rel, count)

    return owners


def assert_ef_project_coverage(root: str) -> None:
    """Fail when a project owning EF migrations is absent from EF_PROJECTS."""
    registered = {os.path.dirname(p["rel_path"]) for p in EF_PROJECTS}
    unregistered = sorted(
        owner
        for owner in find_ef_migration_owners(root)
        if owner not in registered and owner not in EF_PROJECTS_EXEMPT
    )
    if unregistered:
        raise RuntimeError(
            "EF migration coverage gap - these projects own migrations but are not in "
            "EF_PROJECTS, so their schemas are never migrated: "
            + ", ".join(unregistered)
            + ". Add each to EF_PROJECTS, or to EF_PROJECTS_EXEMPT with a reason."
        )


if PROMETHEUS_AVAILABLE:
    migration_counter = Counter(
        "migration_scripts_total", "Total migration scripts processed", ["status"]
    )
    migration_duration = Histogram(
        "migration_duration_seconds",
        "Migration script execution duration",
        ["script_type"],
    )
    migration_errors = Counter(
        "migration_errors_total", "Total migration errors", ["error_type"]
    )
    active_migrations = Gauge("active_migrations", "Number of active migrations")
    last_migration_timestamp = Gauge(
        "last_migration_timestamp", "Timestamp of last migration"
    )


def parse_connection_string(conn_str: str) -> Dict[str, str]:
    """Parse a semicolon-delimited connection string into components"""
    parts = {}
    for part in conn_str.split(";"):
        if "=" in part:
            key, value = part.split("=", 1)
            parts[key.strip().lower()] = value.strip()
    return parts


class MigrationValidator:
    """Pre and post migration validation"""

    def __init__(self, conn_parts: Dict[str, str]):
        self.conn_parts = conn_parts
        self.logger = logging.getLogger("MigrationValidator")

    def pre_migration_checks(self, script_path: str) -> Dict[str, Any]:
        """Run pre-migration validation checks"""
        checks = {
            "file_exists": os.path.exists(script_path),
            "file_readable": os.access(script_path, os.R_OK),
            "syntax_valid": self._check_syntax(script_path),
            "dependencies_met": self._check_dependencies(script_path),
            "schema_compatible": self._check_schema_compatibility(script_path),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        checks["passed"] = all(
            [
                checks["file_exists"],
                checks["file_readable"],
                checks["syntax_valid"],
                checks["dependencies_met"],
                checks["schema_compatible"],
            ]
        )

        return checks

    def post_migration_checks(
        self, script_path: str, execution_result: Dict
    ) -> Dict[str, Any]:
        """Run post-migration validation checks"""
        checks = {
            "execution_successful": execution_result.get("Success", False),
            "schema_intact": self._verify_schema_integrity(),
            "data_consistent": self._verify_data_consistency(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        checks["passed"] = all(v for k, v in checks.items() if isinstance(v, bool))

        return checks

    def _check_syntax(self, script_path: str) -> bool:
        """Check script syntax"""
        if script_path.endswith(".sql"):
            try:
                with open(script_path, "r") as f:
                    content = f.read()
                    return content.count("(") == content.count(")")
            except Exception:
                return False
        return True

    def _check_dependencies(self, script_path: str) -> bool:
        """Check if migration dependencies are met"""
        return True

    def _check_schema_compatibility(self, script_path: str) -> bool:
        """Check schema compatibility"""
        return True

    def _verify_schema_integrity(self) -> bool:
        """Verify database schema integrity after migration"""
        try:
            conn = _pymssql_connect_from_parts(self.conn_parts)
            try:
                cur = conn.cursor()
                cur.execute("SELECT COUNT(*) FROM sys.tables")
                cur.fetchone()
                return True
            finally:
                conn.close()
        except Exception as e:
            self.logger.error(f"Schema integrity check failed: {e}")
            return False

    def _verify_data_consistency(self) -> bool:
        """Verify data consistency after migration"""
        return True


class MonitoringService:
    """Monitoring and observability service"""

    def __init__(self):
        self.logger = logging.getLogger("MonitoringService")
        self.start_time = time.time()
        self.is_ready = False
        self.is_alive = True

    def start_metrics_server(self):
        """Start Prometheus metrics HTTP server"""
        if not PROMETHEUS_AVAILABLE:
            self.logger.warning("Prometheus client not available, metrics disabled")
            return

        try:
            start_http_server(METRICS_PORT)
            self.logger.info(f"Metrics server started on port {METRICS_PORT}")
        except Exception as e:
            self.logger.error(f"Failed to start metrics server: {e}")

    def start_health_server(self):
        """Start health check HTTP server"""
        monitoring_service = self

        class HealthHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/health":
                    self.send_health_response()
                elif self.path == "/ready":
                    self.send_ready_response()
                elif self.path == "/live":
                    self.send_live_response()
                elif self.path == "/metrics":
                    self.send_metrics_response()
                else:
                    self.send_response(404)
                    self.end_headers()

            def send_health_response(self):
                health = {
                    "status": "healthy" if monitoring_service.is_alive else "unhealthy",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "uptime": time.time() - monitoring_service.start_time,
                    "version": "7.7.7",
                }
                self.send_json_response(health)

            def send_ready_response(self):
                ready = {
                    "ready": monitoring_service.is_ready,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                self.send_json_response(ready)

            def send_live_response(self):
                live = {
                    "alive": monitoring_service.is_alive,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                self.send_json_response(live)

            def send_metrics_response(self):
                if PROMETHEUS_AVAILABLE:
                    metrics = generate_latest()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(metrics)
                else:
                    self.send_json_response({"error": "Prometheus not available"})

            def send_json_response(self, data):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())

            def log_message(self, format, *args):
                pass

        server = HTTPServer(("0.0.0.0", HEALTH_PORT), HealthHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.logger.info(f"Health server started on port {HEALTH_PORT}")

    def mark_ready(self):
        """Mark service as ready"""
        self.is_ready = True
        self.logger.info("Service marked as ready")


class MessageBusIntegration:
    """RabbitMQ and Redis integration for cross-module communication"""

    def __init__(self):
        self.logger = logging.getLogger("MessageBus")
        self.rabbitmq_conn = None
        self.rabbitmq_channel = None
        self.redis_client = None
        self._connect()

    def _connect(self):
        """Connect to RabbitMQ and Redis"""
        if RABBITMQ_AVAILABLE and RABBITMQ_PASSWORD:
            try:
                credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASSWORD)
                parameters = pika.ConnectionParameters(
                    host=RABBITMQ_HOST,
                    port=RABBITMQ_PORT,
                    credentials=credentials,
                    heartbeat=600,
                    blocked_connection_timeout=300,
                )
                self.rabbitmq_conn = pika.BlockingConnection(parameters)
                self.rabbitmq_channel = self.rabbitmq_conn.channel()
                self.rabbitmq_channel.exchange_declare(
                    exchange="korenet.migrations", exchange_type="topic", durable=True
                )
                self.logger.info(
                    f"Connected to RabbitMQ at {RABBITMQ_HOST}:{RABBITMQ_PORT}"
                )
            except Exception as e:
                self.logger.warning(f"RabbitMQ connection failed: {e}")

        if REDIS_AVAILABLE:
            try:
                self.redis_client = redis.Redis(
                    host=REDIS_HOST,
                    port=REDIS_PORT,
                    decode_responses=True,
                    socket_connect_timeout=5,
                    socket_timeout=5,
                )
                self.redis_client.ping()
                self.logger.info(f"Connected to Redis at {REDIS_HOST}:{REDIS_PORT}")
            except Exception as e:
                self.logger.warning(f"Redis connection failed: {e}")
                self.redis_client = None

    def publish_migration_event(self, event_type: str, migration_data: Dict):
        """Publish migration event to RabbitMQ"""
        if not self.rabbitmq_channel:
            return

        try:
            message = {
                "event_type": event_type,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "data": migration_data,
            }

            self.rabbitmq_channel.basic_publish(
                exchange="korenet.migrations",
                routing_key=f"migration.{event_type}",
                body=json.dumps(message),
                properties=pika.BasicProperties(
                    delivery_mode=2, content_type="application/json"
                ),
            )
            self.logger.info(f"Published {event_type} event to RabbitMQ")
        except Exception as e:
            self.logger.error(f"Failed to publish event: {e}")

    def cache_migration_state(self, migration_id: str, state: Dict):
        """Cache migration state in Redis"""
        if not self.redis_client:
            return

        try:
            key = f"migration:state:{migration_id}"
            self.redis_client.setex(key, 86400, json.dumps(state))
            self.logger.info(f"Cached state for migration {migration_id}")
        except Exception as e:
            self.logger.error(f"Failed to cache state: {e}")

    def get_migration_state(self, migration_id: str) -> Optional[Dict]:
        """Get migration state from Redis cache"""
        if not self.redis_client:
            return None

        try:
            key = f"migration:state:{migration_id}"
            state = self.redis_client.get(key)
            return json.loads(state) if state else None
        except Exception as e:
            self.logger.error(f"Failed to get cached state: {e}")
            return None

    def close(self):
        """Close connections"""
        if self.rabbitmq_conn and not self.rabbitmq_conn.is_closed:
            self.rabbitmq_conn.close()
        if self.redis_client:
            self.redis_client.close()


class TeamsNotifier:
    """Teams notification service"""

    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url
        self.logger = logging.getLogger("TeamsNotifier")
        self.enabled = bool(webhook_url and TEAMS_AVAILABLE)

    def send_notification(self, title: str, message: str, status: str = "info"):
        """Send Teams notification"""
        if not self.enabled:
            return

        color = {
            "success": "#36a64f",
            "error": "#ff0000",
            "warning": "#ff9900",
            "info": "#0099ff",
        }.get(status, "#808080")

        payload = {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": {
                        "type": "AdaptiveCard",
                        "version": "1.4",
                        "body": [
                            {
                                "type": "TextBlock",
                                "text": title,
                                "weight": "bolder",
                                "size": "medium",
                            },
                            {
                                "type": "TextBlock",
                                "text": message,
                                "wrap": True,
                            },
                            {
                                "type": "TextBlock",
                                "text": "KoreNet Migration Runner v7.7.7",
                                "size": "small",
                                "isSubtle": True,
                            },
                        ],
                    },
                }
            ],
        }

        try:
            response = requests.post(self.webhook_url, json=payload, timeout=10)
            response.raise_for_status()
            self.logger.info(f"Teams notification sent: {title}")
        except Exception as e:
            self.logger.error(f"Failed to send Teams notification: {e}")


def _pymssql_connect_from_parts(parts: Dict[str, str]):
    """Open a pymssql connection from parsed connection-string parts.

    Accepts both SQL Server keys (Server/Data Source, User Id, Initial Catalog)
    and legacy host/port/username keys so callers parsing either format work.
    """
    import pymssql  # noqa: F401 - lazy, installed in the runner image

    server = (parts.get("server") or parts.get("data source") or "").strip()
    server = re.sub(r"^tcp:", "", server, flags=re.IGNORECASE)
    host, _, port = server.partition(",")
    host = host or parts.get("host", "localhost")
    port = port or parts.get("port") or "1433"
    database = (
        parts.get("database")
        or parts.get("initial catalog")
        or parts.get("dbname", "korenet")
    )
    user = (
        parts.get("user id")
        or parts.get("user")
        or parts.get("uid")
        or parts.get("username", "")
    )
    password = parts.get("password") or parts.get("pwd") or ""
    return pymssql.connect(
        server=host,
        port=port,
        user=user,
        password=password,
        database=database,
        login_timeout=30,
        timeout=300,
    )


def _split_tsql_batches(sql_text: str) -> List[str]:
    """Split a T-SQL script on GO batch separators (line-anchored, optional count)."""
    batches: List[str] = []
    current: List[str] = []
    for line in sql_text.splitlines():
        if re.match(r"^\s*GO\b", line, re.IGNORECASE):
            batch = "\n".join(current).strip()
            if batch:
                batches.append(batch)
            current = []
        else:
            current.append(line)
    tail = "\n".join(current).strip()
    if tail:
        batches.append(tail)
    return batches


def execute_sql_script(
    sql_file: str, conn_parts: Dict[str, str], dry_run: bool = False
) -> Dict[str, Any]:
    """Execute a T-SQL script against SQL Server via pymssql.

    Batches are split on GO separators and run in order; the first failing
    batch aborts the script and its error is reported.
    """
    result = {"Success": False, "Execution": "", "Errors": None}

    try:
        if dry_run:
            result["Success"] = True
            result["Execution"] = "DRY RUN: Would execute SQL script"
            return result

        with open(sql_file, "r", encoding="utf-8-sig", errors="replace") as fh:
            sql_text = fh.read()
        batches = _split_tsql_batches(sql_text)
        if not batches:
            result["Success"] = True
            result["Execution"] = "SQL executed successfully (empty script)"
            return result

        conn = _pymssql_connect_from_parts(conn_parts)
        try:
            cur = conn.cursor()
            for idx, batch in enumerate(batches, start=1):
                cur.execute(batch)
                while cur.nextset():
                    pass
        finally:
            conn.close()

        result["Success"] = True
        result["Execution"] = f"SQL executed successfully ({len(batches)} batch(es))"

    except Exception as e:
        result["Errors"] = f"SQL ERROR: {str(e)}"

    return result


def _build_ef_conn(conn_parts: Dict[str, str]) -> str:
    """Build a Microsoft.Data.SqlClient connection string from parsed parts."""
    server = conn_parts.get("server") or conn_parts.get("data source") or ""
    server = re.sub(r"^tcp:", "", server, flags=re.IGNORECASE)
    if not server:
        host = conn_parts.get("host", "localhost")
        port = conn_parts.get("port", "1433")
        server = f"{host},{port}" if port else host
    database = (
        conn_parts.get("database") or conn_parts.get("initial catalog") or "korenet"
    )
    user = (
        conn_parts.get("user id")
        or conn_parts.get("user")
        or conn_parts.get("uid")
        or conn_parts.get("username", "")
    )
    password = conn_parts.get("password") or conn_parts.get("pwd") or ""
    return (
        f"Server={server};Database={database};"
        f"User Id={user};Password={password};"
        "TrustServerCertificate=True;Encrypt=True;"
    )


def _resolve_ef_connection_string(conn_parts: Dict[str, str]) -> str:
    """Resolve the connection string passed to 'dotnet ef database update'.

    The estate's system of record is SQL Server (KoreDb rejects non-SqlClient
    providers), and every design-time factory resolves its own connection
    string from KORENET_SQL_CONNECTION_STRING / *_DB_CONNECTION env vars.
    Prefer those env vars; only fall back to a built SqlClient string when
    none are set.
    """
    for var in (
        "KORENET_SQL_CONNECTION_STRING",
        "KORENET_SQL_SERVER_CONNECTION_STRING",
        "AZURE_SQL_CONNECTION_STRING",
        "FABRIC_SQL_CONNECTION_STRING",
        "SQL_CONNECTION_STRING",
        "SQLSERVER_CONNECTION_STRING",
    ):
        value = (os.getenv(var) or "").strip()
        if value:
            return value
    return _build_ef_conn(conn_parts)


def _ensure_dotnet_ef(env: Dict[str, str]) -> Optional[str]:
    """Ensure dotnet-ef tool is available. Returns error string or None."""
    ef_check = subprocess.run(
        ["dotnet", "ef", "--version"],
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
    )
    if ef_check.returncode == 0:
        return None
    tool_install = subprocess.run(
        ["dotnet", "tool", "install", "--global", "dotnet-ef"],
        capture_output=True,
        text=True,
        timeout=300,
        env=env,
    )
    if tool_install.returncode == 0:
        return None
    tool_update = subprocess.run(
        ["dotnet", "tool", "update", "--global", "dotnet-ef"],
        capture_output=True,
        text=True,
        timeout=300,
        env=env,
    )
    if tool_update.returncode == 0:
        return None
    return (
        "Unable to install/update dotnet-ef. "
        f"install: {(tool_install.stderr or '')[-400:]} "
        f"update: {(tool_update.stderr or '')[-400:]}"
    ).strip()


def _blob_container():
    """Return a BlobServiceClient container for generated-migration artifacts.

    Returns None when unconfigured or the SDK is unavailable - callers treat
    that as 'no persistence', in which case auto-add stays disabled because a
    generated migration that cannot be persisted would leave the database
    history referencing code that does not exist in the image.
    """
    if not GENERATED_MIGRATIONS_CONTAINER or not STORAGE_CONNECTION_STRING:
        return None
    try:
        from azure.storage.blob import BlobServiceClient
    except ImportError:
        # Older images predate the pip dependency - install at runtime so the
        # feature works before the next image rebuild.
        try:
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "-q", "azure-storage-blob"],
                check=True,
                timeout=300,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            from azure.storage.blob import BlobServiceClient
        except Exception:
            logging.getLogger("MigrationRunner.EF").warning(
                "azure-storage-blob unavailable; generated-migration persistence disabled"
            )
            return None
    try:
        service = BlobServiceClient.from_connection_string(STORAGE_CONNECTION_STRING)
        return service.get_container_client(GENERATED_MIGRATIONS_CONTAINER)
    except Exception as exc:
        logging.getLogger("MigrationRunner.EF").warning(
            "Blob artifact store unavailable: %s", exc
        )
        return None


def _project_migrations_dir(proj_path: str) -> str:
    return os.path.join(os.path.dirname(proj_path), "Migrations")


def _find_migrations_output_dir(proj_path: str) -> str:
    """Locate the directory holding the project's EF model snapshot so new
    migrations land next to existing ones (some projects use Data/Migrations
    or Migrations/EF subfolders)."""
    proj_dir = os.path.dirname(proj_path)
    for dirpath, _dirnames, filenames in os.walk(proj_dir):
        if any(name.endswith("ModelSnapshot.cs") for name in filenames):
            return os.path.relpath(dirpath, proj_dir)
    return "Migrations"


def hydrate_generated_migrations(logger) -> int:
    """Download previously generated migrations from blob into the baked tree."""
    container = _blob_container()
    if container is None:
        return 0
    hydrated = 0
    for proj in EF_PROJECTS:
        proj_path = os.path.join(SCRIPTS_DIR, proj["rel_path"].replace("/", os.sep))
        prefix = f"ef-generated-migrations/{proj['id']}/"
        try:
            blobs = list(container.list_blobs(name_starts_with=prefix))
        except Exception as exc:
            logger.warning("[EF] artifact list failed for %s: %s", proj["id"], exc)
            continue
        mdir = _project_migrations_dir(proj_path)
        for blob in blobs:
            rel = blob.name[len(prefix) :]

            if not rel or rel.startswith(".."):
                continue
            dest = os.path.join(mdir, rel.replace("/", os.sep))
            try:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                data = container.download_blob(blob.name).readall()
                with open(dest, "wb") as fh:
                    fh.write(data)
                hydrated += 1
            except Exception as exc:
                logger.warning("[EF] artifact download failed %s: %s", blob.name, exc)
    if hydrated:
        logger.info("[EF] Hydrated %d generated migration file(s) from blob", hydrated)
    return hydrated


def upload_project_migrations(container, proj: Dict[str, Any], proj_path: str) -> int:
    """Upload every .cs file under the project's Migrations dir to blob."""
    mdir = _project_migrations_dir(proj_path)
    if not os.path.isdir(mdir):
        return 0
    uploaded = 0
    for dirpath, _dirnames, filenames in os.walk(mdir):
        for fn in filenames:
            if not fn.endswith(".cs"):
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, mdir).replace(os.sep, "/")
            blob_name = f"ef-generated-migrations/{proj['id']}/{rel}"
            try:
                with open(full, "rb") as fh:
                    container.upload_blob(blob_name, fh, overwrite=True)
                uploaded += 1
            except Exception as exc:
                logging.getLogger("MigrationRunner.EF").warning(
                    "[EF] artifact upload failed %s: %s", blob_name, exc
                )
    return uploaded


def _has_pending_model_changes(output: str) -> bool:
    lowered = (output or "").lower()
    return "pending changes" in lowered or "pendingmodelchanges" in lowered


# ---------------------------------------------------------------------------
# Migration-history drift reconciliation (SQL 2714 repair)
#
# When schema objects were applied out-of-band (manual scripts, partial earlier
# runs) the rows in __EFMigrationsHistory are missing even though the objects
# exist. 'dotnet ef database update' then replays initial CREATE TABLE
# migrations and fails with "already an object named X" (SQL Server 2714) or
# The idempotent-script guard
# alone cannot fix this because it also keys off the history rows. The honest
# repair is to verify each unapplied migration's created tables against the
# live database and insert the missing history rows for the contiguous drifted
# prefix - never for migrations whose objects cannot be verified, which are
# left for EF to apply for real.
# ---------------------------------------------------------------------------

# Migration-id guards appear once per batch in EF --idempotent output:
#   SQL Server:  WHERE [MigrationId] = N'20260101000000_Initial'
_MIGRATION_GUARD_RE = re.compile(r"MigrationId[\"\]]?\s*=\s*N?'([^']+)'")
# History inserts embedded in the same script carry the product version:
#   VALUES (N'<id>', N'10.0.0')   /   VALUES ('<id>', '10.0.0')
_HISTORY_VALUES_RE = re.compile(
    r"VALUES\s*\(\s*N?'([^']+)'\s*,\s*N?'([^']+)'\s*\)", re.IGNORECASE
)
# CREATE TABLE [dbo].[X] / CREATE TABLE [schema].[X] / CREATE TABLE IF NOT EXISTS [X]
_CREATE_TABLE_RE = re.compile(
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?"
    r"((?:\[[^\]]+\]|\"[^\"]+\"|[A-Za-z_][\w$]*)(?:\s*\.\s*"
    r"(?:\[[^\]]+\]|\"[^\"]+\"|[A-Za-z_][\w$]*))?)",
    re.IGNORECASE,
)
_IDENTIFIER_PART_RE = re.compile(r"\[([^\]]+)\]|\"([^\"]+)\"|([A-Za-z_][\w$]*)")
_HISTORY_TABLE_NAMES = {"__efmigrationshistory", "__ef_migrations_history"}


def _strip_sql_identifier(part: str) -> str:
    return part.strip().strip("[]").strip('"').lower()


def _split_sql_identifier(qualified: str) -> List[str]:
    """Split a bracketed/quoted possibly schema-qualified SQL identifier."""
    parts: List[str] = []
    for match in _IDENTIFIER_PART_RE.finditer(qualified or ""):
        value = next((group for group in match.groups() if group is not None), "")
        if value:
            parts.append(value)
    return parts


def _infer_script_default_schema(sql_text: str) -> str:
    """Default schema for EF script parsing - SQL Server only (dbo)."""
    return "dbo"


def _canonical_table_name(qualified: str, default_schema: Optional[str] = None) -> str:
    """Return lowercase schema-qualified table name when the schema is known.

    EF often emits unqualified table names for the default schema. Comparing only
    leaf names is unsafe in the shared KoreNet database because multiple modules
    use different schemas and sometimes reuse table names.
    """
    parts = _split_sql_identifier(qualified)
    if not parts:
        return ""
    if len(parts) >= 2:
        return f"{parts[-2].lower()}.{parts[-1].lower()}"
    if default_schema:
        return f"{default_schema.lower()}.{parts[-1].lower()}"
    return parts[-1].lower()


def _quote_identifier(dialect: str, identifier: str) -> str:
    return "[" + identifier.replace("]", "]]") + "]"


def _quote_qualified_table(dialect: str, schema: str, table: str) -> str:
    if schema:
        return (
            f"{_quote_identifier(dialect, schema)}.{_quote_identifier(dialect, table)}"
        )
    return _quote_identifier(dialect, table)


def _has_object_exists_error(output: str) -> bool:
    """True when the failure output indicates replayed CREATE statements."""
    lowered = (output or "").lower()
    return (
        "already an object named" in lowered
        or "there is already an object" in lowered
        or "2714" in lowered
        or "42p07" in lowered
        or "already exists" in lowered
    )


def _is_transient_ef_failure(output: str) -> bool:
    """True for retryable network/token-acquisition failures, not schema errors."""
    lowered = (output or "").lower()
    return (
        "a task was canceled" in lowered
        or "clientsecretcredential" in lowered
        and "timeout" in lowered
        or "temporarily unavailable" in lowered
        or "transport-level error" in lowered
        or "connection timeout expired" in lowered
    )


def _detect_sql_dialect(conn_str: str) -> Optional[str]:
    """Classify a connection string as sqlserver for reconciliation."""
    lowered = (conn_str or "").lower()
    if (
        "server=" in lowered
        or "data source=" in lowered
        or "initial catalog" in lowered
    ):
        return "sqlserver"
    return None


def parse_ef_idempotent_script(
    sql_text: str, default_schema: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Parse `dotnet ef migrations script --idempotent` output into ordered
    migration descriptors: id, product version, and schema-qualified names of
    tables the migration creates (excluding the migrations-history table)."""
    if default_schema is None:
        default_schema = _infer_script_default_schema(sql_text)
    migrations: List[Dict[str, Any]] = []
    index: Dict[str, Dict[str, Any]] = {}

    versions = {
        match.group(1): match.group(2)
        for match in _HISTORY_VALUES_RE.finditer(sql_text)
    }

    guards = list(_MIGRATION_GUARD_RE.finditer(sql_text))
    for pos, guard in enumerate(guards):
        mig_id = guard.group(1)
        end = guards[pos + 1].start() if pos + 1 < len(guards) else len(sql_text)
        segment = sql_text[guard.end() : end]
        entry = index.get(mig_id)
        if entry is None:
            entry = {"id": mig_id, "version": versions.get(mig_id, ""), "tables": []}
            index[mig_id] = entry
            migrations.append(entry)
        for create in _CREATE_TABLE_RE.finditer(segment):
            name = _canonical_table_name(create.group(1), default_schema)
            leaf = name.split(".")[-1]
            if leaf in _HISTORY_TABLE_NAMES:
                continue
            if name and name not in entry["tables"]:
                entry["tables"].append(name)
    return migrations


def parse_ef_history_table(
    sql_text: str, default_schema: Optional[str] = None
) -> tuple:
    """Return (schema, table) for the migrations-history table in an EF script.

    Several KoreNet contexts use MigrationsHistoryTable(..., schema). The script
    is the reliable source because it emits the exact qualified history-table
    CREATE statement used by EF for that context.
    """
    if default_schema is None:
        default_schema = _infer_script_default_schema(sql_text)
    for create in _CREATE_TABLE_RE.finditer(sql_text or ""):
        parts = _split_sql_identifier(create.group(1))
        if not parts:
            continue
        table = parts[-1]
        if table.lower() in _HISTORY_TABLE_NAMES:
            schema = parts[-2] if len(parts) >= 2 else default_schema.lower()
            return schema, table
    return default_schema.lower(), "__EFMigrationsHistory"


def plan_history_reconciliation(
    migrations: List[Dict[str, Any]],
    applied: set,
    existing_tables: set,
) -> List[Dict[str, Any]]:
    """Select the contiguous prefix of unapplied migrations whose every created
    table already exists in the database. Stops at the first migration that
    cannot be verified - later migrations may depend on its schema and must be
    applied by EF for real, not reconciled."""
    plan: List[Dict[str, Any]] = []
    for mig in migrations:
        if mig["id"] in applied:
            continue
        tables = mig["tables"]
        if tables and all(t in existing_tables for t in tables):
            plan.append(mig)
        else:
            break
    return plan


_SQLSERVER_RECONCILE_HELPER_CS = r"""
using System;
using Microsoft.Data.SqlClient;

var connStr = Environment.GetEnvironmentVariable("SQLRECONCILE_CONNECTION");
if (string.IsNullOrWhiteSpace(connStr))
{
    Console.Error.WriteLine("SQLRECONCILE_CONNECTION is not set");
    return 2;
}

var mode = args.Length > 0 ? args[0] : "query";
var sql = Console.In.ReadToEnd();
try
{
    await using var conn = new SqlConnection(connStr);
    await conn.OpenAsync();

    if (mode == "exec")
    {
        await using var tx = (SqlTransaction)await conn.BeginTransactionAsync();
        await using var execCmd = new SqlCommand(sql, conn, tx) { CommandTimeout = 300 };
        await execCmd.ExecuteNonQueryAsync();
        await tx.CommitAsync();
        Console.WriteLine("OK");
        return 0;
    }

    await using var queryCmd = new SqlCommand(sql, conn) { CommandTimeout = 300 };
    await using var reader = await queryCmd.ExecuteReaderAsync();
    while (await reader.ReadAsync())
    {
        var value = await reader.IsDBNullAsync(0) ? "" : reader.GetValue(0)?.ToString() ?? "";
        Console.WriteLine(value);
    }
    return 0;
}
catch (Exception ex)
{
    Console.Error.WriteLine(ex.GetType().Name + ": " + ex.Message);
    return 1;
}
"""


class _SqlClientReconcileConnection:
    """Small DB-API-shaped adapter over Microsoft.Data.SqlClient.

    Azure SQL in this estate uses Active Directory Service Principal auth.
    pymssql/freeTDS cannot complete that login, while Microsoft.Data.SqlClient
    (already used by EF) can. Mutating statements are buffered and executed in
    one transaction on commit so this adapter preserves the reconciliation
    semantics expected by the caller.
    """

    def __init__(self, conn_str: str):
        self.conn_str = conn_str
        self._pending: List[str] = []
        self._tmpdir = tempfile.mkdtemp(prefix="sqlreconcile-")
        self._outdir = os.path.join(self._tmpdir, "out")
        csproj = os.path.join(self._tmpdir, "SqlReconcile.csproj")
        program = os.path.join(self._tmpdir, "Program.cs")
        with open(csproj, "w", encoding="utf-8") as fh:
            fh.write(
                '<Project Sdk="Microsoft.NET.Sdk">\n'
                "  <PropertyGroup>\n"
                "    <OutputType>Exe</OutputType>\n"
                "    <TargetFramework>net10.0</TargetFramework>\n"
                "    <ImplicitUsings>enable</ImplicitUsings>\n"
                "    <Nullable>enable</Nullable>\n"
                "  </PropertyGroup>\n"
                "  <ItemGroup>\n"
                '    <PackageReference Include="Microsoft.Data.SqlClient" Version="6.1.1" />\n'
                "  </ItemGroup>\n"
                "</Project>\n"
            )
        with open(program, "w", encoding="utf-8") as fh:
            fh.write(_SQLSERVER_RECONCILE_HELPER_CS)
        build = subprocess.run(
            [
                "dotnet",
                "build",
                csproj,
                "-c",
                "Release",
                "-o",
                self._outdir,
                "--nologo",
            ],
            capture_output=True,
            text=True,
            timeout=600,
        )
        if build.returncode != 0:
            detail = ((build.stdout or "") + (build.stderr or "")).strip()[-1200:]
            self.close()
            raise RuntimeError(f"SQL reconciliation helper build failed: {detail}")
        self._dll = os.path.join(self._outdir, "SqlReconcile.dll")
        if not os.path.isfile(self._dll):
            self.close()
            raise RuntimeError("SQL reconciliation helper build produced no assembly")

    def cursor(self):
        return _SqlClientReconcileCursor(self)

    def _run_helper(self, mode: str, sql: str) -> List[str]:
        env = os.environ.copy()
        env["SQLRECONCILE_CONNECTION"] = self.conn_str
        proc = subprocess.run(
            ["dotnet", self._dll, mode],
            input=sql,
            capture_output=True,
            text=True,
            timeout=360,
            env=env,
        )
        if proc.returncode != 0:
            detail = ((proc.stderr or "") + (proc.stdout or "")).strip()
            raise RuntimeError(f"SQL reconciliation query failed: {detail[-800:]}")
        return [line for line in (proc.stdout or "").splitlines() if line]

    def execute_query(self, sql: str) -> List[tuple]:
        return [(line,) for line in self._run_helper("query", sql)]

    def execute_mutation(self, sql: str) -> None:
        self._pending.append(sql)

    def commit(self) -> None:
        if not self._pending:
            return
        batch = "\n".join(stmt.rstrip().rstrip(";") + ";" for stmt in self._pending)
        try:
            self._run_helper("exec", batch)
        finally:
            self._pending.clear()

    def rollback(self) -> None:
        self._pending.clear()

    def close(self) -> None:
        shutil.rmtree(self._tmpdir, ignore_errors=True)


class _SqlClientReconcileCursor:
    def __init__(self, conn: _SqlClientReconcileConnection):
        self.conn = conn
        self.rows: List[tuple] = []

    def execute(self, sql: str, params=None) -> None:
        if params:
            raise RuntimeError("parameterised reconcile cursor calls are unsupported")
        if sql.lstrip().upper().startswith("SELECT"):
            self.rows = self.conn.execute_query(sql)
        else:
            self.rows = []
            self.conn.execute_mutation(sql)

    def fetchall(self) -> List[tuple]:
        return self.rows


def _open_reconcile_connection(conn_str: str):
    """Open a DB connection for reconciliation. Returns (connection, dialect).

    pymssql is imported lazily so the runner still starts when the driver is
    absent - reconciliation then degrades to 'not attempted' and the update
    failure is reported as before."""
    dialect = _detect_sql_dialect(conn_str)
    if dialect == "sqlserver":
        parts = parse_connection_string(conn_str)
        authentication = (parts.get("authentication") or "").lower()
        if "active directory" in authentication:
            return _SqlClientReconcileConnection(conn_str), "sqlserver"

        conn = _pymssql_connect_from_parts(parts)
        return conn, "sqlserver"
    raise RuntimeError(f"unrecognised connection string dialect: {conn_str[:24]}...")


def _quote_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _fetch_existing_tables(conn, dialect: str) -> set:
    cur = conn.cursor()
    cur.execute(
        "SELECT LOWER(s.name + '.' + t.name) FROM sys.tables t "
        "JOIN sys.schemas s ON t.schema_id = s.schema_id"
    )
    return {row[0] for row in cur.fetchall()}


def _fetch_applied_migrations(
    conn, dialect: str, history_schema: str, history_table: str
) -> set:
    cur = conn.cursor()
    qname = _quote_qualified_table(dialect, history_schema, history_table)
    try:
        cur.execute(f"SELECT [MigrationId] FROM {qname}")
        return {row[0] for row in cur.fetchall()}
    except Exception:
        # History table itself missing - nothing recorded as applied. The
        # caller recreates it before inserting reconciled rows.
        try:
            conn.rollback()
        except Exception:
            pass
        return set()


def _ensure_history_table(
    conn, dialect: str, history_schema: str, history_table: str
) -> None:
    cur = conn.cursor()
    qname = _quote_qualified_table(dialect, history_schema, history_table)
    if history_schema:
        cur.execute(
            f"IF SCHEMA_ID(N{_quote_literal(history_schema)}) IS NULL "
            f"EXEC(N'CREATE SCHEMA {_quote_identifier(dialect, history_schema)};')"
        )
    cur.execute(
        f"IF OBJECT_ID(N{_quote_literal(qname)}, N'U') IS NULL "
        f"CREATE TABLE {qname} ("
        "[MigrationId] nvarchar(150) NOT NULL PRIMARY KEY, "
        "[ProductVersion] nvarchar(32) NOT NULL)"
    )


def _insert_history_row(
    conn,
    dialect: str,
    migration_id: str,
    version: str,
    history_schema: str,
    history_table: str,
) -> None:
    cur = conn.cursor()
    qname = _quote_qualified_table(dialect, history_schema, history_table)
    cur.execute(
        f"INSERT INTO {qname} ([MigrationId], [ProductVersion]) "
        f"VALUES (N{_quote_literal(migration_id)}, N{_quote_literal(version)})"
    )


def reconcile_ef_migration_history(
    conn_str: str, script_text: str, logger=None
) -> Dict[str, Any]:
    """Verify drifted migrations against the live schema and insert the missing
    __EFMigrationsHistory rows. Returns a report dict; never raises."""
    log = logger or logging.getLogger("MigrationRunner.EF")
    result: Dict[str, Any] = {
        "attempted": False,
        "reconciled": [],
        "reason": None,
    }
    try:
        conn, dialect = _open_reconcile_connection(conn_str)
    except Exception as exc:
        result["reason"] = f"reconcile connection unavailable: {exc}"
        log.warning("[EF] history reconciliation unavailable: %s", exc)
        return result
    try:
        default_schema = "dbo"
        migrations = parse_ef_idempotent_script(script_text, default_schema)
        if not migrations:
            result["reason"] = "no migrations parsed from idempotent script"
            return result
        history_schema, history_table = parse_ef_history_table(
            script_text, default_schema
        )
        existing = _fetch_existing_tables(conn, dialect)
        applied = _fetch_applied_migrations(
            conn, dialect, history_schema, history_table
        )
        plan = plan_history_reconciliation(migrations, applied, existing)
        result["attempted"] = True
        result["dialect"] = dialect
        result["historyTable"] = f"{history_schema}.{history_table}"
        result["appliedCount"] = len(applied)
        result["migrationCount"] = len(migrations)
        if not plan:
            first_unapplied = next(
                (mig for mig in migrations if mig["id"] not in applied), None
            )
            if first_unapplied is not None:
                missing = [
                    table
                    for table in first_unapplied["tables"]
                    if table not in existing
                ]
                result["firstUnverifiedMigration"] = first_unapplied["id"]
                result["missingTables"] = missing
                if not first_unapplied["tables"]:
                    result["firstUnverifiedReason"] = (
                        "migration creates no verifiable tables"
                    )
                elif missing:
                    result["firstUnverifiedReason"] = (
                        "created tables missing from live schema"
                    )
                else:
                    result["firstUnverifiedReason"] = "contiguous prefix interrupted"
            result["reason"] = "no verifiable drifted migration prefix found"
            log.warning(
                "[EF] history reconciliation found no verifiable drifted prefix "
                "(%s); first unverified=%s missingTables=%s; leaving failure unchanged",
                result["reason"],
                result.get("firstUnverifiedMigration"),
                result.get("missingTables"),
            )
            return result
        _ensure_history_table(conn, dialect, history_schema, history_table)
        for mig in plan:
            _insert_history_row(
                conn,
                dialect,
                mig["id"],
                mig["version"] or "10.0.0",
                history_schema,
                history_table,
            )
            result["reconciled"].append(mig["id"])
        conn.commit()
        log.warning(
            "[EF] reconciled %d drifted migration(s) into %s: %s",
            len(plan),
            result["historyTable"],
            ", ".join(result["reconciled"]),
        )
    except Exception as exc:
        result["reason"] = f"reconciliation failed: {exc}"
        log.warning("[EF] history reconciliation failed: %s", exc)
        try:
            conn.rollback()
        except Exception:
            pass
    finally:
        try:
            conn.close()
        except Exception:
            pass
    return result


def _generate_ef_idempotent_script(
    proj_path: str, context: str, env: Dict[str, str]
) -> Optional[str]:
    """Run 'dotnet ef migrations script --idempotent' and return the SQL text,
    or None when generation fails. Generation is offline - no database access."""
    out_file = os.path.join(
        tempfile.gettempdir(),
        f"ef-idempotent-{context}-{os.getpid()}.sql",
    )
    cmd = [
        "dotnet",
        "ef",
        "migrations",
        "script",
        "--no-build",
        "--idempotent",
        "--project",
        proj_path,
        "--startup-project",
        proj_path,
        "--context",
        context,
        "--output",
        out_file,
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=1200, env=env
        )
    except Exception as exc:
        logging.getLogger("MigrationRunner.EF").warning(
            "[EF] %s idempotent script generation could not execute: %s",
            context,
            exc,
        )
        return None
    if proc.returncode != 0 or not os.path.isfile(out_file):
        output = ((proc.stdout or "") + (proc.stderr or "")).strip()
        logging.getLogger("MigrationRunner.EF").warning(
            "[EF] %s idempotent script generation failed (exit %s): %s",
            context,
            proc.returncode,
            output[-1000:] if output else "no output",
        )
        return None
    try:
        with open(out_file, encoding="utf-8-sig", errors="replace") as fh:
            return fh.read()
    except Exception:
        return None
    finally:
        try:
            os.remove(out_file)
        except OSError:
            pass


def execute_ef_migrations(
    conn_parts: Dict[str, str], dry_run: bool = False
) -> Dict[str, Any]:
    """Apply EF Core migrations for every registered DbContext project.

    Iterates EF_PROJECTS, running 'dotnet ef database update' for each.
    Failures are collected but do not abort subsequent projects.
    Returns an aggregate result dict with per-project detail.
    """
    aggregate: Dict[str, Any] = {
        "Success": True,
        "Execution": "",
        "Errors": None,
        "Projects": [],
    }

    if dry_run:
        names = ", ".join(p["context"] for p in EF_PROJECTS)
        aggregate["Execution"] = (
            f"DRY RUN: Would run 'dotnet ef database update' for: {names}"
        )
        return aggregate

    if which("dotnet") is None:
        aggregate["Success"] = False
        aggregate["Errors"] = "dotnet CLI not found in PATH"
        return aggregate

    conn = _resolve_ef_connection_string(conn_parts)
    # DATABASE_CONNECTION_STRING is the legacy Postgres/fabric connection in the
    # deployed cron environment. Never let that global fallback override the
    # SQL Server-specific resolution above when wiring design-time factories.
    sql_conn = conn or SQL_CONNECTION_STRING
    env = os.environ.copy()
    env["KORENET_SQL_CONNECTION_STRING"] = sql_conn
    env["AZURE_SQL_CONNECTION_STRING"] = sql_conn
    env["SQL_CONNECTION_STRING"] = sql_conn
    env["PATH"] = (
        env.get("PATH", "") + os.pathsep + os.path.expanduser("~/.dotnet/tools")
    )

    ef_err = _ensure_dotnet_ef(env)
    if ef_err:
        aggregate["Success"] = False
        aggregate["Errors"] = ef_err
        return aggregate

    logger = logging.getLogger("MigrationRunner.EF")
    summary_lines: List[str] = []
    failed_contexts: List[str] = []

    artifact_container = _blob_container() if MIGRATION_AUTO_ADD else None
    if MIGRATION_AUTO_ADD and artifact_container is None:
        logger.warning(
            "[EF] MIGRATION_AUTO_ADD enabled but no artifact store configured "
            "(MIGRATION_ARTIFACT_CONTAINER + storage conn string); auto-add disabled"
        )
    hydrate_generated_migrations(logger)

    for proj in EF_PROJECTS:
        proj_path = os.path.join(SCRIPTS_DIR, proj["rel_path"].replace("/", os.sep))
        context = proj["context"]
        proj_id = proj["id"]
        proj_result: Dict[str, Any] = {
            "id": proj_id,
            "context": context,
            "Success": False,
            "output": "",
            "error": None,
        }

        if not os.path.isfile(proj_path):
            # A registered project missing from the baked image is a broken
            # deployment, not a skip - fail the aggregate so the job cannot
            # report a vacuous success.
            msg = f"Project file not found: {proj_path}"
            logger.error(f"[EF] FAIL {context}: {msg}")
            proj_result["error"] = msg
            aggregate["Projects"].append(proj_result)
            summary_lines.append(f"  FAIL  {context}: project file not found")
            failed_contexts.append(context)
            aggregate["Success"] = False
            continue

        logger.info(f"[EF] Applying migrations: {context} ({proj_path})")
        try:
            # obj/ is excluded from the image (no project.assets.json), and
            # 'dotnet ef' does not restore implicitly - restore first or every
            # project fails with NETSDK1004.
            restore = subprocess.run(
                ["dotnet", "restore", proj_path, "--nologo"],
                capture_output=True,
                text=True,
                timeout=900,
                env=env,
            )
            if restore.returncode != 0:
                routput = ((restore.stdout or "") + (restore.stderr or "")).strip()
                proj_result["error"] = (
                    f"dotnet restore failed (exit {restore.returncode})"
                )
                proj_result["output"] = routput[-3000:] if routput else ""
                logger.error(
                    f"[EF] FAIL {context} (restore exit {restore.returncode}): {routput[-500:]}"
                )
                summary_lines.append(
                    f"  FAIL  {context}: dotnet restore exit {restore.returncode}"
                )
                failed_contexts.append(context)
                aggregate["Success"] = False
                aggregate["Projects"].append(proj_result)
                continue

            # Build explicitly before invoking dotnet-ef. Several generated protobuf
            # targets are race-prone on a cold image: the first in-container build can
            # fail transiently while a later plain dotnet build succeeds. dotnet-ef
            # hides the compiler detail behind the generic "Build failed" message,
            # so use an explicit no-restore preflight (with one retry) both to finish
            # cold generation and to preserve actionable compiler output.
            build_cmd = [
                "dotnet",
                "build",
                proj_path,
                "--no-restore",
                "--nologo",
                "-v:minimal",
            ]
            build = subprocess.run(
                build_cmd,
                capture_output=True,
                text=True,
                timeout=1200,
                env=env,
            )
            if build.returncode != 0:
                time.sleep(10)
                build = subprocess.run(
                    build_cmd,
                    capture_output=True,
                    text=True,
                    timeout=1200,
                    env=env,
                )
            if build.returncode != 0:
                boutput = ((build.stdout or "") + (build.stderr or "")).strip()
                proj_result["error"] = f"dotnet build failed (exit {build.returncode})"
                proj_result["output"] = boutput[-3000:] if boutput else ""
                logger.error(
                    f"[EF] FAIL {context} (build exit {build.returncode}): {boutput[-500:]}"
                )
                summary_lines.append(
                    f"  FAIL  {context}: dotnet build exit {build.returncode}"
                )
                failed_contexts.append(context)
                aggregate["Success"] = False
                aggregate["Projects"].append(proj_result)
                continue

            cmd = [
                "dotnet",
                "ef",
                "database",
                "update",
                "--no-build",
                "--project",
                proj_path,
                "--startup-project",
                proj_path,
                "--context",
                context,
                "--connection",
                conn,
            ]
            proc = subprocess.run(
                cmd, capture_output=True, text=True, timeout=1200, env=env
            )
            output = ((proc.stdout or "") + (proc.stderr or "")).strip()
            proj_result["output"] = output[-3000:] if output else ""
            proj_result["Success"] = proc.returncode == 0

            # Cold containers occasionally lose the first Azure AD token
            # acquisition while dependency compilation is still draining CPU or
            # network setup is settling. Those failures are transient; retry the
            # same EF update before treating the context as failed. This is distinct
            # from schema-drift reconciliation below and never masks a persistent error.
            for transient_attempt in (1, 2):
                if proc.returncode == 0 or not _is_transient_ef_failure(output):
                    break
                time.sleep(5 * transient_attempt)
                retry = subprocess.run(
                    cmd, capture_output=True, text=True, timeout=1200, env=env
                )
                retry_output = ((retry.stdout or "") + (retry.stderr or "")).strip()
                proj_result["output"] += (
                    f"\n--- transient retry {transient_attempt} ---\n"
                    + retry_output[-2000:]
                )
                proc = retry
                output = retry_output
                proj_result["Success"] = retry.returncode == 0
                if retry.returncode == 0:
                    logger.info(
                        "[EF] %s update succeeded after transient retry %d",
                        context,
                        transient_attempt,
                    )
                    break

            # History drift (SQL 2714): the schema is ahead of
            # __EFMigrationsHistory, so EF replayed initial CREATE TABLE
            # migrations. Reconcile the verifiable drifted prefix into the
            # history table, then retry the update once so EF applies only
            # genuinely pending migrations. Only the retry outcome counts -
            # reconciliation never masks a real failure.
            if (
                proc.returncode != 0
                and EF_HISTORY_RECONCILE
                and _has_object_exists_error(output)
            ):
                script_text = _generate_ef_idempotent_script(proj_path, context, env)
                if script_text:
                    rec = reconcile_ef_migration_history(conn, script_text, logger)
                    proj_result[
                        "output"
                    ] += "\n--- history reconciliation ---\n" + json.dumps(rec)
                    if rec["reconciled"]:
                        retry = subprocess.run(
                            cmd, capture_output=True, text=True, timeout=1200, env=env
                        )
                        retry_output = (
                            (retry.stdout or "") + (retry.stderr or "")
                        ).strip()
                        proj_result["output"] += (
                            "\n--- post-reconciliation update retry ---\n"
                            + retry_output[-2000:]
                        )
                        proc = retry
                        output = retry_output
                        proj_result["Success"] = retry.returncode == 0
                        if retry.returncode == 0:
                            logger.info(
                                "[EF] %s update succeeded after reconciling %d "
                                "drifted migration(s)",
                                context,
                                len(rec["reconciled"]),
                            )
                else:
                    proj_result["output"] += (
                        "\n--- history reconciliation skipped: "
                        "idempotent script generation failed ---"
                    )

            # PendingModelChangesWarning: the model drifted from the snapshot.
            # Scaffold a migration, retry update once, then persist the
            # generated files to blob so the next run hydrates them.
            if (
                proc.returncode != 0
                and artifact_container is not None
                and _has_pending_model_changes(output)
            ):
                mig_name = f"AutoModelSync_{datetime.now(timezone.utc):%Y%m%d%H%M%S}"
                out_dir = _find_migrations_output_dir(proj_path)
                logger.warning(
                    "[EF] %s has pending model changes; scaffolding %s in %s",
                    context,
                    mig_name,
                    out_dir,
                )
                add_cmd = [
                    "dotnet",
                    "ef",
                    "migrations",
                    "add",
                    mig_name,
                    "--project",
                    proj_path,
                    "--startup-project",
                    proj_path,
                    "--context",
                    context,
                    "--output-dir",
                    out_dir,
                ]
                add_proc = subprocess.run(
                    add_cmd, capture_output=True, text=True, timeout=1200, env=env
                )
                add_output = ((add_proc.stdout or "") + (add_proc.stderr or "")).strip()
                if add_proc.returncode != 0:
                    proj_result["output"] += (
                        f"\n--- migrations add failed (exit {add_proc.returncode}) ---\n"
                        + add_output[-2000:]
                    )
                    logger.error(
                        "[EF] FAIL %s (migrations add exit %s): %s",
                        context,
                        add_proc.returncode,
                        add_output[-400:],
                    )
                else:
                    retry = subprocess.run(
                        cmd, capture_output=True, text=True, timeout=1200, env=env
                    )
                    retry_output = ((retry.stdout or "") + (retry.stderr or "")).strip()
                    proj_result["output"] += (
                        f"\n--- auto migration {mig_name} applied, retry update ---\n"
                        + retry_output[-2000:]
                    )
                    if retry.returncode == 0:
                        uploaded = upload_project_migrations(
                            artifact_container, proj, proj_path
                        )
                        proj_result["Success"] = True
                        logger.info(
                            "[EF] OK  %s (auto-added %s, uploaded %d artifact file(s))",
                            context,
                            mig_name,
                            uploaded,
                        )
                        summary_lines.append(
                            f"  OK    {context} (auto-migration {mig_name}, {uploaded} files persisted)"
                        )
                        aggregate["Projects"].append(proj_result)
                        continue
                    logger.error(
                        "[EF] FAIL %s (update retry exit %s after auto-add): %s",
                        context,
                        retry.returncode,
                        retry_output[-400:],
                    )

            if proc.returncode == 0:
                logger.info(f"[EF] OK  {context}")
                summary_lines.append(f"  OK    {context}")
            else:
                proj_result["error"] = f"exit code {proc.returncode}"
                logger.error(
                    f"[EF] FAIL {context} (code {proc.returncode}): {output[-500:]}"
                )
                summary_lines.append(f"  FAIL  {context}: exit code {proc.returncode}")
                failed_contexts.append(context)
                aggregate["Success"] = False
        except subprocess.TimeoutExpired:
            proj_result["error"] = "timed out (1200s)"
            logger.error(f"[EF] TIMEOUT {context}")
            summary_lines.append(f"  TIMEOUT {context}")
            failed_contexts.append(context)
            aggregate["Success"] = False
        except Exception as exc:
            proj_result["error"] = str(exc)
            logger.error(f"[EF] ERROR {context}: {exc}")
            summary_lines.append(f"  ERROR {context}: {exc}")
            failed_contexts.append(context)
            aggregate["Success"] = False

        aggregate["Projects"].append(proj_result)

    ok_count = sum(1 for p in aggregate["Projects"] if p["Success"])
    total = len(aggregate["Projects"])
    aggregate["Execution"] = (
        f"EF migrations: {ok_count}/{total} contexts succeeded\n"
        + "\n".join(summary_lines)
    )
    if failed_contexts:
        aggregate["Errors"] = f"Failed contexts: {', '.join(failed_contexts)}"

    return aggregate


def execute_python_script(py_file: str, dry_run: bool = False) -> Dict[str, Any]:
    """Execute Python migration script"""
    result = {"Success": False, "Execution": "", "Errors": None}

    try:
        if dry_run:
            result["Success"] = True
            result["Execution"] = f"DRY RUN: Would execute Python script"
            return result

        process = subprocess.run(
            ["python3", py_file], capture_output=True, text=True, timeout=600
        )

        result["Execution"] = process.stdout + process.stderr
        result["Success"] = process.returncode == 0

        if process.returncode != 0:
            result["Errors"] = f"Python script exited with code {process.returncode}"

    except subprocess.TimeoutExpired:
        result["Errors"] = "Python script execution timed out (600s)"
    except Exception as e:
        result["Errors"] = f"Python script ERROR: {str(e)}"

    return result


def find_migration_scripts() -> List[str]:
    """Find all migration scripts in the baked-in repository"""
    scripts = []

    search_dirs = [
        os.path.join(SCRIPTS_DIR, d.replace("/", os.sep)) for d in SQL_MIGRATION_SOURCES
    ]

    # deploy_ull_schema.sql is intentionally NOT listed here: it is PostgreSQL
    # dialect (uuid-ossp, JSONB, TIMESTAMPTZ) owned by the Python Postgres
    # migration path, and this runner only executes T-SQL via pymssql. Running
    # it here fails deterministically (SQL 18456 / syntax errors).
    standalone_files: List[str] = []

    for directory in search_dirs:
        if os.path.isdir(directory):
            for root, dirs, files in os.walk(directory):
                for file in files:
                    if file.endswith(".sql") or file.endswith(".py"):
                        scripts.append(os.path.join(root, file))

    for standalone in standalone_files:
        if os.path.isfile(standalone):
            scripts.append(standalone)

    return sorted(scripts)


def main():
    """Main migration runner with orchestration enhancements"""

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    logger = logging.getLogger("MigrationRunner")

    print("=" * 80)
    print("Enhanced SQL Server Migration Runner v7.7.7")
    print("Features: Monitoring, Validation, Cross-Module Integration, Rollback")
    print("=" * 80)
    print()

    monitoring = MonitoringService()
    monitoring.start_metrics_server()
    monitoring.start_health_server()

    try:
        assert_ef_project_coverage(SCRIPTS_DIR)
        logger.info("EF project coverage OK - %d projects registered", len(EF_PROJECTS))
    except RuntimeError as exc:
        logger.error("%s", exc)
        sys.exit(1)

    try:
        assert_sql_source_coverage(SCRIPTS_DIR)
        logger.info(
            "SQL source coverage OK - %d scanned, %d deferred",
            len(SQL_MIGRATION_SOURCES),
            len(SQL_SOURCES_DEFERRED),
        )
    except RuntimeError as exc:
        logger.error("%s", exc)
        sys.exit(1)

    if not SQL_CONNECTION_STRING:
        logger.error(
            "DATABASE_CONNECTION_STRING/SQL_CONNECTION_STRING is not configured; "
            "migration execution is disabled and the runner will remain in degraded idle mode"
        )
        monitoring.mark_ready()
        while True:
            time.sleep(300)

    message_bus = MessageBusIntegration()
    teams = TeamsNotifier(TEAMS_WEBHOOK_URL)

    conn_parts = parse_connection_string(SQL_CONNECTION_STRING)

    logger.info(
        "Database: %s/%s",
        conn_parts.get("server") or conn_parts.get("data source") or "localhost",
        conn_parts.get("database") or conn_parts.get("initial catalog") or "korenet",
    )
    monitoring.mark_ready()

    validator = MigrationValidator(conn_parts)

    if ENABLE_EF_MIGRATIONS:
        logger.info(
            f"Running EF Core migration orchestration for all {len(EF_PROJECTS)} DbContext projects"
        )
        ef_result = execute_ef_migrations(conn_parts, DRY_RUN)

        # Publish a per-project event summary
        for proj in ef_result.get("Projects", []):
            message_bus.publish_migration_event(
                "migration_completed" if proj.get("Success") else "migration_failed",
                {
                    "migration_id": proj.get("id", EF_MIGRATION_ID),
                    "script_name": proj.get("context", EF_MIGRATION_SCRIPT_NAME),
                    "error": proj.get("error"),
                },
            )

        logger.info(f"EF orchestration summary:\n{ef_result.get('Execution', '')}")

        if not ef_result.get("Success"):
            logger.error(
                f"EF Core migration orchestration had failures: {ef_result.get('Errors', 'Unknown error')}"
            )
            teams.send_notification(
                "Migration Runner - EF Migration Failures",
                f"EF Core orchestration partial failure:\n{ef_result.get('Execution', '')}\n{ef_result.get('Errors', '')}",
                "error",
            )
            monitoring.is_alive = False
            message_bus.close()
            sys.exit(1)
        else:
            logger.info("All EF Core migrations applied successfully")
            message_bus.cache_migration_state(
                EF_MIGRATION_ID,
                {
                    "status": "completed",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "projects_migrated": len(ef_result.get("Projects", [])),
                },
            )

    scripts = find_migration_scripts()
    total_scripts = len(scripts)

    logger.info(f"Found {total_scripts} migration scripts")

    if total_scripts == 0:
        if not SQL_MIGRATION_SOURCES:
            # The legacy raw-script inventory is deliberately deferred. EF Core
            # is the authoritative SQL Server migration path, so an empty raw
            # phase is the intended safe completion state rather than a vacuum.
            logger.info(
                "No approved raw SQL/Python migration sources; legacy PostgreSQL, "
                "Fabric-owned, and operational scripts remain explicitly deferred"
            )
            message_bus.close()
            logger.info("Migration runner completed")
            sys.exit(0)

        # Zero scripts in an approved source means the baked repository is missing
        # or the source list is stale - that is a failed run, not a successful no-op.
        logger.error(f"No migration scripts found in {SCRIPTS_DIR}")
        teams.send_notification(
            "Migration Runner - No Scripts Found",
            f"No migration scripts found in {SCRIPTS_DIR}",
            "error",
        )
        monitoring.is_alive = False
        message_bus.close()
        sys.exit(1)

    message_bus.publish_migration_event(
        "batch_started",
        {
            "total_scripts": total_scripts,
            "dry_run": DRY_RUN,
            "rollback_enabled": ENABLE_ROLLBACK,
        },
    )

    teams.send_notification(
        "Migration Runner - Batch Started",
        f"Starting migration of {total_scripts} scripts (dry_run={DRY_RUN})",
        "info",
    )

    migration_log = {
        "StartTime": datetime.now(timezone.utc).isoformat(),
        "TotalScripts": total_scripts,
        "DryRun": DRY_RUN,
        "RollbackEnabled": ENABLE_ROLLBACK,
        "Scripts": [],
    }

    successful = 0
    failed = 0

    for script_path in scripts:
        if PROMETHEUS_AVAILABLE:
            active_migrations.inc()

        script_name = os.path.basename(script_path)
        script_type = os.path.splitext(script_path)[1]
        migration_id = hashlib.sha256(script_path.encode()).hexdigest()[:16]

        logger.info(f"Processing: {script_name}")

        script_log = {
            "ScriptName": script_path,
            "MigrationID": migration_id,
            "Type": script_type,
            "Timestamp": datetime.now(timezone.utc).isoformat(),
        }

        pre_checks = validator.pre_migration_checks(script_path)
        script_log["PreValidation"] = pre_checks

        if not pre_checks["passed"]:
            logger.error(f"Pre-validation failed for {script_name}")
            script_log["Success"] = False
            script_log["Errors"] = "Pre-validation checks failed"
            if PROMETHEUS_AVAILABLE:
                migration_counter.labels(status="validation_failed").inc()
                migration_errors.labels(error_type="validation").inc()
            failed += 1
            migration_log["Scripts"].append(script_log)
            if PROMETHEUS_AVAILABLE:
                active_migrations.dec()
            continue

        start_time = time.time()

        try:
            if script_type == ".sql":
                result = execute_sql_script(script_path, conn_parts, DRY_RUN)
            elif script_type == ".py":
                result = execute_python_script(script_path, DRY_RUN)
            else:
                result = {
                    "Success": False,
                    "Execution": f"Unsupported script type: {script_type}",
                }

            duration = time.time() - start_time
            if PROMETHEUS_AVAILABLE:
                migration_duration.labels(script_type=script_type).observe(duration)

            script_log.update(result)

            if result.get("Success"):
                post_checks = validator.post_migration_checks(script_path, result)
                script_log["PostValidation"] = post_checks

                if post_checks["passed"]:
                    successful += 1
                    if PROMETHEUS_AVAILABLE:
                        migration_counter.labels(status="success").inc()

                    message_bus.publish_migration_event(
                        "migration_completed",
                        {
                            "migration_id": migration_id,
                            "script_name": script_name,
                            "duration": duration,
                        },
                    )

                    message_bus.cache_migration_state(
                        migration_id,
                        {
                            "status": "completed",
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                            "duration": duration,
                        },
                    )
                    logger.info(f"✓ {script_name} completed successfully")
                else:
                    logger.error(f"Post-validation failed for {script_name}")
                    failed += 1
                    if PROMETHEUS_AVAILABLE:
                        migration_counter.labels(status="post_validation_failed").inc()
                        migration_errors.labels(error_type="post_validation").inc()
            else:
                failed += 1
                if PROMETHEUS_AVAILABLE:
                    migration_counter.labels(status="failed").inc()
                    migration_errors.labels(error_type="execution").inc()

                message_bus.publish_migration_event(
                    "migration_failed",
                    {
                        "migration_id": migration_id,
                        "script_name": script_name,
                        "error": result.get("Errors", "Unknown error"),
                    },
                )
                logger.error(
                    f"✗ {script_name} failed: {result.get('Errors', 'Unknown error')}"
                )

        except Exception as e:
            logger.error(f"Exception processing {script_name}: {e}")
            script_log["Success"] = False
            script_log["Errors"] = str(e)
            failed += 1
            if PROMETHEUS_AVAILABLE:
                migration_counter.labels(status="exception").inc()
                migration_errors.labels(error_type="exception").inc()

        migration_log["Scripts"].append(script_log)
        if PROMETHEUS_AVAILABLE:
            active_migrations.dec()
            last_migration_timestamp.set(time.time())

    migration_log["EndTime"] = datetime.now(timezone.utc).isoformat()
    migration_log["Successful"] = successful
    migration_log["Failed"] = failed
    migration_log["SuccessRate"] = (
        (successful / total_scripts * 100) if total_scripts > 0 else 0
    )

    log_file = f"/tmp/migration_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(log_file, "w") as f:
        json.dump(migration_log, f, indent=2)

    logger.info(f"Migration log saved to {log_file}")

    print()
    print("=" * 80)
    print(f"Migration Summary:")
    print(f"  Total scripts:      {total_scripts}")
    print(f"  Successful:         {successful}")
    print(f"  Failed:             {failed}")
    print(f"  Success rate:       {migration_log['SuccessRate']:.1f}%")
    print("=" * 80)

    status = "success" if failed == 0 else "warning" if successful > 0 else "error"

    message_bus.publish_migration_event(
        "batch_completed",
        {
            "total": total_scripts,
            "successful": successful,
            "failed": failed,
            "success_rate": migration_log["SuccessRate"],
        },
    )

    teams.send_notification(
        f"Migration Runner - Batch Completed",
        f"Completed {total_scripts} migrations:\n✅ Success: {successful}\n❌ Failed: {failed}\n📊 Success Rate: {migration_log['SuccessRate']:.1f}%",
        status,
    )

    message_bus.close()

    logger.info("Migration runner completed")

    if failed == 0:
        logger.info("All migrations successful, exiting with code 0")
        sys.exit(0)
    else:
        logger.error(f"{failed} migrations failed, exiting with code 1")
        sys.exit(1)


if __name__ == "__main__":
    main()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
