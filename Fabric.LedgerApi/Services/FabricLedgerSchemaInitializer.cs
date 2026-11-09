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
