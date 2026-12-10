"""UETR/UV/rail/ledger sync gate tables - canonical T-SQL DDL for Azure SQL.

PostgreSQL has been retired repo-wide; this module now targets Azure SQL /
SQL Server via pyodbc. The historical ``*pg*`` helper names are kept as
backwards-compatible aliases so existing callers keep working, but every
connection is opened with pyodbc against the resolved SQL connection string.

Connection string resolution precedence (fail-closed — empty means no DB):
    KORENET_SQL_CONNECTION_STRING
    -> SQL_CONNECTION_STRING
    -> ConnectionStrings__SqlConnection / ConnectionStrings__FabricSqlDb
       / ConnectionStrings__KoreNetDb
    -> SQL_SERVER + SQL_DATABASE pair
    -> KORENET_PG_CONNECTION_STRING (DEPRECATED legacy secret name; honoured
       only when it holds an Azure SQL / SQL Server connection string, with a
       deprecation warning — PostgreSQL-shaped values are ignored)
"""

# W20-BOOL truthNote: sync-gate DDL defaults and seed statements de-fabricated
# (SYNCED/is_synced=1/drift 0,0 -> UNVERIFIED/0/NULL). NULL drift means
# "never measured"; consumers must fail closed (see uetr_search.py
# get_ledger_sync_status UNMEASURED path). Mirrors W19-MICRO PG fix.

from __future__ import annotations

import logging
import os
import re
import struct
import time

_log = logging.getLogger(__name__)

SYNC_LEDGER_MIGRATION_ID = "20260525_sync_ledger_gates"

SYNC_LEDGER_UPGRADE = """
IF OBJECT_ID(N'uetr_sync_ledger', N'U') IS NOT NULL AND COL_LENGTH('uetr_sync_ledger', 'correlation_id') IS NULL
    ALTER TABLE uetr_sync_ledger ADD correlation_id NVARCHAR(MAX);
IF OBJECT_ID(N'uetr_sync_ledger', N'U') IS NOT NULL AND COL_LENGTH('uetr_sync_ledger', 'created_at') IS NULL
    ALTER TABLE uetr_sync_ledger ADD created_at DATETIME2 NOT NULL CONSTRAINT df_uetr_sync_created DEFAULT SYSUTCDATETIME();
IF OBJECT_ID(N'uetr_sync_ledger', N'U') IS NOT NULL AND COL_LENGTH('uetr_sync_ledger', 'updated_at') IS NULL
    ALTER TABLE uetr_sync_ledger ADD updated_at DATETIME2 NOT NULL CONSTRAINT df_uetr_sync_updated DEFAULT SYSUTCDATETIME();

IF OBJECT_ID(N'uv_sync_ledger', N'U') IS NOT NULL AND COL_LENGTH('uv_sync_ledger', 'uetr') IS NULL
    ALTER TABLE uv_sync_ledger ADD uetr NVARCHAR(MAX);
IF OBJECT_ID(N'uv_sync_ledger', N'U') IS NOT NULL AND COL_LENGTH('uv_sync_ledger', 'transition_count') IS NULL
    ALTER TABLE uv_sync_ledger ADD transition_count INT NOT NULL CONSTRAINT df_uv_sync_transition DEFAULT 0;
IF OBJECT_ID(N'uv_sync_ledger', N'U') IS NOT NULL AND COL_LENGTH('uv_sync_ledger', 'created_at') IS NULL
    ALTER TABLE uv_sync_ledger ADD created_at DATETIME2 NOT NULL CONSTRAINT df_uv_sync_created DEFAULT SYSUTCDATETIME();
IF OBJECT_ID(N'uv_sync_ledger', N'U') IS NOT NULL AND COL_LENGTH('uv_sync_ledger', 'updated_at') IS NULL
    ALTER TABLE uv_sync_ledger ADD updated_at DATETIME2 NOT NULL CONSTRAINT df_uv_sync_updated DEFAULT SYSUTCDATETIME();

IF OBJECT_ID(N'rail_sync_ledger', N'U') IS NOT NULL AND COL_LENGTH('rail_sync_ledger', 'last_ack_at') IS NULL
    ALTER TABLE rail_sync_ledger ADD last_ack_at DATETIME2;
IF OBJECT_ID(N'rail_sync_ledger', N'U') IS NOT NULL AND COL_LENGTH('rail_sync_ledger', 'created_at') IS NULL
    ALTER TABLE rail_sync_ledger ADD created_at DATETIME2 NOT NULL CONSTRAINT df_rail_sync_created DEFAULT SYSUTCDATETIME();
IF OBJECT_ID(N'rail_sync_ledger', N'U') IS NOT NULL AND COL_LENGTH('rail_sync_ledger', 'updated_at') IS NULL
    ALTER TABLE rail_sync_ledger ADD updated_at DATETIME2 NOT NULL CONSTRAINT df_rail_sync_updated DEFAULT SYSUTCDATETIME();

-- W20-BOOL truthNote: sync-gate fabrications removed (mirrors W19-MICRO
-- _seed_sync_tables.py). uetr sync_status defaulted 'SYNCED', rail
-- is_synced defaulted 1, and drift_score/unreconciled_count were
-- NOT NULL DEFAULT 0 — every service read as perfectly synced with no
-- measurement ever taken. Defaults are now honest: 'UNVERIFIED' /
-- is_synced 0 / NULL drift (= never measured, fail-closed). CHECK
-- constraints are widened to admit 'UNVERIFIED'; legacy auto-named
-- constraints are dropped dynamically so this is idempotent.

IF OBJECT_ID(N'uetr_sync_ledger', N'U') IS NOT NULL
BEGIN
    DECLARE @w20_ck NVARCHAR(128);
    SELECT @w20_ck = cc.name FROM sys.check_constraints cc
     WHERE cc.parent_object_id = OBJECT_ID(N'uetr_sync_ledger')
       AND cc.definition LIKE '%sync_status%';
    IF @w20_ck IS NOT NULL
        EXEC('ALTER TABLE uetr_sync_ledger DROP CONSTRAINT ' + QUOTENAME(@w20_ck));
    IF NOT EXISTS (SELECT 1 FROM sys.check_constraints
                    WHERE parent_object_id = OBJECT_ID(N'uetr_sync_ledger')
                      AND name = 'ck_uetr_sync_status')
        ALTER TABLE uetr_sync_ledger
            ADD CONSTRAINT ck_uetr_sync_status
            CHECK (sync_status IN ('UNVERIFIED', 'SYNCED', 'PENDING', 'FAILED'));
    SELECT @w20_ck = dc.name FROM sys.default_constraints dc
     WHERE dc.parent_object_id = OBJECT_ID(N'uetr_sync_ledger')
       AND dc.parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'uetr_sync_ledger'), 'sync_status', 'ColumnId');
    IF @w20_ck IS NOT NULL
        EXEC('ALTER TABLE uetr_sync_ledger DROP CONSTRAINT ' + QUOTENAME(@w20_ck));
    IF NOT EXISTS (SELECT 1 FROM sys.default_constraints dc
                    WHERE dc.parent_object_id = OBJECT_ID(N'uetr_sync_ledger')
                      AND dc.name = 'df_uetr_sync_status')
        ALTER TABLE uetr_sync_ledger
            ADD CONSTRAINT df_uetr_sync_status DEFAULT 'UNVERIFIED' FOR sync_status;
END

IF OBJECT_ID(N'uv_sync_ledger', N'U') IS NOT NULL
BEGIN
    DECLARE @w20_ck NVARCHAR(128);
    SELECT @w20_ck = cc.name FROM sys.check_constraints cc
     WHERE cc.parent_object_id = OBJECT_ID(N'uv_sync_ledger')
       AND cc.definition LIKE '%current_state%';
    IF @w20_ck IS NOT NULL
        EXEC('ALTER TABLE uv_sync_ledger DROP CONSTRAINT ' + QUOTENAME(@w20_ck));
    IF NOT EXISTS (SELECT 1 FROM sys.check_constraints
                    WHERE parent_object_id = OBJECT_ID(N'uv_sync_ledger')
                      AND name = 'ck_uv_sync_current_state')
        ALTER TABLE uv_sync_ledger
            ADD CONSTRAINT ck_uv_sync_current_state
            CHECK (current_state IN ('UNVERIFIED', 'VISIBLE', 'DEPENDABLE', 'AVAILABLE', 'SPENDABLE', 'SETTLED', 'PENDING'));
END

IF OBJECT_ID(N'rail_sync_ledger', N'U') IS NOT NULL
BEGIN
    DECLARE @w20_ck NVARCHAR(128);
    SELECT @w20_ck = dc.name FROM sys.default_constraints dc
     WHERE dc.parent_object_id = OBJECT_ID(N'rail_sync_ledger')
       AND dc.parent_column_id = COLUMNPROPERTY(OBJECT_ID(N'rail_sync_ledger'), 'is_synced', 'ColumnId');
    IF @w20_ck IS NOT NULL
        EXEC('ALTER TABLE rail_sync_ledger DROP CONSTRAINT ' + QUOTENAME(@w20_ck));
    IF NOT EXISTS (SELECT 1 FROM sys.default_constraints dc
                    WHERE dc.parent_object_id = OBJECT_ID(N'rail_sync_ledger')
                      AND dc.name = 'df_rail_sync_is_synced')
        ALTER TABLE rail_sync_ledger
            ADD CONSTRAINT df_rail_sync_is_synced DEFAULT 0 FOR is_synced;
END

IF OBJECT_ID(N'ledger_sync_status', N'U') IS NOT NULL
BEGIN
    DECLARE @w20_ck NVARCHAR(128);
    SELECT @w20_ck = dc.name FROM sys.default_constraints dc
     WHERE dc.parent_object_id = OBJECT_ID(N'ledger_sync_status')
       AND dc.parent_column_id IN (
           COLUMNPROPERTY(OBJECT_ID(N'ledger_sync_status'), 'drift_score', 'ColumnId'),
           COLUMNPROPERTY(OBJECT_ID(N'ledger_sync_status'), 'unreconciled_count', 'ColumnId'));
    WHILE @w20_ck IS NOT NULL
    BEGIN
        EXEC('ALTER TABLE ledger_sync_status DROP CONSTRAINT ' + QUOTENAME(@w20_ck));
        SELECT @w20_ck = dc.name FROM sys.default_constraints dc
         WHERE dc.parent_object_id = OBJECT_ID(N'ledger_sync_status')
           AND dc.parent_column_id IN (
               COLUMNPROPERTY(OBJECT_ID(N'ledger_sync_status'), 'drift_score', 'ColumnId'),
               COLUMNPROPERTY(OBJECT_ID(N'ledger_sync_status'), 'unreconciled_count', 'ColumnId'));
    END
    ALTER TABLE ledger_sync_status ALTER COLUMN drift_score NUMERIC(10, 6) NULL;
    ALTER TABLE ledger_sync_status ALTER COLUMN unreconciled_count INT NULL;
    -- Correct previously seeded fabricated 0/0 rows: no drift-measurement
    -- writer exists for this table, so 0/0 can only be a seed artifact.
    UPDATE ledger_sync_status
       SET drift_score = NULL, unreconciled_count = NULL, last_reconciled_at = NULL
     WHERE drift_score = 0 AND unreconciled_count = 0;
END

IF OBJECT_ID(N'transactions', N'U') IS NOT NULL
   AND COL_LENGTH('transactions', 'sync_status') IS NOT NULL
BEGIN
    IF EXISTS (SELECT 1 FROM sys.default_constraints
                WHERE name = 'df_txn_sync_status'
                  AND parent_object_id = OBJECT_ID(N'transactions'))
        ALTER TABLE transactions DROP CONSTRAINT df_txn_sync_status;
    IF NOT EXISTS (SELECT 1 FROM sys.default_constraints
                    WHERE name = 'df_txn_sync_status'
                      AND parent_object_id = OBJECT_ID(N'transactions'))
        ALTER TABLE transactions
            ADD CONSTRAINT df_txn_sync_status DEFAULT 'UNVERIFIED' FOR sync_status;
END

IF OBJECT_ID(N'ledger_sync_status', N'U') IS NOT NULL AND COL_LENGTH('ledger_sync_status', 'last_reconciled_at') IS NULL
    ALTER TABLE ledger_sync_status ADD last_reconciled_at DATETIME2;
IF OBJECT_ID(N'ledger_sync_status', N'U') IS NOT NULL AND COL_LENGTH('ledger_sync_status', 'created_at') IS NULL
    ALTER TABLE ledger_sync_status ADD created_at DATETIME2 NOT NULL CONSTRAINT df_lss_created DEFAULT SYSUTCDATETIME();
IF OBJECT_ID(N'ledger_sync_status', N'U') IS NOT NULL AND COL_LENGTH('ledger_sync_status', 'updated_at') IS NULL
    ALTER TABLE ledger_sync_status ADD updated_at DATETIME2 NOT NULL CONSTRAINT df_lss_updated DEFAULT SYSUTCDATETIME();

IF OBJECT_ID(N'rail_sync_ledger', N'U') IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM sys.key_constraints
    WHERE name = 'rail_sync_ledger_service_name_rail_name_key'
) BEGIN
    ALTER TABLE rail_sync_ledger
        ADD CONSTRAINT rail_sync_ledger_service_name_rail_name_key UNIQUE (service_name, rail_name);
END;
"""

SYNC_LEDGER_DDL = """
IF OBJECT_ID(N'uetr_sync_ledger', N'U') IS NULL
CREATE TABLE uetr_sync_ledger (
    id BIGINT IDENTITY(1,1) PRIMARY KEY,
    service_name NVARCHAR(256) NOT NULL,
    uetr NVARCHAR(256),
    -- W20-BOOL: default was 'SYNCED' — asserted sync with zero evidence.
    sync_status NVARCHAR(16) NOT NULL DEFAULT 'UNVERIFIED'
        CONSTRAINT ck_uetr_sync_status
        CHECK (sync_status IN ('UNVERIFIED', 'SYNCED', 'PENDING', 'FAILED')),
    correlation_id NVARCHAR(256),
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);

IF OBJECT_ID(N'uv_sync_ledger', N'U') IS NULL
CREATE TABLE uv_sync_ledger (
    id BIGINT IDENTITY(1,1) PRIMARY KEY,
    service_name NVARCHAR(256) NOT NULL,
    uetr NVARCHAR(256),
    current_state NVARCHAR(16) NOT NULL DEFAULT 'PENDING'
        CONSTRAINT ck_uv_sync_current_state
        CHECK (current_state IN ('UNVERIFIED', 'VISIBLE', 'DEPENDABLE', 'AVAILABLE', 'SPENDABLE', 'SETTLED', 'PENDING')),
    transition_count INT NOT NULL DEFAULT 0,
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);

IF OBJECT_ID(N'rail_sync_ledger', N'U') IS NULL
CREATE TABLE rail_sync_ledger (
    id BIGINT IDENTITY(1,1) PRIMARY KEY,
    service_name NVARCHAR(256) NOT NULL,
    rail_name NVARCHAR(128) NOT NULL,
    -- W20-BOOL: default was 1 — asserted every rail synced for every service.
    is_synced BIT NOT NULL
        CONSTRAINT df_rail_sync_is_synced DEFAULT 0,
    last_ack_at DATETIME2,
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    UNIQUE (service_name, rail_name)
);

IF OBJECT_ID(N'ledger_sync_status', N'U') IS NULL
CREATE TABLE ledger_sync_status (
    id BIGINT IDENTITY(1,1) PRIMARY KEY,
    service_name NVARCHAR(256) NOT NULL,
    -- W20-BOOL: NULL = never measured (was NOT NULL DEFAULT 0 = fabricated
    -- "perfectly reconciled" for every service).
    drift_score NUMERIC(10, 6),
    unreconciled_count INT,
    last_reconciled_at DATETIME2,
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_uetr_sync_service' AND object_id = OBJECT_ID(N'uetr_sync_ledger'))
    CREATE INDEX idx_uetr_sync_service ON uetr_sync_ledger (service_name);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_uetr_sync_service_status' AND object_id = OBJECT_ID(N'uetr_sync_ledger'))
    CREATE INDEX idx_uetr_sync_service_status ON uetr_sync_ledger (service_name, sync_status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_uv_sync_service' AND object_id = OBJECT_ID(N'uv_sync_ledger'))
    CREATE INDEX idx_uv_sync_service ON uv_sync_ledger (service_name);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_uv_sync_service_state' AND object_id = OBJECT_ID(N'uv_sync_ledger'))
    CREATE INDEX idx_uv_sync_service_state ON uv_sync_ledger (service_name, current_state);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_rail_sync_service' AND object_id = OBJECT_ID(N'rail_sync_ledger'))
    CREATE INDEX idx_rail_sync_service ON rail_sync_ledger (service_name);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_ledger_sync_service_updated' AND object_id = OBJECT_ID(N'ledger_sync_status'))
    CREATE INDEX idx_ledger_sync_service_updated ON ledger_sync_status (service_name, updated_at DESC);

IF OBJECT_ID(N'persistence_schema_migrations', N'U') IS NULL
CREATE TABLE persistence_schema_migrations (
    migration_id NVARCHAR(450) PRIMARY KEY,
    applied_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    description NVARCHAR(MAX)
);
"""

SYNC_LEDGER_FULL_DDL = SYNC_LEDGER_DDL + SYNC_LEDGER_UPGRADE

TRANSACTIONS_UETR_SEARCH_ALTER = """
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'core_status') IS NULL
    ALTER TABLE transactions ADD core_status NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'kore_status') IS NULL
    ALTER TABLE transactions ADD kore_status NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'beneficiary_name') IS NULL
    ALTER TABLE transactions ADD beneficiary_name NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'beneficiary_account') IS NULL
    ALTER TABLE transactions ADD beneficiary_account NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'beneficiary_bic') IS NULL
    ALTER TABLE transactions ADD beneficiary_bic NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'sync_status') IS NULL
    -- W20-BOOL: was DEFAULT 'SYNCED' — minted synced state with no evidence.
    ALTER TABLE transactions ADD sync_status NVARCHAR(32)
        CONSTRAINT df_txn_sync_status DEFAULT 'UNVERIFIED';
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM sys.indexes WHERE name = N'idx_txn_core_kore_status' AND object_id = OBJECT_ID(N'transactions')
)
    CREATE INDEX idx_txn_core_kore_status ON transactions (core_status, kore_status);
"""

TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID = "20260617_transaction_party_references"

TRANSACTIONS_PARTY_REFERENCE_ALTER = """
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'sender_bank') IS NULL
    ALTER TABLE transactions ADD sender_bank NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'sender_account') IS NULL
    ALTER TABLE transactions ADD sender_account NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'receiver_bank') IS NULL
    ALTER TABLE transactions ADD receiver_bank NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'beneficiary_bank') IS NULL
    ALTER TABLE transactions ADD beneficiary_bank NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'transaction_reference') IS NULL
    ALTER TABLE transactions ADD transaction_reference NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'end_to_end_id') IS NULL
    ALTER TABLE transactions ADD end_to_end_id NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'payment_reference') IS NULL
    ALTER TABLE transactions ADD payment_reference NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'reference_line') IS NULL
    ALTER TABLE transactions ADD reference_line NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'remittance_info') IS NULL
    ALTER TABLE transactions ADD remittance_info NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'runbook_id') IS NULL
    ALTER TABLE transactions ADD runbook_id NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'purpose_code') IS NULL
    ALTER TABLE transactions ADD purpose_code NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'gfo_protocol') IS NULL
    ALTER TABLE transactions ADD gfo_protocol NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'settlement') IS NULL
    ALTER TABLE transactions ADD settlement NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'correlation_id') IS NULL
    ALTER TABLE transactions ADD correlation_id NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'payment_key') IS NULL
    ALTER TABLE transactions ADD payment_key NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'rail') IS NULL
    ALTER TABLE transactions ADD rail NVARCHAR(MAX);
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND COL_LENGTH('transactions', 'label') IS NULL
    ALTER TABLE transactions ADD label NVARCHAR(MAX);

IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM sys.indexes WHERE name = N'idx_txn_transaction_reference' AND object_id = OBJECT_ID(N'transactions')
)
    CREATE INDEX idx_txn_transaction_reference ON transactions (transaction_reference(450));
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM sys.indexes WHERE name = N'idx_txn_correlation_id' AND object_id = OBJECT_ID(N'transactions')
)
    CREATE INDEX idx_txn_correlation_id ON transactions (correlation_id(450));
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM sys.indexes WHERE name = N'idx_txn_payment_key' AND object_id = OBJECT_ID(N'transactions')
)
    CREATE INDEX idx_txn_payment_key ON transactions (payment_key(450));
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM sys.indexes WHERE name = N'idx_txn_runbook_id' AND object_id = OBJECT_ID(N'transactions')
)
    CREATE INDEX idx_txn_runbook_id ON transactions (runbook_id(450));
IF OBJECT_ID(N'transactions', N'U') IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM sys.indexes WHERE name = N'idx_txn_sender_receiver_bic' AND object_id = OBJECT_ID(N'transactions')
)
    CREATE INDEX idx_txn_sender_receiver_bic ON transactions (sender_bic, receiver_bic);

IF OBJECT_ID(N'transaction_settlement_parties', N'U') IS NULL
CREATE TABLE transaction_settlement_parties (
    kore_id NVARCHAR(450) PRIMARY KEY REFERENCES transactions (kore_id) ON DELETE CASCADE,
    uetr NVARCHAR(256),
    sender_bic NVARCHAR(64),
    sender_bank NVARCHAR(512),
    sender_account NVARCHAR(256),
    receiver_bic NVARCHAR(64),
    receiver_bank NVARCHAR(512),
    beneficiary_name NVARCHAR(512),
    beneficiary_account NVARCHAR(256),
    beneficiary_bic NVARCHAR(64),
    beneficiary_bank NVARCHAR(512),
    rail NVARCHAR(128),
    amount NUMERIC(20, 2),
    currency NVARCHAR(16),
    updated_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_tsp_uetr' AND object_id = OBJECT_ID(N'transaction_settlement_parties'))
    CREATE INDEX idx_tsp_uetr ON transaction_settlement_parties (uetr);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_tsp_sender_bic' AND object_id = OBJECT_ID(N'transaction_settlement_parties'))
    CREATE INDEX idx_tsp_sender_bic ON transaction_settlement_parties (sender_bic);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_tsp_receiver_bic' AND object_id = OBJECT_ID(N'transaction_settlement_parties'))
    CREATE INDEX idx_tsp_receiver_bic ON transaction_settlement_parties (receiver_bic);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_tsp_beneficiary_account' AND object_id = OBJECT_ID(N'transaction_settlement_parties'))
    CREATE INDEX idx_tsp_beneficiary_account ON transaction_settlement_parties (beneficiary_account);

IF OBJECT_ID(N'transaction_payment_references', N'U') IS NULL
CREATE TABLE transaction_payment_references (
    kore_id NVARCHAR(450) PRIMARY KEY REFERENCES transactions (kore_id) ON DELETE CASCADE,
    transaction_reference NVARCHAR(450),
    end_to_end_id NVARCHAR(450),
    payment_reference NVARCHAR(450),
    reference_line NVARCHAR(MAX),
    remittance_info NVARCHAR(MAX),
    runbook_id NVARCHAR(256),
    purpose_code NVARCHAR(64),
    gfo_protocol NVARCHAR(128),
    settlement NVARCHAR(128),
    correlation_id NVARCHAR(256),
    payment_key NVARCHAR(450),
    label NVARCHAR(512),
    updated_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_tpr_transaction_reference' AND object_id = OBJECT_ID(N'transaction_payment_references'))
    CREATE INDEX idx_tpr_transaction_reference ON transaction_payment_references (transaction_reference);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_tpr_correlation_id' AND object_id = OBJECT_ID(N'transaction_payment_references'))
    CREATE INDEX idx_tpr_correlation_id ON transaction_payment_references (correlation_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_tpr_payment_key' AND object_id = OBJECT_ID(N'transaction_payment_references'))
    CREATE INDEX idx_tpr_payment_key ON transaction_payment_references (payment_key);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_tpr_runbook_id' AND object_id = OBJECT_ID(N'transaction_payment_references'))
    CREATE INDEX idx_tpr_runbook_id ON transaction_payment_references (runbook_id);
"""

DEFAULT_RAILS = (
    "SWIFT",
    "SWIFT_PACS008",
    "FEDWIRE",
    "ACH",
    "SEPA",
    "RTGS",
    "CHAPS",
    "TARGET2",
    "CITICONNECT",
)

CITIBANK_PACS008_SERVICE = "citibank-pacs008-sovereign-stack"
MORGAN_STANLEY_PACS008_SERVICE = "morgan-stanley-pacs008-sovereign-stack"

# Canonical Azure SQL targets (was: the retired korenetprog Azure PG server).
KORENET_SQL_HOST = os.environ.get(
    "KORENET_SQL_SERVER", "korenet-sql-san-prod.database.windows.net"
)
KORENET_SQL_DATABASE_DEFAULT = "KoreNetProd"

_SQL_TOKEN_SCOPE = "https://database.windows.net/.default"
_SQL_COPT_SS_ACCESS_TOKEN = 1256  # SQL_COPT_SS_ACCESS_TOKEN (ODBC attestation attr)

# Backwards-compatible name kept for callers that referenced the PG host const.
KORENET_PROG_HOST = KORENET_SQL_HOST

# Connection string env precedence. POSTGRES_CONNECTION_STRING is NOT read —
# PostgreSQL has been retired. KORENET_PG_CONNECTION_STRING is read only as a
# DEPRECATED last-resort alias (see _DEPRECATED_SQL_CONNSTRING_ENV_KEYS).
_SQL_CONNSTRING_ENV_KEYS = (
    "KORENET_SQL_CONNECTION_STRING",
    "SQL_CONNECTION_STRING",
    "ConnectionStrings__SqlConnection",
    "ConnectionStrings__FabricSqlDb",
    "ConnectionStrings__KoreNetDb",
)

_LEGACY_PG_HOST_MARKERS = (
    "pgbouncer",
    "postgres-primary",
    "korenet-onboarding-pg",
    "pg-korenet-edge-",
    "postgres.database.azure.com",
)

# Deprecated legacy env name. Some deployments re-pointed the PG-named secret
# at the Azure SQL connection string; honour it ONLY when the value is SQL
# Server shaped, and warn so operators rename it to
# KORENET_SQL_CONNECTION_STRING. A PostgreSQL-shaped value is never used.
_DEPRECATED_SQL_CONNSTRING_ENV_KEYS = ("KORENET_PG_CONNECTION_STRING",)

_SQL_SERVER_CONNSTRING_KEYS = (
    "server",
    "data source",
    "addr",
    "address",
    "network address",
)

_DEPRECATION_LOGGED: set[str] = set()

_TOKEN_PROVIDER = None


def _token_provider():
    """Lazy-initialised Entra token provider (azure-identity), cached module-wide."""
    global _TOKEN_PROVIDER
    if _TOKEN_PROVIDER is None:
        _TOKEN_PROVIDER = _SqlTokenProvider()
    return _TOKEN_PROVIDER


class _SqlTokenProvider:
    """Caches Entra access tokens for the Azure SQL database resource."""

    def __init__(self) -> None:
        self._credential = None
        self._token_struct: bytes = b""
        self._expires_on: float = 0.0

    def token_struct(self) -> bytes:
        now = time.time()
        if self._token_struct and now < self._expires_on - 300:
            return self._token_struct
        if self._credential is None:
            from azure.identity import DefaultAzureCredential

            # On workload-identity pods, ambient AZURE_CLIENT_ID/SECRET pairs can
            # point at identities that cannot use client secrets — exclude the
            # environment credential so the chain reaches workload identity.
            kwargs = (
                {"exclude_environment_credential": True}
                if os.environ.get("AZURE_FEDERATED_TOKEN_FILE")
                else {}
            )
            self._credential = DefaultAzureCredential(**kwargs)
        token = self._credential.get_token(_SQL_TOKEN_SCOPE)
        raw = token.token.encode("utf-16-le")
        self._token_struct = struct.pack(f"<I{len(raw)}s", len(raw), raw)
        self._expires_on = float(token.expires_on)
        return self._token_struct


def normalize_sql_host(host: str) -> str:
    """Route legacy in-cluster or retired PG hosts to the Azure SQL server."""
    h = (host or "").strip()
    if not h:
        return KORENET_SQL_HOST
    hl = h.lower()
    if hl == KORENET_SQL_HOST.lower():
        return KORENET_SQL_HOST
    if hl in ("localhost", "127.0.0.1", "postgres", "postgresql"):
        return KORENET_SQL_HOST
    if any(marker in hl for marker in _LEGACY_PG_HOST_MARKERS):
        return KORENET_SQL_HOST
    if re.match(r"^10\.\d{1,3}\.\d{1,3}\.\d{1,3}$", h):
        return KORENET_SQL_HOST
    if hl.startswith("172.") or hl.startswith("192.168."):
        return KORENET_SQL_HOST
    return h


def is_sql_server_connection_string(raw: str) -> bool:
    """True when *raw* is an Azure SQL / SQL Server connection string.

    Accepts ADO/ODBC key=value strings carrying a server key (``Server=`` /
    ``Data Source=`` / ``Address=``) and ``mssql://`` / ``sqlserver://`` /
    ``jdbc:sqlserver://`` URLs. Rejects PostgreSQL URLs, PG-driver-style
    ``Host=``/``Username=`` strings and any retired PG host marker.
    """
    value = (raw or "").strip()
    if not value:
        return False
    lowered = value.lower()
    if "postgres" in lowered or any(m in lowered for m in _LEGACY_PG_HOST_MARKERS):
        return False
    if lowered.startswith(("mssql://", "sqlserver://", "jdbc:sqlserver://")):
        return True
    keys = {
        pair.partition("=")[0].strip().lower()
        for pair in value.split(";")
        if "=" in pair
    }
    if "host" in keys or "username" in keys:
        return False
    return bool(keys.intersection(_SQL_SERVER_CONNSTRING_KEYS))


def _warn_deprecated_env_once(key: str, message: str) -> None:
    if key in _DEPRECATION_LOGGED:
        return
    _DEPRECATION_LOGGED.add(key)
    _log.warning(message, key)


def _deprecated_sql_connection_string() -> str:
    """Last-resort read of the DEPRECATED ``KORENET_PG_CONNECTION_STRING`` name.

    Returned only when the value is SQL Server shaped (the secret was re-pointed
    at Azure SQL); PostgreSQL-shaped values are ignored so callers fail closed.
    """
    for key in _DEPRECATED_SQL_CONNSTRING_ENV_KEYS:
        value = os.environ.get(key, "").strip()
        if not value:
            continue
        if is_sql_server_connection_string(value):
            _warn_deprecated_env_once(
                key,
                "%s is DEPRECATED; it holds an Azure SQL connection string and is "
                "honoured as a fallback — rename it to KORENET_SQL_CONNECTION_STRING",
            )
            return value
        _warn_deprecated_env_once(
            key,
            "%s is set but is not an Azure SQL / SQL Server connection string; "
            "ignored (PostgreSQL is retired — set KORENET_SQL_CONNECTION_STRING)",
        )
    return ""


def resolve_sql_connection_string() -> str:
    """Resolve the canonical SQL connection string from the environment.

    Precedence: KORENET_SQL_CONNECTION_STRING -> SQL_CONNECTION_STRING ->
    ConnectionStrings__SqlConnection / ConnectionStrings__FabricSqlDb /
    ConnectionStrings__KoreNetDb -> SQL_SERVER + SQL_DATABASE pair ->
    KORENET_PG_CONNECTION_STRING (DEPRECATED; SQL Server shaped values only).
    Returns "" when nothing is configured (callers fail closed).
    """
    for key in _SQL_CONNSTRING_ENV_KEYS:
        value = os.environ.get(key, "").strip()
        if value:
            return value
    server = os.environ.get("SQL_SERVER", "").strip()
    if not server:
        return _deprecated_sql_connection_string()
    database = (
        os.environ.get("SQL_DATABASE", "").strip() or KORENET_SQL_DATABASE_DEFAULT
    )
    host = server
    if not host.lower().startswith("tcp:"):
        host = f"tcp:{host}"
    if "," not in host:
        host = f"{host},1433"
    parts = [
        f"Server={host}",
        f"Database={database}",
        "Encrypt=yes",
    ]
    user = (
        os.environ.get("SQL_USER", "").strip() or os.environ.get("SQL_UID", "").strip()
    )
    password = (
        os.environ.get("SQL_PASSWORD", "").strip()
        or os.environ.get("SQL_PWD", "").strip()
    )
    if user:
        parts.append(f"User Id={user}")
        if password:
            parts.append(f"Password={password}")
    else:
        # Entra auth via token provider (azure-identity) unless overridden.
        auth = os.environ.get("SQL_AUTHENTICATION", "").strip()
        if auth:
            parts.append(f"Authentication={auth}")
    return ";".join(parts)


def normalize_sql_connection_string(raw: str, *, database: str | None = None) -> str:
    """Normalize any supported SQL connstring into canonical ADO form."""
    kwargs = parse_sql_connect_kwargs(raw, database=database)
    host = kwargs.get("host", "")
    port = kwargs.get("port") or "1433"
    server = host
    if server and not server.lower().startswith("tcp:"):
        server = f"tcp:{server}"
    if server and "," not in server:
        server = f"{server},{port}"
    dbname = kwargs.get("database") or database or KORENET_SQL_DATABASE_DEFAULT
    parts = [f"Server={server}", f"Database={dbname}"]
    if kwargs.get("uid"):
        parts.append(f"User Id={kwargs['uid']}")
        if kwargs.get("password"):
            parts.append(f"Password={kwargs['password']}")
    if kwargs.get("authentication"):
        parts.append(f"Authentication={kwargs['authentication']}")
    if (kwargs.get("encrypt") or "yes").lower() not in ("no", "false", "disable"):
        parts.append("Encrypt=yes")
    else:
        parts.append("Encrypt=no")
    return ";".join(parts)


def sync_ledger_database_name() -> str:
    """Database hosting uetr_sync_ledger and related gate tables.

    With PostgreSQL retired the gate tables live on the shared Azure SQL
    database; KORENET_SYNC_LEDGER_DB / KORENET_DB_PERSISTENCE still override for
    deployments that keep them on a separate database.
    """
    return (
        os.environ.get("KORENET_SYNC_LEDGER_DB", "").strip()
        or os.environ.get("KORENET_DB_PERSISTENCE", "").strip()
        or KORENET_SQL_DATABASE_DEFAULT
    )


def parse_sql_connect_kwargs(
    raw: str, *, database: str | None = None
) -> dict[str, str]:
    """Parse ADO-style / URL / ODBC SQL connection strings into normalized kwargs.

    Returns keys: host, port, database, uid, password, authentication, encrypt,
    trust_server_certificate, driver.
    """
    raw = (raw or "").strip()
    params: dict[str, str] = {}
    if raw.startswith(("postgres://", "postgresql://")):
        raise ValueError(
            "PostgreSQL connection strings are retired; supply an ADO/ODBC "
            "SQL Server connection string (Server=tcp:host,1433;Database=...)"
        )
    if raw.startswith(("mssql://", "sqlserver://", "jdbc:sqlserver://")):
        from urllib.parse import parse_qs, unquote, urlparse

        cleaned = raw.replace("jdbc:sqlserver://", "sqlserver://", 1)
        parsed = urlparse(cleaned)
        if parsed.hostname:
            params["host"] = parsed.hostname
        params["port"] = str(parsed.port or 1433)
        if parsed.username:
            params["uid"] = unquote(parsed.username)
        if parsed.password is not None:
            params["password"] = unquote(parsed.password)
        path_db = (parsed.path or "").lstrip("/").split("/")[0]
        if path_db:
            params["database"] = path_db
        qs = parse_qs(parsed.query)
        for key, target in (
            ("authentication", "authentication"),
            ("encrypt", "encrypt"),
        ):
            if qs.get(key):
                params[target] = qs[key][0]
    else:
        for pair in raw.split(";"):
            pair = pair.strip()
            if not pair or "=" not in pair:
                continue
            key, _, value = pair.partition("=")
            key = key.strip().lower()
            value = value.strip()
            if key in (
                "server",
                "host",
                "data source",
                "addr",
                "address",
                "network address",
            ):
                server_value = value
                if server_value.lower().startswith("tcp:"):
                    server_value = server_value[4:]
                if "," in server_value:
                    host_part, _, port_part = server_value.partition(",")
                    params["host"] = host_part.strip()
                    if port_part.strip():
                        params["port"] = port_part.strip()
                elif ":" in server_value and server_value.count(":") == 1:
                    host_part, _, port_part = server_value.partition(":")
                    params["host"] = host_part.strip()
                    if port_part.strip():
                        params["port"] = port_part.strip()
                else:
                    params["host"] = server_value
            elif key in ("database", "initial catalog"):
                params["database"] = value
            elif key in ("user id", "uid", "user", "username"):
                params["uid"] = value
            elif key in ("password", "pwd"):
                params["password"] = value
            elif key == "authentication":
                params["authentication"] = value
            elif key == "encrypt":
                params["encrypt"] = value
            elif key in ("trustservercertificate", "trust server certificate"):
                params["trust_server_certificate"] = value
            elif key == "driver":
                params["driver"] = value.strip("{}")
            elif key == "port":
                params["port"] = value
    if database:
        params["database"] = database
    params["host"] = normalize_sql_host(params.get("host", ""))
    params.setdefault("port", "1433")
    params.setdefault("database", database or KORENET_SQL_DATABASE_DEFAULT)
    return params


def format_ado_sql_connection_string(raw: str, *, database: str | None = None) -> str:
    """Rebuild a canonical ADO.NET SQL connection string (K8s secrets / .NET)."""
    return normalize_sql_connection_string(raw, database=database)


def format_pyodbc_connstr(raw: str, *, database: str | None = None) -> str:
    """Convert any supported connection string into a pyodbc ODBC connstr."""
    kwargs = parse_sql_connect_kwargs(raw, database=database)
    host = kwargs.get("host") or KORENET_SQL_HOST
    port = kwargs.get("port") or "1433"
    server = f"tcp:{host},{port}" if not host.lower().startswith("tcp:") else host
    if not server.lower().startswith("tcp:"):
        server = f"tcp:{server}"
    if "," not in server:
        server = f"{server},{port}"
    driver = kwargs.get("driver") or os.environ.get(
        "KORENET_SQL_ODBC_DRIVER", "ODBC Driver 18 for SQL Server"
    )
    parts = [
        f"DRIVER={{{driver}}}",
        f"SERVER={server}",
        f"DATABASE={kwargs.get('database') or database or KORENET_SQL_DATABASE_DEFAULT}",
    ]
    authentication = (kwargs.get("authentication") or "").strip()
    auth_norm = re.sub(r"[\s_-]+", "", authentication).lower()
    if kwargs.get("uid"):
        parts.append(f"UID={kwargs['uid']}")
        if kwargs.get("password") is not None:
            parts.append(f"PWD={kwargs.get('password') or ''}")
        # ServicePrincipal maps onto UID/PWD (client id / secret) per ADO rules.
        if auth_norm in (
            "activedirectoryserviceprincipal",
            "activedirectorypassword",
            "sqlpassword",
        ):
            parts.append(f"Authentication={authentication.replace(' ', '')}")
    elif auth_norm in ("activedirectoryinteractive", "activedirectorymsiclientid"):
        parts.append(f"Authentication={authentication.replace(' ', '')}")
    if (kwargs.get("trust_server_certificate") or "").lower() in ("yes", "true", "1"):
        parts.append("TrustServerCertificate=yes")
    encrypt = (kwargs.get("encrypt") or "yes").lower()
    parts.append(
        "Encrypt=no" if encrypt in ("no", "false", "disable") else "Encrypt=yes"
    )
    parts.append("Connection Timeout=15")
    return ";".join(parts)


def _sql_connect_uses_token(raw: str) -> bool:
    """True when the connstring requires an Entra access token (attr 1256)."""
    kwargs = parse_sql_connect_kwargs(raw)
    if kwargs.get("uid"):
        return False
    auth = re.sub(r"[\s_-]+", "", (kwargs.get("authentication") or "").lower())
    token_auth = {
        "activedirectorymsi",
        "activedirectorymanagedidentity",
        "activedirectorydefault",
        "activedirectoryintegrated",
        "activedirectorymsiclientid",
        "",
    }
    if auth in ("activedirectoryinteractive", "activedirectorydevicecode"):
        return False
    return auth in token_auth


def pyodbc_connect(
    raw: str, *, database: str | None = None, timeout: int | None = None
):
    """Open a pyodbc connection using ADO-safe connection-string parsing.

    ADO-style strings (``Server=tcp:host,1433;Database=db;User Id=..;Password=..``)
    are converted to an ODBC connstr. When no SQL credentials are present (or
    ``Authentication=Active Directory *`` demands a token), an Entra access
    token is attached via ``SQL_COPT_SS_ACCESS_TOKEN`` (attribute 1256) using
    azure-identity — fail-closed when neither works.

    When a workload-identity token file is projected into the pod
    (``AZURE_FEDERATED_TOKEN_FILE``), embedded UID/PWD/Authentication are
    stripped so the managed-identity token path wins — SPN-secret logins
    are not attempted where a projected identity exists.
    """
    import pyodbc

    if os.environ.get("AZURE_FEDERATED_TOKEN_FILE"):
        raw = format_pyodbc_connstr(raw, database=database)
        raw = re.sub(
            r"(?i)\b(UID|User Id|PWD|Password|Authentication)\s*=[^;]*;?",
            "",
            raw,
        ).rstrip(";")
    connstr = format_pyodbc_connstr(raw, database=database)
    try:
        connect_timeout = max(
            1,
            int(
                timeout
                if timeout is not None
                else os.environ.get("KORENET_SQL_CONNECT_TIMEOUT", "10")
            ),
        )
    except (TypeError, ValueError):
        connect_timeout = 10
    attrs = None
    if _sql_connect_uses_token(raw):
        try:
            attrs = {_SQL_COPT_SS_ACCESS_TOKEN: _token_provider().token_struct()}
        except ImportError as exc:
            raise RuntimeError(
                "pyodbc_connect: SQL connection requires Entra token auth but "
                "azure-identity is not installed and the connection string "
                "carries no SQL credentials (fail-closed)"
            ) from exc
    conn = pyodbc.connect(
        connstr,
        timeout=connect_timeout,
        autocommit=False,
        attrs_before=attrs,
    )
    # Bound statement execution: without a query timeout a blocked query
    # holds its worker thread indefinitely under lock contention, starving
    # the asyncio executor and hanging /readyz + /status.
    try:
        conn.timeout = max(1, int(os.environ.get("KORENET_SQL_QUERY_TIMEOUT", "60")))
    except (TypeError, ValueError):
        conn.timeout = 60
    return conn


def seed_service_sync_gates_sql(
    service_name: str, rails: tuple[str, ...] = DEFAULT_RAILS
) -> list[tuple[str, tuple]]:
    """Return (sql, params) pairs to seed *unverified* sync gate state.

    W20-BOOL truthNote: this seed previously minted 'SYNCED' uetr rows,
    uv 'PENDING', is_synced=1 on every rail, and drift_score/unreconciled_
    count 0/0 — i.e. every service read as fully synced/reconciled with
    zero evidence (PG twin fixed in W19-MICRO). Seeds now write the
    fail-closed labels: 'UNVERIFIED' sync_state, is_synced=0, NULL drift
    (= never measured). Real sync writers may still set SYNCED/1/drift
    values when they have evidence.
    """
    statements: list[tuple[str, tuple]] = []
    statements.append(
        (
            "DELETE FROM uetr_sync_ledger WHERE service_name = ?",
            (service_name,),
        )
    )
    statements.append(
        (
            "DELETE FROM uv_sync_ledger WHERE service_name = ?",
            (service_name,),
        )
    )
    statements.append(
        (
            "DELETE FROM rail_sync_ledger WHERE service_name = ?",
            (service_name,),
        )
    )
    statements.append(
        (
            "DELETE FROM ledger_sync_status WHERE service_name = ?",
            (service_name,),
        )
    )
    for _ in range(3):
        statements.append(
            (
                """INSERT INTO uetr_sync_ledger
                   (service_name, uetr, sync_status, correlation_id, updated_at)
                   VALUES (?, ?, 'UNVERIFIED', ?, SYSUTCDATETIME())""",
                (service_name, f"BOOT-{service_name}", f"SEED-{service_name}"),
            )
        )
    for _ in range(3):
        statements.append(
            (
                """INSERT INTO uv_sync_ledger
                   (service_name, current_state, updated_at)
                   VALUES (?, 'UNVERIFIED', SYSUTCDATETIME())""",
                (service_name,),
            )
        )
    for rail in rails:
        statements.append(
            (
                """MERGE rail_sync_ledger WITH (HOLDLOCK) AS target
                   USING (SELECT ? AS service_name, ? AS rail_name) AS source
                      ON target.service_name = source.service_name
                     AND target.rail_name = source.rail_name
                   WHEN MATCHED THEN
                       UPDATE SET is_synced = 0, updated_at = SYSUTCDATETIME()
                   WHEN NOT MATCHED THEN
                       INSERT (service_name, rail_name, is_synced, last_ack_at, updated_at)
                       VALUES (source.service_name, source.rail_name, 0,
                               NULL, SYSUTCDATETIME());""",
                (service_name, rail),
            )
        )
    statements.append(
        (
            # W20-BOOL: NULL drift = never measured (was fabricated 0/0).
            """INSERT INTO ledger_sync_status
               (service_name, drift_score, unreconciled_count, last_reconciled_at, updated_at)
               VALUES (?, NULL, NULL, NULL, SYSUTCDATETIME())""",
            (service_name,),
        )
    )
    return statements


class UndefinedTableError(Exception):
    """SQLSTATE 42S02 — table/view not found (legacy UndefinedTableError parity)."""


def _retranslate_error(exc: Exception):
    if exc.args and str(exc.args[0]).strip() == "42S02":
        return UndefinedTableError(str(exc))
    return exc


# Azure SQL transient faults — worth a bounded retry rather than failing the
# domain: 10928/10929 resource-governance limits, 40613 database unavailable,
# 40197/40501 service errors, 40143 connection dropped, HYT00 login timeout.
_TRANSIENT_SQLSTATES = {"HYT00", "HYT01", "HY000", "08S01"}
_TRANSIENT_NATIVE = (10928, 10929, 40613, 40197, 40501, 40143, 233)


def _is_transient(exc: Exception) -> bool:
    sqlstate = str(exc.args[0]).strip() if exc.args else ""
    if sqlstate == "HY000":
        return any(
            f"({n})" in str(exc) or f" {n} " in str(exc) for n in _TRANSIENT_NATIVE
        )
    return sqlstate in _TRANSIENT_SQLSTATES


async def _run_with_retry(fn, *, attempts: int = 4):
    import asyncio
    import random

    for attempt in range(attempts):
        try:
            # pyodbc is synchronous — run blocking work off the event loop so
            # health probes keep responding while SQL waits on contention.
            return await asyncio.to_thread(fn)
        except Exception as exc:
            if attempt == attempts - 1 or not _is_transient(exc):
                raise
            await asyncio.sleep(min(2**attempt, 8) + random.random())


class _AsyncSqlConn:
    """Async adapter (legacy async-driver call surface) over a pyodbc connection.

    Preserves the ``fetch``/``fetchval``/``execute``/``executemany``/
    ``transaction()``/``close`` surface that ported callers used. Positional
    ``$n`` parameters are translated to ``?``. Rows are returned as dicts so
    ``row["col"]`` keeps working.
    """

    _param_re = re.compile(r"\$(\d+)")

    def __init__(self, conn):
        self._conn = conn
        self._tx_depth = 0

    @classmethod
    def _tsql(cls, sql: str, params) -> tuple[str, tuple]:
        # Reorder params when $n indices are out of order or repeated.
        order = [int(m) for m in cls._param_re.findall(sql)]
        sql_t = cls._param_re.sub("?", sql)
        if params and order and order != list(range(1, len(params) + 1)):
            params = tuple(params[i - 1] for i in order)
        return sql_t, tuple(params)

    @staticmethod
    def _rows(cursor) -> list[dict]:
        cols = [d[0] for d in cursor.description] if cursor.description else []
        return [dict(zip(cols, r)) for r in cursor.fetchall()]

    async def fetch(self, sql: str, *params) -> list[dict]:
        sql_t, p = self._tsql(sql, params)

        def _do():
            cur = self._conn.cursor()
            try:
                cur.execute(sql_t, p)
                rows = self._rows(cur)
                # autocommit=False opens an implicit transaction on every
                # statement — clear it so reads don't leave the session
                # sleeping with an open transaction (fleet contention audit).
                if self._tx_depth == 0:
                    self._conn.rollback()
                return rows
            except Exception:
                if self._tx_depth == 0:
                    try:
                        self._conn.rollback()
                    except Exception:
                        pass
                raise
            finally:
                cur.close()

        try:
            return await _run_with_retry(_do)
        except Exception as exc:
            raise _retranslate_error(exc)

    async def fetchval(self, sql: str, *params):
        sql_t, p = self._tsql(sql, params)

        def _do():
            cur = self._conn.cursor()
            try:
                cur.execute(sql_t, p)
                row = cur.fetchone()
                if self._tx_depth == 0:
                    self._conn.rollback()
                return row[0] if row else None
            except Exception:
                if self._tx_depth == 0:
                    try:
                        self._conn.rollback()
                    except Exception:
                        pass
                raise
            finally:
                cur.close()

        try:
            return await _run_with_retry(_do)
        except Exception as exc:
            raise _retranslate_error(exc)

    async def fetchrow(self, sql: str, *params):
        rows = await self.fetch(sql, *params)
        return rows[0] if rows else None

    async def execute(self, sql: str, *params) -> str:
        sql_t, p = self._tsql(sql, params)

        def _do():
            cur = self._conn.cursor()
            try:
                cur.execute(sql_t, p)
                # autocommit=False: commit immediately when not inside an
                # explicit transaction() block, otherwise writes roll back on
                # close() and never persist.
                if self._tx_depth == 0:
                    self._conn.commit()
                return f"UPDATE {cur.rowcount}"
            except Exception:
                if self._tx_depth == 0:
                    self._conn.rollback()
                raise
            finally:
                cur.close()

        try:
            return await _run_with_retry(_do)
        except Exception as exc:
            raise _retranslate_error(exc)

    async def executemany(self, sql: str, rows) -> None:
        rows = list(rows)
        if not rows:
            return
        sql_t, _ = self._tsql(sql, ())

        def _do():
            cur = self._conn.cursor()
            try:
                cur.executemany(sql_t, list(rows))
                if self._tx_depth == 0:
                    self._conn.commit()
            except Exception:
                if self._tx_depth == 0:
                    self._conn.rollback()
                raise
            finally:
                cur.close()

        try:
            await _run_with_retry(_do)
        except Exception as exc:
            raise _retranslate_error(exc)

    def transaction(self):
        return _AsyncTxn(self)

    async def close(self) -> None:
        import asyncio

        await asyncio.to_thread(self._conn.close)


class _AsyncTxn:
    """Minimal async ``conn.transaction()`` stand-in over pyodbc."""

    def __init__(self, wrapper: _AsyncSqlConn):
        self._wrapper = wrapper

    async def __aenter__(self):
        self._wrapper._tx_depth += 1
        return self._wrapper

    async def __aexit__(self, exc_type, exc, tb):
        import asyncio

        self._wrapper._tx_depth = max(0, self._wrapper._tx_depth - 1)
        if exc_type is None:
            await asyncio.to_thread(self._wrapper._conn.commit)
        else:
            await asyncio.to_thread(self._wrapper._conn.rollback)
        return False


async def sql_connect(raw: str, *, database: str | None = None, timeout: float = 60.0):
    """Compatibility shim: async call surface backed by pyodbc.

    Returns an :class:`_AsyncSqlConn` — an async wrapper with
    ``fetch``/``fetchval``/``execute``/``executemany``/``transaction()`` so
    ported callers keep working. ``$n`` params are translated to ``?``.
    """
    conn = await _run_with_retry(lambda: pyodbc_connect(raw, database=database))
    return _AsyncSqlConn(conn)


# Back-compat alias — superseded name kept for any out-of-tree caller.
asyncpg_connect = sql_connect


def seed_service_uetr_sql(
    service_name: str,
    uetr: str,
    *,
    correlation_id: str | None = None,
    rails: tuple[str, ...] = DEFAULT_RAILS,
) -> list[tuple[str, tuple]]:
    """Seed unverified sync gates including the payment UETR row.

    W20-BOOL: the UETR row was hardcoded 'SYNCED' — a sync claim with no
    rail evidence; now 'UNVERIFIED' like the rest of the seed.
    """
    statements = seed_service_sync_gates_sql(service_name, rails=rails)
    cid = correlation_id or f"UETR-SEED-{service_name}"
    statements.append(
        (
            """INSERT INTO uetr_sync_ledger
               (service_name, uetr, sync_status, correlation_id, updated_at)
               VALUES (?, ?, 'UNVERIFIED', ?, SYSUTCDATETIME())""",
            (service_name, uetr, cid),
        )
    )
    return statements


# ---------------------------------------------------------------------------
# Backwards-compatible aliases (PostgreSQL-era names kept so existing callers
# keep resolving while their own modules are ported to pyodbc).
# ---------------------------------------------------------------------------
normalize_pg_host = normalize_sql_host
normalize_pg_connection_string = normalize_sql_connection_string
normalize_pg_dsn = format_pyodbc_connstr
format_ado_pg_connection_string = format_ado_sql_connection_string
parse_pg_connect_kwargs = parse_sql_connect_kwargs
psycopg2_connect = pyodbc_connect
