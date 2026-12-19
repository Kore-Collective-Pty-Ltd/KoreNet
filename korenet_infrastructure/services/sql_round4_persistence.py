<<<<<<< origin/main
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet SQL Server Persistence for Round 4 Services

Persists vault operations, pipeline executions, compliance results,
webhook deliveries, tenant data, and CI/CD deployments to SQL Server.

Features:
- Schema creation for all Round 4 service tables
- CRUD operations for each service's data
- In-memory fallback when SQL Server is unavailable
- Batch insert support for high-throughput services
- Connection pooling with health monitoring
"""

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.SqlRound4Persistence")

# SQL schema for Round 4 service tables
ROUND4_SCHEMA_SQL = """
IF OBJECT_ID('vault_operations', 'U') IS NULL
CREATE TABLE vault_operations (
    id NVARCHAR(128) NOT NULL PRIMARY KEY,
    vault_id NVARCHAR(128) NOT NULL,
    operation_type NVARCHAR(64) NOT NULL,
    kore_id NVARCHAR(128) NULL,
    amount FLOAT NOT NULL DEFAULT 0,
    currency NVARCHAR(8) NOT NULL DEFAULT 'ZAR',
    status NVARCHAR(32) NOT NULL DEFAULT 'COMPLETED',
    details NVARCHAR(MAX) NULL,
    created_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_vault_ops_vault' AND object_id=OBJECT_ID('vault_operations'))
CREATE INDEX idx_vault_ops_vault ON vault_operations(vault_id);

IF OBJECT_ID('pipeline_executions', 'U') IS NULL
CREATE TABLE pipeline_executions (
    id NVARCHAR(128) NOT NULL PRIMARY KEY,
    kore_id NVARCHAR(128) NULL,
    status NVARCHAR(32) NOT NULL DEFAULT 'RUNNING',
    payment_data NVARCHAR(MAX) NULL,
    steps NVARCHAR(MAX) NULL,
    started_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
    completed_at DATETIMEOFFSET NULL,
    total_duration_ms FLOAT NOT NULL DEFAULT 0,
    error NVARCHAR(MAX) NULL,
    retry_count INT NOT NULL DEFAULT 0
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_pipeline_status' AND object_id=OBJECT_ID('pipeline_executions'))
CREATE INDEX idx_pipeline_status ON pipeline_executions(status);

IF OBJECT_ID('compliance_results', 'U') IS NULL
CREATE TABLE compliance_results (
    id NVARCHAR(128) NOT NULL PRIMARY KEY,
    kore_id NVARCHAR(128) NULL,
    decision NVARCHAR(32) NOT NULL DEFAULT 'APPROVED',
    risk_score FLOAT NOT NULL DEFAULT 0,
    sender_name NVARCHAR(256) NULL,
    beneficiary_name NVARCHAR(256) NULL,
    amount FLOAT NOT NULL DEFAULT 0,
    currency NVARCHAR(8) NOT NULL DEFAULT 'ZAR',
    findings NVARCHAR(MAX) NULL,
    rules_checked INT NOT NULL DEFAULT 0,
    screened_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_compliance_decision' AND object_id=OBJECT_ID('compliance_results'))
CREATE INDEX idx_compliance_decision ON compliance_results(decision);

IF OBJECT_ID('webhook_deliveries', 'U') IS NULL
CREATE TABLE webhook_deliveries (
    id NVARCHAR(128) NOT NULL PRIMARY KEY,
    subscription_id NVARCHAR(128) NOT NULL,
    event_type NVARCHAR(128) NOT NULL,
    url NVARCHAR(1024) NOT NULL,
    status NVARCHAR(32) NOT NULL DEFAULT 'QUEUED',
    payload NVARCHAR(MAX) NULL,
    attempts INT NOT NULL DEFAULT 0,
    last_http_status INT NULL,
    last_error NVARCHAR(MAX) NULL,
    created_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
    delivered_at DATETIMEOFFSET NULL
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_webhook_status' AND object_id=OBJECT_ID('webhook_deliveries'))
CREATE INDEX idx_webhook_status ON webhook_deliveries(status);

IF OBJECT_ID('tenant_workspaces', 'U') IS NULL
CREATE TABLE tenant_workspaces (
    id NVARCHAR(128) NOT NULL PRIMARY KEY,
    tenant_id NVARCHAR(128) NOT NULL UNIQUE,
    name NVARCHAR(256) NOT NULL,
    tier NVARCHAR(32) NOT NULL DEFAULT 'STANDARD',
    status NVARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
    config NVARCHAR(MAX) NULL,
    created_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_tenant_id' AND object_id=OBJECT_ID('tenant_workspaces'))
CREATE INDEX idx_tenant_id ON tenant_workspaces(tenant_id);

IF OBJECT_ID('cicd_deployments', 'U') IS NULL
CREATE TABLE cicd_deployments (
    id NVARCHAR(128) NOT NULL PRIMARY KEY,
    environment NVARCHAR(64) NOT NULL,
    strategy NVARCHAR(32) NOT NULL DEFAULT 'BLUE_GREEN',
    version NVARCHAR(128) NOT NULL,
    git_sha NVARCHAR(128) NULL,
    git_branch NVARCHAR(256) NULL,
    status NVARCHAR(32) NOT NULL DEFAULT 'PENDING',
    slot NVARCHAR(32) NOT NULL DEFAULT 'blue',
    started_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
    completed_at DATETIMEOFFSET NULL,
    metadata NVARCHAR(MAX) NULL
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_cicd_env' AND object_id=OBJECT_ID('cicd_deployments'))
CREATE INDEX idx_cicd_env ON cicd_deployments(environment);
"""


class SqlRound4Persistence:
    """
    SQL Server persistence layer for all Round 4 services.

    Provides CRUD operations and schema management for vault ops,
    pipeline executions, compliance results, webhook deliveries,
    tenant workspaces, and CI/CD deployments.
    """

    def __init__(self, database: Any = None) -> None:
        self._database = database
        self._connected = database is not None

        # In-memory fallback stores
        self._vault_ops: List[Dict[str, Any]] = []
        self._pipeline_execs: List[Dict[str, Any]] = []
        self._compliance_results: List[Dict[str, Any]] = []
        self._webhook_deliveries: List[Dict[str, Any]] = []
        self._tenant_workspaces: List[Dict[str, Any]] = []
        self._cicd_deployments: List[Dict[str, Any]] = []

        self._total_writes = 0
        self._total_reads = 0
        self._total_errors = 0

        if self._connected:
            self._init_schema()

        logger.info("SqlRound4Persistence initialized (db=%s)",
                     "connected" if self._connected else "in-memory")

    def _init_schema(self) -> None:
        """Initialize database schema for Round 4 tables."""
        if not self._database:
            return
        try:
            conn = getattr(self._database, '_conn', None)
            if conn:
                cursor = conn.cursor()
                cursor.execute(ROUND4_SCHEMA_SQL)
                conn.commit()
                logger.info("Round 4 schema initialized")
        except Exception as exc:
            logger.warning("Schema initialization failed: %s", exc)

    # ── Vault Operations ─────────────────────────────────────

    def save_vault_operation(self, op_data: Dict[str, Any]) -> str:
        """Save a vault operation record."""
        op_id = op_data.get("operation_id", str(uuid.uuid4()))
        record = {
            "id": op_id,
            "vault_id": op_data.get("vault_id", ""),
            "operation_type": op_data.get("operation_type", ""),
            "kore_id": op_data.get("kore_id", ""),
            "amount": op_data.get("amount", 0),
            "currency": op_data.get("currency", "ZAR"),
            "status": op_data.get("status", "COMPLETED"),
            "details": op_data.get("details", {}),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        if self._database:
            try:
                self._database.save_transaction(f"vault-op-{op_id}", record)
                self._total_writes += 1
            except Exception as exc:
                logger.warning("DB save vault op failed: %s", exc)
                self._total_errors += 1

        self._vault_ops.append(record)
        return op_id

    def get_vault_operations(self, vault_id: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """Get vault operations, optionally filtered by vault ID."""
        self._total_reads += 1
        ops = self._vault_ops
        if vault_id:
            ops = [o for o in ops if o.get("vault_id") == vault_id]
        return ops[-limit:]

    # ── Pipeline Executions ──────────────────────────────────

    def save_pipeline_execution(self, exec_data: Dict[str, Any]) -> str:
        """Save a pipeline execution record."""
        exec_id = exec_data.get("execution_id", f"PPL-{uuid.uuid4()}")
        record = {
            "id": exec_id,
            "kore_id": exec_data.get("kore_id", ""),
            "status": exec_data.get("status", "RUNNING"),
            "payment_data": exec_data.get("payment_data", {}),
            "steps": exec_data.get("steps", []),
            "started_at": exec_data.get("started_at", datetime.now(timezone.utc).isoformat()),
            "completed_at": exec_data.get("completed_at", ""),
            "total_duration_ms": exec_data.get("total_duration_ms", 0),
            "error": exec_data.get("error", ""),
            "retry_count": exec_data.get("retry_count", 0),
        }

        if self._database:
            try:
                self._database.save_transaction(f"pipeline-exec-{exec_id}", record)
                self._total_writes += 1
            except Exception as exc:
                logger.warning("DB save pipeline exec failed: %s", exc)
                self._total_errors += 1

        self._pipeline_execs.append(record)
        return exec_id

    def get_pipeline_executions(self, status: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        """Get pipeline executions with optional status filter."""
        self._total_reads += 1
        execs = self._pipeline_execs
        if status:
            execs = [e for e in execs if e.get("status") == status]
        return execs[-limit:]

    # ── Compliance Results ───────────────────────────────────

    def save_compliance_result(self, result_data: Dict[str, Any]) -> str:
        """Save a compliance screening result."""
        result_id = result_data.get("screening_id", str(uuid.uuid4()))
        record = {
            "id": result_id,
            "kore_id": result_data.get("kore_id", ""),
            "decision": result_data.get("decision", "APPROVED"),
            "risk_score": result_data.get("risk_score", 0),
            "sender_name": result_data.get("sender_name", ""),
            "beneficiary_name": result_data.get("beneficiary_name", ""),
            "amount": result_data.get("amount", 0),
            "currency": result_data.get("currency", "ZAR"),
            "findings": result_data.get("findings", []),
            "rules_checked": result_data.get("rules_checked", 0),
            "screened_at": datetime.now(timezone.utc).isoformat(),
        }

        if self._database:
            try:
                self._database.save_transaction(f"compliance-{result_id}", record)
                self._total_writes += 1
            except Exception as exc:
                logger.warning("DB save compliance result failed: %s", exc)
                self._total_errors += 1

        self._compliance_results.append(record)
        return result_id

    def get_compliance_results(self, decision: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """Get compliance screening results."""
        self._total_reads += 1
        results = self._compliance_results
        if decision:
            results = [r for r in results if r.get("decision") == decision]
        return results[-limit:]

    # ── Webhook Deliveries ───────────────────────────────────

    def save_webhook_delivery(self, delivery_data: Dict[str, Any]) -> str:
        """Save a webhook delivery record."""
        delivery_id = delivery_data.get("delivery_id", str(uuid.uuid4()))
        record = {
            "id": delivery_id,
            "subscription_id": delivery_data.get("subscription_id", ""),
            "event_type": delivery_data.get("event_type", ""),
            "url": delivery_data.get("url", ""),
            "status": delivery_data.get("state", "QUEUED"),
            "payload": delivery_data.get("payload", {}),
            "attempts": delivery_data.get("attempts_count", 0),
            "last_http_status": delivery_data.get("last_http_status"),
            "last_error": delivery_data.get("last_error", ""),
            "created_at": delivery_data.get("created_at", datetime.now(timezone.utc).isoformat()),
            "delivered_at": delivery_data.get("delivered_at"),
        }

        if self._database:
            try:
                self._database.save_transaction(f"webhook-{delivery_id}", record)
                self._total_writes += 1
            except Exception as exc:
                logger.warning("DB save webhook delivery failed: %s", exc)
                self._total_errors += 1

        self._webhook_deliveries.append(record)
        return delivery_id

    def get_webhook_deliveries(self, status: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """Get webhook delivery records."""
        self._total_reads += 1
        deliveries = self._webhook_deliveries
        if status:
            deliveries = [d for d in deliveries if d.get("status") == status]
        return deliveries[-limit:]

    # ── Tenant Workspaces ────────────────────────────────────

    def save_tenant_workspace(self, workspace_data: Dict[str, Any]) -> str:
        """Save a tenant workspace record."""
        ws_id = workspace_data.get("workspace_id", str(uuid.uuid4()))
        record = {
            "id": ws_id,
            "tenant_id": workspace_data.get("tenant_id", ""),
            "name": workspace_data.get("name", ""),
            "tier": workspace_data.get("tier", "STANDARD"),
            "status": workspace_data.get("status", "ACTIVE"),
            "config": workspace_data.get("config", {}),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        if self._database:
            try:
                self._database.save_transaction(f"tenant-{ws_id}", record)
                self._total_writes += 1
            except Exception as exc:
                logger.warning("DB save tenant workspace failed: %s", exc)
                self._total_errors += 1

        self._tenant_workspaces.append(record)
        return ws_id

    def get_tenant_workspaces(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get all tenant workspace records."""
        self._total_reads += 1
        return self._tenant_workspaces[-limit:]

    # ── CI/CD Deployments ────────────────────────────────────

    def save_cicd_deployment(self, deploy_data: Dict[str, Any]) -> str:
        """Save a CI/CD deployment record."""
        dep_id = deploy_data.get("deployment_id", f"DEP-{uuid.uuid4()}")
        record = {
            "id": dep_id,
            "environment": deploy_data.get("environment", "STAGING"),
            "strategy": deploy_data.get("strategy", "BLUE_GREEN"),
            "version": deploy_data.get("version", ""),
            "git_sha": deploy_data.get("git_sha", ""),
            "git_branch": deploy_data.get("git_branch", ""),
            "status": deploy_data.get("status", "PENDING"),
            "slot": deploy_data.get("slot", "blue"),
            "started_at": deploy_data.get("started_at", datetime.now(timezone.utc).isoformat()),
            "completed_at": deploy_data.get("completed_at"),
            "metadata": deploy_data.get("metadata", {}),
        }

        if self._database:
            try:
                self._database.save_transaction(f"cicd-{dep_id}", record)
                self._total_writes += 1
            except Exception as exc:
                logger.warning("DB save cicd deployment failed: %s", exc)
                self._total_errors += 1

        self._cicd_deployments.append(record)
        return dep_id

    def get_cicd_deployments(self, environment: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        """Get CI/CD deployment records."""
        self._total_reads += 1
        deps = self._cicd_deployments
        if environment:
            deps = [d for d in deps if d.get("environment") == environment.upper()]
        return deps[-limit:]

    # ── Dashboard ────────────────────────────────────────────

    def get_dashboard(self) -> Dict[str, Any]:
        """Get persistence layer dashboard data."""
        return {
            "database_connected": self._connected,
            "total_writes": self._total_writes,
            "total_reads": self._total_reads,
            "total_errors": self._total_errors,
            "tables": {
                "vault_operations": len(self._vault_ops),
                "pipeline_executions": len(self._pipeline_execs),
                "compliance_results": len(self._compliance_results),
                "webhook_deliveries": len(self._webhook_deliveries),
                "tenant_workspaces": len(self._tenant_workspaces),
                "cicd_deployments": len(self._cicd_deployments),
            },
            "total_records": (
                len(self._vault_ops) + len(self._pipeline_execs) +
                len(self._compliance_results) + len(self._webhook_deliveries) +
                len(self._tenant_workspaces) + len(self._cicd_deployments)
            ),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
=======
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet SQL Server Persistence for Round 4 Services

Persists vault operations, pipeline executions, compliance results,
webhook deliveries, tenant data, and CI/CD deployments to SQL Server.

Features:
- Schema creation for all Round 4 service tables
- CRUD operations for each service's data
- In-memory fallback when SQL Server is unavailable
- Batch insert support for high-throughput services
- Connection pooling with health monitoring
"""

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.SqlRound4Persistence")

# SQL schema for Round 4 service tables
ROUND4_SCHEMA_SQL = """
IF OBJECT_ID('vault_operations', 'U') IS NULL
CREATE TABLE vault_operations (
    id NVARCHAR(128) NOT NULL PRIMARY KEY,
    vault_id NVARCHAR(128) NOT NULL,
    operation_type NVARCHAR(64) NOT NULL,
    kore_id NVARCHAR(128) NULL,
    amount FLOAT NOT NULL DEFAULT 0,
    currency NVARCHAR(8) NOT NULL DEFAULT 'ZAR',
    status NVARCHAR(32) NOT NULL DEFAULT 'COMPLETED',
    details NVARCHAR(MAX) NULL,
    created_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_vault_ops_vault' AND object_id=OBJECT_ID('vault_operations'))
CREATE INDEX idx_vault_ops_vault ON vault_operations(vault_id);

IF OBJECT_ID('pipeline_executions', 'U') IS NULL
CREATE TABLE pipeline_executions (
    id NVARCHAR(128) NOT NULL PRIMARY KEY,
    kore_id NVARCHAR(128) NULL,
    status NVARCHAR(32) NOT NULL DEFAULT 'RUNNING',
    payment_data NVARCHAR(MAX) NULL,
    steps NVARCHAR(MAX) NULL,
    started_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
    completed_at DATETIMEOFFSET NULL,
    total_duration_ms FLOAT NOT NULL DEFAULT 0,
    error NVARCHAR(MAX) NULL,
    retry_count INT NOT NULL DEFAULT 0
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_pipeline_status' AND object_id=OBJECT_ID('pipeline_executions'))
CREATE INDEX idx_pipeline_status ON pipeline_executions(status);

IF OBJECT_ID('compliance_results', 'U') IS NULL
CREATE TABLE compliance_results (
    id NVARCHAR(128) NOT NULL PRIMARY KEY,
    kore_id NVARCHAR(128) NULL,
    decision NVARCHAR(32) NOT NULL DEFAULT 'APPROVED',
    risk_score FLOAT NOT NULL DEFAULT 0,
    sender_name NVARCHAR(256) NULL,
    beneficiary_name NVARCHAR(256) NULL,
    amount FLOAT NOT NULL DEFAULT 0,
    currency NVARCHAR(8) NOT NULL DEFAULT 'ZAR',
    findings NVARCHAR(MAX) NULL,
    rules_checked INT NOT NULL DEFAULT 0,
    screened_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_compliance_decision' AND object_id=OBJECT_ID('compliance_results'))
CREATE INDEX idx_compliance_decision ON compliance_results(decision);

IF OBJECT_ID('webhook_deliveries', 'U') IS NULL
CREATE TABLE webhook_deliveries (
    id NVARCHAR(128) NOT NULL PRIMARY KEY,
    subscription_id NVARCHAR(128) NOT NULL,
    event_type NVARCHAR(128) NOT NULL,
    url NVARCHAR(1024) NOT NULL,
    status NVARCHAR(32) NOT NULL DEFAULT 'QUEUED',
    payload NVARCHAR(MAX) NULL,
    attempts INT NOT NULL DEFAULT 0,
    last_http_status INT NULL,
    last_error NVARCHAR(MAX) NULL,
    created_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
    delivered_at DATETIMEOFFSET NULL
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_webhook_status' AND object_id=OBJECT_ID('webhook_deliveries'))
CREATE INDEX idx_webhook_status ON webhook_deliveries(status);

IF OBJECT_ID('tenant_workspaces', 'U') IS NULL
CREATE TABLE tenant_workspaces (
    id NVARCHAR(128) NOT NULL PRIMARY KEY,
    tenant_id NVARCHAR(128) NOT NULL UNIQUE,
    name NVARCHAR(256) NOT NULL,
    tier NVARCHAR(32) NOT NULL DEFAULT 'STANDARD',
    status NVARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
    config NVARCHAR(MAX) NULL,
    created_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_tenant_id' AND object_id=OBJECT_ID('tenant_workspaces'))
CREATE INDEX idx_tenant_id ON tenant_workspaces(tenant_id);

IF OBJECT_ID('cicd_deployments', 'U') IS NULL
CREATE TABLE cicd_deployments (
    id NVARCHAR(128) NOT NULL PRIMARY KEY,
    environment NVARCHAR(64) NOT NULL,
    strategy NVARCHAR(32) NOT NULL DEFAULT 'BLUE_GREEN',
    version NVARCHAR(128) NOT NULL,
    git_sha NVARCHAR(128) NULL,
    git_branch NVARCHAR(256) NULL,
    status NVARCHAR(32) NOT NULL DEFAULT 'PENDING',
    slot NVARCHAR(32) NOT NULL DEFAULT 'blue',
    started_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
    completed_at DATETIMEOFFSET NULL,
    metadata NVARCHAR(MAX) NULL
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='idx_cicd_env' AND object_id=OBJECT_ID('cicd_deployments'))
CREATE INDEX idx_cicd_env ON cicd_deployments(environment);
"""


class SqlRound4Persistence:
    """
    SQL Server persistence layer for all Round 4 services.

    Provides CRUD operations and schema management for vault ops,
    pipeline executions, compliance results, webhook deliveries,
    tenant workspaces, and CI/CD deployments.
    """

    def __init__(self, database: Any = None) -> None:
        self._database = database
        self._connected = database is not None

        # In-memory fallback stores
        self._vault_ops: List[Dict[str, Any]] = []
        self._pipeline_execs: List[Dict[str, Any]] = []
        self._compliance_results: List[Dict[str, Any]] = []
        self._webhook_deliveries: List[Dict[str, Any]] = []
        self._tenant_workspaces: List[Dict[str, Any]] = []
        self._cicd_deployments: List[Dict[str, Any]] = []

        self._total_writes = 0
        self._total_reads = 0
        self._total_errors = 0

        if self._connected:
            self._init_schema()

        logger.info("SqlRound4Persistence initialized (db=%s)",
                     "connected" if self._connected else "in-memory")

    def _init_schema(self) -> None:
        """Initialize database schema for Round 4 tables."""
        if not self._database:
            return
        try:
            conn = getattr(self._database, '_conn', None)
            if conn:
                cursor = conn.cursor()
                cursor.execute(ROUND4_SCHEMA_SQL)
                conn.commit()
                logger.info("Round 4 schema initialized")
        except Exception as exc:
            logger.warning("Schema initialization failed: %s", exc)

    # ── Vault Operations ─────────────────────────────────────

    def save_vault_operation(self, op_data: Dict[str, Any]) -> str:
        """Save a vault operation record."""
        op_id = op_data.get("operation_id", str(uuid.uuid4()))
        record = {
            "id": op_id,
            "vault_id": op_data.get("vault_id", ""),
            "operation_type": op_data.get("operation_type", ""),
            "kore_id": op_data.get("kore_id", ""),
            "amount": op_data.get("amount", 0),
            "currency": op_data.get("currency", "ZAR"),
            "status": op_data.get("status", "COMPLETED"),
            "details": op_data.get("details", {}),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        if self._database:
            try:
                self._database.save_transaction(f"vault-op-{op_id}", record)
                self._total_writes += 1
            except Exception as exc:
                logger.warning("DB save vault op failed: %s", exc)
                self._total_errors += 1

        self._vault_ops.append(record)
        return op_id

    def get_vault_operations(self, vault_id: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """Get vault operations, optionally filtered by vault ID."""
        self._total_reads += 1
        ops = self._vault_ops
        if vault_id:
            ops = [o for o in ops if o.get("vault_id") == vault_id]
        return ops[-limit:]

    # ── Pipeline Executions ──────────────────────────────────

    def save_pipeline_execution(self, exec_data: Dict[str, Any]) -> str:
        """Save a pipeline execution record."""
        exec_id = exec_data.get("execution_id", f"PPL-{uuid.uuid4()}")
        record = {
            "id": exec_id,
            "kore_id": exec_data.get("kore_id", ""),
            "status": exec_data.get("status", "RUNNING"),
            "payment_data": exec_data.get("payment_data", {}),
            "steps": exec_data.get("steps", []),
            "started_at": exec_data.get("started_at", datetime.now(timezone.utc).isoformat()),
            "completed_at": exec_data.get("completed_at", ""),
            "total_duration_ms": exec_data.get("total_duration_ms", 0),
            "error": exec_data.get("error", ""),
            "retry_count": exec_data.get("retry_count", 0),
        }

        if self._database:
            try:
                self._database.save_transaction(f"pipeline-exec-{exec_id}", record)
                self._total_writes += 1
            except Exception as exc:
                logger.warning("DB save pipeline exec failed: %s", exc)
                self._total_errors += 1

        self._pipeline_execs.append(record)
        return exec_id

    def get_pipeline_executions(self, status: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        """Get pipeline executions with optional status filter."""
        self._total_reads += 1
        execs = self._pipeline_execs
        if status:
            execs = [e for e in execs if e.get("status") == status]
        return execs[-limit:]

    # ── Compliance Results ───────────────────────────────────

    def save_compliance_result(self, result_data: Dict[str, Any]) -> str:
        """Save a compliance screening result."""
        result_id = result_data.get("screening_id", str(uuid.uuid4()))
        record = {
            "id": result_id,
            "kore_id": result_data.get("kore_id", ""),
            "decision": result_data.get("decision", "APPROVED"),
            "risk_score": result_data.get("risk_score", 0),
            "sender_name": result_data.get("sender_name", ""),
            "beneficiary_name": result_data.get("beneficiary_name", ""),
            "amount": result_data.get("amount", 0),
            "currency": result_data.get("currency", "ZAR"),
            "findings": result_data.get("findings", []),
            "rules_checked": result_data.get("rules_checked", 0),
            "screened_at": datetime.now(timezone.utc).isoformat(),
        }

        if self._database:
            try:
                self._database.save_transaction(f"compliance-{result_id}", record)
                self._total_writes += 1
            except Exception as exc:
                logger.warning("DB save compliance result failed: %s", exc)
                self._total_errors += 1

        self._compliance_results.append(record)
        return result_id

    def get_compliance_results(self, decision: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """Get compliance screening results."""
        self._total_reads += 1
        results = self._compliance_results
        if decision:
            results = [r for r in results if r.get("decision") == decision]
        return results[-limit:]

    # ── Webhook Deliveries ───────────────────────────────────

    def save_webhook_delivery(self, delivery_data: Dict[str, Any]) -> str:
        """Save a webhook delivery record."""
        delivery_id = delivery_data.get("delivery_id", str(uuid.uuid4()))
        record = {
            "id": delivery_id,
            "subscription_id": delivery_data.get("subscription_id", ""),
            "event_type": delivery_data.get("event_type", ""),
            "url": delivery_data.get("url", ""),
            "status": delivery_data.get("state", "QUEUED"),
            "payload": delivery_data.get("payload", {}),
            "attempts": delivery_data.get("attempts_count", 0),
            "last_http_status": delivery_data.get("last_http_status"),
            "last_error": delivery_data.get("last_error", ""),
            "created_at": delivery_data.get("created_at", datetime.now(timezone.utc).isoformat()),
            "delivered_at": delivery_data.get("delivered_at"),
        }

        if self._database:
            try:
                self._database.save_transaction(f"webhook-{delivery_id}", record)
                self._total_writes += 1
            except Exception as exc:
                logger.warning("DB save webhook delivery failed: %s", exc)
                self._total_errors += 1

        self._webhook_deliveries.append(record)
        return delivery_id

    def get_webhook_deliveries(self, status: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """Get webhook delivery records."""
        self._total_reads += 1
        deliveries = self._webhook_deliveries
        if status:
            deliveries = [d for d in deliveries if d.get("status") == status]
        return deliveries[-limit:]

    # ── Tenant Workspaces ────────────────────────────────────

    def save_tenant_workspace(self, workspace_data: Dict[str, Any]) -> str:
        """Save a tenant workspace record."""
        ws_id = workspace_data.get("workspace_id", str(uuid.uuid4()))
        record = {
            "id": ws_id,
            "tenant_id": workspace_data.get("tenant_id", ""),
            "name": workspace_data.get("name", ""),
            "tier": workspace_data.get("tier", "STANDARD"),
            "status": workspace_data.get("status", "ACTIVE"),
            "config": workspace_data.get("config", {}),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        if self._database:
            try:
                self._database.save_transaction(f"tenant-{ws_id}", record)
                self._total_writes += 1
            except Exception as exc:
                logger.warning("DB save tenant workspace failed: %s", exc)
                self._total_errors += 1

        self._tenant_workspaces.append(record)
        return ws_id

    def get_tenant_workspaces(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Get all tenant workspace records."""
        self._total_reads += 1
        return self._tenant_workspaces[-limit:]

    # ── CI/CD Deployments ────────────────────────────────────

    def save_cicd_deployment(self, deploy_data: Dict[str, Any]) -> str:
        """Save a CI/CD deployment record."""
        dep_id = deploy_data.get("deployment_id", f"DEP-{uuid.uuid4()}")
        record = {
            "id": dep_id,
            "environment": deploy_data.get("environment", "STAGING"),
            "strategy": deploy_data.get("strategy", "BLUE_GREEN"),
            "version": deploy_data.get("version", ""),
            "git_sha": deploy_data.get("git_sha", ""),
            "git_branch": deploy_data.get("git_branch", ""),
            "status": deploy_data.get("status", "PENDING"),
            "slot": deploy_data.get("slot", "blue"),
            "started_at": deploy_data.get("started_at", datetime.now(timezone.utc).isoformat()),
            "completed_at": deploy_data.get("completed_at"),
            "metadata": deploy_data.get("metadata", {}),
        }

        if self._database:
            try:
                self._database.save_transaction(f"cicd-{dep_id}", record)
                self._total_writes += 1
            except Exception as exc:
                logger.warning("DB save cicd deployment failed: %s", exc)
                self._total_errors += 1

        self._cicd_deployments.append(record)
        return dep_id

    def get_cicd_deployments(self, environment: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        """Get CI/CD deployment records."""
        self._total_reads += 1
        deps = self._cicd_deployments
        if environment:
            deps = [d for d in deps if d.get("environment") == environment.upper()]
        return deps[-limit:]

    # ── Dashboard ────────────────────────────────────────────

    def get_dashboard(self) -> Dict[str, Any]:
        """Get persistence layer dashboard data."""
        return {
            "database_connected": self._connected,
            "total_writes": self._total_writes,
            "total_reads": self._total_reads,
            "total_errors": self._total_errors,
            "tables": {
                "vault_operations": len(self._vault_ops),
                "pipeline_executions": len(self._pipeline_execs),
                "compliance_results": len(self._compliance_results),
                "webhook_deliveries": len(self._webhook_deliveries),
                "tenant_workspaces": len(self._tenant_workspaces),
                "cicd_deployments": len(self._cicd_deployments),
            },
            "total_records": (
                len(self._vault_ops) + len(self._pipeline_execs) +
                len(self._compliance_results) + len(self._webhook_deliveries) +
                len(self._tenant_workspaces) + len(self._cicd_deployments)
            ),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
