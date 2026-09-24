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
            CREATE TABLE IF NOT EXISTS fabric_ledger_entries (
                id uuid PRIMARY KEY,
                entry_id varchar(100) NOT NULL,
                entry_type varchar(100) NOT NULL,
                account_id varchar(200) NOT NULL,
                amount numeric(28,10) NOT NULL,
                currency varchar(3) NOT NULL,
                debit_account varchar(200) NOT NULL,
                credit_account varchar(200) NOT NULL,
                reference varchar(200) NOT NULL,
                description varchar(1000),
                ledger_hash varchar(64) NOT NULL,
                idempotency_key varchar(200) NOT NULL,
                payload_hash varchar(64) NOT NULL,
                correlation_id uuid NOT NULL,
                execution_mode varchar(20) NOT NULL,
                metadata_json jsonb NOT NULL DEFAULT '{}'::jsonb,
                created_at timestamp with time zone NOT NULL
            );
            CREATE UNIQUE INDEX IF NOT EXISTS ix_fabric_ledger_entries_entry_id
                ON fabric_ledger_entries(entry_id);
            CREATE UNIQUE INDEX IF NOT EXISTS ix_fabric_ledger_entries_idempotency_key
                ON fabric_ledger_entries(idempotency_key);
            CREATE INDEX IF NOT EXISTS ix_fabric_ledger_entries_account_created
                ON fabric_ledger_entries(account_id, created_at);

            CREATE TABLE IF NOT EXISTS fabric_ledger_transactions (
                id uuid PRIMARY KEY,
                log_id varchar(100) NOT NULL,
                transaction_id varchar(200) NOT NULL,
                transaction_type varchar(100) NOT NULL,
                source_account varchar(200) NOT NULL,
                destination_account varchar(200) NOT NULL,
                amount numeric(28,10) NOT NULL,
                currency varchar(3) NOT NULL,
                status varchar(50) NOT NULL,
                transaction_hash varchar(64) NOT NULL,
                idempotency_key varchar(200) NOT NULL,
                payload_hash varchar(64) NOT NULL,
                correlation_id uuid NOT NULL,
                execution_mode varchar(20) NOT NULL,
                metadata_json jsonb NOT NULL DEFAULT '{}'::jsonb,
                created_at timestamp with time zone NOT NULL
            );
            CREATE UNIQUE INDEX IF NOT EXISTS ix_fabric_ledger_transactions_log_id
                ON fabric_ledger_transactions(log_id);
            CREATE UNIQUE INDEX IF NOT EXISTS ix_fabric_ledger_transactions_idempotency_key
                ON fabric_ledger_transactions(idempotency_key);
            CREATE INDEX IF NOT EXISTS ix_fabric_ledger_transactions_transaction_created
                ON fabric_ledger_transactions(transaction_id, created_at);

            CREATE TABLE IF NOT EXISTS fabric_ledger_audit_entries (
                id uuid PRIMARY KEY,
                audit_id varchar(100) NOT NULL,
                action varchar(100) NOT NULL,
                actor_id varchar(200) NOT NULL,
                resource_type varchar(100) NOT NULL,
                resource_id varchar(200) NOT NULL,
                old_value text,
                new_value text,
                ip_address varchar(100),
                audit_hash varchar(64) NOT NULL,
                idempotency_key varchar(200) NOT NULL,
                payload_hash varchar(64) NOT NULL,
                correlation_id uuid NOT NULL,
                execution_mode varchar(20) NOT NULL,
                context_json jsonb NOT NULL DEFAULT '{}'::jsonb,
                created_at timestamp with time zone NOT NULL
            );
            CREATE UNIQUE INDEX IF NOT EXISTS ix_fabric_ledger_audit_entries_audit_id
                ON fabric_ledger_audit_entries(audit_id);
            CREATE UNIQUE INDEX IF NOT EXISTS ix_fabric_ledger_audit_entries_idempotency_key
                ON fabric_ledger_audit_entries(idempotency_key);
            CREATE INDEX IF NOT EXISTS ix_fabric_ledger_audit_entries_resource_created
                ON fabric_ledger_audit_entries(resource_type, resource_id, created_at);

            CREATE TABLE IF NOT EXISTS fabric_ledger_reconciliations (
                id uuid PRIMARY KEY,
                reconciliation_id varchar(100) NOT NULL,
                source_ledger varchar(200) NOT NULL,
                target_ledger varchar(200) NOT NULL,
                window_start timestamp with time zone NOT NULL,
                window_end timestamp with time zone NOT NULL,
                matched_entries integer NOT NULL,
                unmatched_entries integer NOT NULL,
                discrepancies_json jsonb NOT NULL DEFAULT '[]'::jsonb,
                status varchar(50) NOT NULL,
                progress_percent integer NOT NULL,
                idempotency_key varchar(200) NOT NULL,
                payload_hash varchar(64) NOT NULL,
                correlation_id uuid NOT NULL,
                execution_mode varchar(20) NOT NULL,
                started_at timestamp with time zone NOT NULL,
                completed_at timestamp with time zone
            );
            CREATE UNIQUE INDEX IF NOT EXISTS ix_fabric_ledger_reconciliations_reconciliation_id
                ON fabric_ledger_reconciliations(reconciliation_id);
            CREATE UNIQUE INDEX IF NOT EXISTS ix_fabric_ledger_reconciliations_idempotency_key
                ON fabric_ledger_reconciliations(idempotency_key);
            CREATE INDEX IF NOT EXISTS ix_fabric_ledger_reconciliations_status_started
                ON fabric_ledger_reconciliations(status, started_at);

            CREATE TABLE IF NOT EXISTS fabric_institution_topologies (
                id uuid PRIMARY KEY,
                institution_key varchar(64) NOT NULL,
                display_name varchar(200) NOT NULL,
                bic varchar(11),
                evidence_source varchar(1000) NOT NULL,
                identity_status varchar(40) NOT NULL,
                topology_registration_status varchar(40) NOT NULL,
                external_trust_status varchar(40) NOT NULL,
                credential_status varchar(40) NOT NULL,
                fabric_ledger_status varchar(40) NOT NULL,
                readiness_blocker varchar(1000),
                transaction_execution_enabled boolean NOT NULL DEFAULT false,
                execution_mode varchar(20) NOT NULL,
                created_at timestamp with time zone NOT NULL,
                updated_at timestamp with time zone NOT NULL
            );
            CREATE UNIQUE INDEX IF NOT EXISTS ix_fabric_institution_topologies_institution_key
                ON fabric_institution_topologies(institution_key);
            CREATE INDEX IF NOT EXISTS ix_fabric_institution_topologies_trust_ledger
                ON fabric_institution_topologies(external_trust_status, fabric_ledger_status);
            """;

        // ExecuteSqlRaw parses the SQL as a composite format string, which rejects the jsonb '{}' defaults.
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