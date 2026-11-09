using System.Data;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;

namespace Fabric.LedgerApi.Services;

public static class FabricLedgerSchemaInitializer
{
    public static async Task InitializeAsync(FabricDbContext db, CancellationToken ct = default)
    {
        if (db.Database.ProviderName == "Microsoft.EntityFrameworkCore.InMemory")
        {
            return;
        }

        const string sql =
            """
            IF SCHEMA_ID(N'fabric') IS NULL EXEC(N'CREATE SCHEMA [fabric];');
            IF OBJECT_ID(N'fabric.fabric_ledger_entries') IS NULL
            CREATE TABLE fabric.fabric_ledger_entries (
                id uniqueidentifier PRIMARY KEY,
                entry_id nvarchar(100) NOT NULL,
                entry_type nvarchar(100) NOT NULL,
                account_id nvarchar(200) NOT NULL,
                amount numeric(28,10) NOT NULL,
                currency nvarchar(3) NOT NULL,
                debit_account nvarchar(200) NOT NULL,
                credit_account nvarchar(200) NOT NULL,
                reference nvarchar(200) NOT NULL,
                description nvarchar(1000),
                ledger_hash nvarchar(64) NOT NULL,
                idempotency_key nvarchar(200) NOT NULL,
                payload_hash nvarchar(64) NOT NULL,
                correlation_id uniqueidentifier NOT NULL,
                execution_mode nvarchar(20) NOT NULL,
                metadata_json nvarchar(max) NOT NULL DEFAULT '{}',
                created_at datetime2 NOT NULL
            );
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_fabric_ledger_entries_entry_id' AND object_id = OBJECT_ID('fabric.fabric_ledger_entries'))
            CREATE UNIQUE INDEX ix_fabric_ledger_entries_entry_id ON fabric.fabric_ledger_entries(entry_id);
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_fabric_ledger_entries_idempotency_key' AND object_id = OBJECT_ID('fabric.fabric_ledger_entries'))
            CREATE UNIQUE INDEX ix_fabric_ledger_entries_idempotency_key ON fabric.fabric_ledger_entries(idempotency_key);
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_fabric_ledger_entries_account_created' AND object_id = OBJECT_ID('fabric.fabric_ledger_entries'))
            CREATE INDEX ix_fabric_ledger_entries_account_created ON fabric.fabric_ledger_entries(account_id, created_at);

            IF OBJECT_ID(N'fabric.fabric_ledger_transactions') IS NULL
            CREATE TABLE fabric.fabric_ledger_transactions (
                id uniqueidentifier PRIMARY KEY,
                log_id nvarchar(100) NOT NULL,
                transaction_id nvarchar(200) NOT NULL,
                transaction_type nvarchar(100) NOT NULL,
                source_account nvarchar(200) NOT NULL,
                destination_account nvarchar(200) NOT NULL,
                amount numeric(28,10) NOT NULL,
                currency nvarchar(3) NOT NULL,
                status nvarchar(50) NOT NULL,
                transaction_hash nvarchar(64) NOT NULL,
                idempotency_key nvarchar(200) NOT NULL,
                payload_hash nvarchar(64) NOT NULL,
                correlation_id uniqueidentifier NOT NULL,
                execution_mode nvarchar(20) NOT NULL,
                metadata_json nvarchar(max) NOT NULL DEFAULT '{}',
                created_at datetime2 NOT NULL
            );
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_fabric_ledger_transactions_log_id' AND object_id = OBJECT_ID('fabric.fabric_ledger_transactions'))
            CREATE UNIQUE INDEX ix_fabric_ledger_transactions_log_id ON fabric.fabric_ledger_transactions(log_id);
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_fabric_ledger_transactions_idempotency_key' AND object_id = OBJECT_ID('fabric.fabric_ledger_transactions'))
            CREATE UNIQUE INDEX ix_fabric_ledger_transactions_idempotency_key ON fabric.fabric_ledger_transactions(idempotency_key);
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_fabric_ledger_transactions_transaction_created' AND object_id = OBJECT_ID('fabric.fabric_ledger_transactions'))
            CREATE INDEX ix_fabric_ledger_transactions_transaction_created ON fabric.fabric_ledger_transactions(transaction_id, created_at);

            IF OBJECT_ID(N'fabric.fabric_ledger_audit_entries') IS NULL
            CREATE TABLE fabric.fabric_ledger_audit_entries (
                id uniqueidentifier PRIMARY KEY,
                audit_id nvarchar(100) NOT NULL,
                action nvarchar(100) NOT NULL,
                actor_id nvarchar(200) NOT NULL,
                resource_type nvarchar(100) NOT NULL,
                resource_id nvarchar(200) NOT NULL,
                old_value nvarchar(max),
                new_value nvarchar(max),
                ip_address nvarchar(100),
                audit_hash nvarchar(64) NOT NULL,
                idempotency_key nvarchar(200) NOT NULL,
                payload_hash nvarchar(64) NOT NULL,
                correlation_id uniqueidentifier NOT NULL,
                execution_mode nvarchar(20) NOT NULL,
                context_json nvarchar(max) NOT NULL DEFAULT '{}',
                created_at datetime2 NOT NULL
            );
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_fabric_ledger_audit_entries_audit_id' AND object_id = OBJECT_ID('fabric.fabric_ledger_audit_entries'))
            CREATE UNIQUE INDEX ix_fabric_ledger_audit_entries_audit_id ON fabric.fabric_ledger_audit_entries(audit_id);
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_fabric_ledger_audit_entries_idempotency_key' AND object_id = OBJECT_ID('fabric.fabric_ledger_audit_entries'))
            CREATE UNIQUE INDEX ix_fabric_ledger_audit_entries_idempotency_key ON fabric.fabric_ledger_audit_entries(idempotency_key);
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_fabric_ledger_audit_entries_resource_created' AND object_id = OBJECT_ID('fabric.fabric_ledger_audit_entries'))
            CREATE INDEX ix_fabric_ledger_audit_entries_resource_created ON fabric.fabric_ledger_audit_entries(resource_type, resource_id, created_at);

            IF OBJECT_ID(N'fabric.fabric_ledger_reconciliations') IS NULL
            CREATE TABLE fabric.fabric_ledger_reconciliations (
                id uniqueidentifier PRIMARY KEY,
                reconciliation_id nvarchar(100) NOT NULL,
                source_ledger nvarchar(200) NOT NULL,
                target_ledger nvarchar(200) NOT NULL,
                window_start datetime2 NOT NULL,
                window_end datetime2 NOT NULL,
                matched_entries int NOT NULL,
                unmatched_entries int NOT NULL,
                discrepancies_json nvarchar(max) NOT NULL DEFAULT '[]',
                status nvarchar(50) NOT NULL,
                progress_percent int NOT NULL,
                idempotency_key nvarchar(200) NOT NULL,
                payload_hash nvarchar(64) NOT NULL,
                correlation_id uniqueidentifier NOT NULL,
                execution_mode nvarchar(20) NOT NULL,
                started_at datetime2 NOT NULL,
                completed_at datetime2
            );
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_fabric_ledger_reconciliations_reconciliation_id' AND object_id = OBJECT_ID('fabric.fabric_ledger_reconciliations'))
            CREATE UNIQUE INDEX ix_fabric_ledger_reconciliations_reconciliation_id ON fabric.fabric_ledger_reconciliations(reconciliation_id);
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_fabric_ledger_reconciliations_idempotency_key' AND object_id = OBJECT_ID('fabric.fabric_ledger_reconciliations'))
            CREATE UNIQUE INDEX ix_fabric_ledger_reconciliations_idempotency_key ON fabric.fabric_ledger_reconciliations(idempotency_key);
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_fabric_ledger_reconciliations_status_started' AND object_id = OBJECT_ID('fabric.fabric_ledger_reconciliations'))
            CREATE INDEX ix_fabric_ledger_reconciliations_status_started ON fabric.fabric_ledger_reconciliations(status, started_at);

            IF OBJECT_ID(N'fabric.fabric_institution_topologies') IS NULL
            CREATE TABLE fabric.fabric_institution_topologies (
                id uniqueidentifier PRIMARY KEY,
                institution_key nvarchar(64) NOT NULL,
                display_name nvarchar(200) NOT NULL,
                bic nvarchar(11),
                evidence_source nvarchar(1000) NOT NULL,
                identity_status nvarchar(40) NOT NULL,
                topology_registration_status nvarchar(40) NOT NULL,
                external_trust_status nvarchar(40) NOT NULL,
                credential_status nvarchar(40) NOT NULL,
                fabric_ledger_status nvarchar(40) NOT NULL,
                readiness_blocker nvarchar(1000),
                transaction_execution_enabled bit NOT NULL DEFAULT 0,
                execution_mode nvarchar(20) NOT NULL,
                created_at datetime2 NOT NULL,
                updated_at datetime2 NOT NULL
            );
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_fabric_institution_topologies_institution_key' AND object_id = OBJECT_ID('fabric.fabric_institution_topologies'))
            CREATE UNIQUE INDEX ix_fabric_institution_topologies_institution_key ON fabric.fabric_institution_topologies(institution_key);
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_fabric_institution_topologies_trust_ledger' AND object_id = OBJECT_ID('fabric.fabric_institution_topologies'))
            CREATE INDEX ix_fabric_institution_topologies_trust_ledger ON fabric.fabric_institution_topologies(external_trust_status, fabric_ledger_status);
            """;

        // One-time, idempotent copy of rows written by the dbo-mapped release (#8332) into fabric.
        // Rows whose id or unique business keys already exist in fabric are skipped (fabric wins).
        // Legacy dbo tables are left in place for audit; drop them manually after verification.
        const string migrateSql =
            """
            SET XACT_ABORT ON;
            BEGIN TRANSACTION;

            IF OBJECT_ID(N'dbo.fabric_ledger_entries', N'U') IS NOT NULL
            EXEC(N'
            INSERT INTO fabric.fabric_ledger_entries (id, entry_id, entry_type, account_id, amount, currency, debit_account, credit_account, reference, description, ledger_hash, idempotency_key, payload_hash, correlation_id, execution_mode, metadata_json, created_at)
            SELECT s.id, s.entry_id, s.entry_type, s.account_id, s.amount, s.currency, s.debit_account, s.credit_account, s.reference, s.description, s.ledger_hash, s.idempotency_key, s.payload_hash, s.correlation_id, s.execution_mode, s.metadata_json, s.created_at
            FROM dbo.fabric_ledger_entries s WITH (HOLDLOCK)
            WHERE NOT EXISTS (SELECT 1 FROM fabric.fabric_ledger_entries t WHERE t.id = s.id OR t.entry_id = s.entry_id OR t.idempotency_key = s.idempotency_key);');

            IF OBJECT_ID(N'dbo.fabric_ledger_transactions', N'U') IS NOT NULL
            EXEC(N'
            INSERT INTO fabric.fabric_ledger_transactions (id, log_id, transaction_id, transaction_type, source_account, destination_account, amount, currency, status, transaction_hash, idempotency_key, payload_hash, correlation_id, execution_mode, metadata_json, created_at)
            SELECT s.id, s.log_id, s.transaction_id, s.transaction_type, s.source_account, s.destination_account, s.amount, s.currency, s.status, s.transaction_hash, s.idempotency_key, s.payload_hash, s.correlation_id, s.execution_mode, s.metadata_json, s.created_at
            FROM dbo.fabric_ledger_transactions s WITH (HOLDLOCK)
            WHERE NOT EXISTS (SELECT 1 FROM fabric.fabric_ledger_transactions t WHERE t.id = s.id OR t.log_id = s.log_id OR t.idempotency_key = s.idempotency_key);');

            IF OBJECT_ID(N'dbo.fabric_ledger_audit_entries', N'U') IS NOT NULL
            EXEC(N'
            INSERT INTO fabric.fabric_ledger_audit_entries (id, audit_id, action, actor_id, resource_type, resource_id, old_value, new_value, ip_address, audit_hash, idempotency_key, payload_hash, correlation_id, execution_mode, context_json, created_at)
            SELECT s.id, s.audit_id, s.action, s.actor_id, s.resource_type, s.resource_id, s.old_value, s.new_value, s.ip_address, s.audit_hash, s.idempotency_key, s.payload_hash, s.correlation_id, s.execution_mode, s.context_json, s.created_at
            FROM dbo.fabric_ledger_audit_entries s WITH (HOLDLOCK)
            WHERE NOT EXISTS (SELECT 1 FROM fabric.fabric_ledger_audit_entries t WHERE t.id = s.id OR t.audit_id = s.audit_id OR t.idempotency_key = s.idempotency_key);');

            IF OBJECT_ID(N'dbo.fabric_ledger_reconciliations', N'U') IS NOT NULL
            EXEC(N'
            INSERT INTO fabric.fabric_ledger_reconciliations (id, reconciliation_id, source_ledger, target_ledger, window_start, window_end, matched_entries, unmatched_entries, discrepancies_json, status, progress_percent, idempotency_key, payload_hash, correlation_id, execution_mode, started_at, completed_at)
            SELECT s.id, s.reconciliation_id, s.source_ledger, s.target_ledger, s.window_start, s.window_end, s.matched_entries, s.unmatched_entries, s.discrepancies_json, s.status, s.progress_percent, s.idempotency_key, s.payload_hash, s.correlation_id, s.execution_mode, s.started_at, s.completed_at
            FROM dbo.fabric_ledger_reconciliations s WITH (HOLDLOCK)
            WHERE NOT EXISTS (SELECT 1 FROM fabric.fabric_ledger_reconciliations t WHERE t.id = s.id OR t.reconciliation_id = s.reconciliation_id OR t.idempotency_key = s.idempotency_key);');

            IF OBJECT_ID(N'dbo.fabric_institution_topologies', N'U') IS NOT NULL
            EXEC(N'
            INSERT INTO fabric.fabric_institution_topologies (id, institution_key, display_name, bic, evidence_source, identity_status, topology_registration_status, external_trust_status, credential_status, fabric_ledger_status, readiness_blocker, transaction_execution_enabled, execution_mode, created_at, updated_at)
            SELECT s.id, s.institution_key, s.display_name, s.bic, s.evidence_source, s.identity_status, s.topology_registration_status, s.external_trust_status, s.credential_status, s.fabric_ledger_status, s.readiness_blocker, s.transaction_execution_enabled, s.execution_mode, s.created_at, s.updated_at
            FROM dbo.fabric_institution_topologies s WITH (HOLDLOCK)
            WHERE NOT EXISTS (SELECT 1 FROM fabric.fabric_institution_topologies t WHERE t.id = s.id OR t.institution_key = s.institution_key);');

            COMMIT TRANSACTION;
            """;

        // ExecuteSqlRaw parses the SQL as a composite format string; run via raw command.
        var connection = db.Database.GetDbConnection();
        var wasClosed = connection.State != ConnectionState.Open;

        if (wasClosed)
        {
            await connection.OpenAsync(ct);
        }

        try
        {
            await using var command = connection.CreateCommand();
            command.CommandText = sql;
            await command.ExecuteNonQueryAsync(ct);

            await using var migrate = connection.CreateCommand();
            migrate.CommandText = migrateSql;
            await migrate.ExecuteNonQueryAsync(ct);
        }
        finally
        {
            if (wasClosed)
            {
                await connection.CloseAsync();
            }
        }
    }
}
