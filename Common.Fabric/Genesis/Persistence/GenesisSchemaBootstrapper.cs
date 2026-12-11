using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Genesis.Persistence
{
    /// <summary>
    /// Startup reconciliation for the Genesis activation persistence schema.
    /// The posting_core schema may already have been provisioned by another
    /// deployment unit (see posting_core.__EFMigrationsHistory). When all
    /// expected tables already exist we record this context's migrations as
    /// applied instead of re-creating the tables; on a green-field database
    /// the EF migrations pipeline provisions them.
    /// </summary>
    public static class GenesisSchemaBootstrapper
    {
        private static readonly string[] RequiredTables =
        {
            "activation_records",
            "bank_vault_mirrors",
            "drift_detections",
            "evidence_bundles",
            "forensic_ledger",
            "genesis_anchors",
            "genesis_audit_logs",
            "ledger_mappings",
            "liquidity_states",
            "posting_instructions",
            "sentinel_active_triggers",
            "sentinel_forensic_triggers",
            "sentinel_observer_alerts",
            "vault_balance_snapshots",
            "vault_postings",
        };

        public static async Task EnsureSchemaAsync(IServiceProvider services, ILogger logger, CancellationToken ct = default)
        {
            using var scope = services.CreateScope();
            var db = scope.ServiceProvider.GetRequiredService<GenesisActivationDbContext>();

            var applied = (await db.Database.GetAppliedMigrationsAsync(ct)).ToHashSet(StringComparer.Ordinal);
            var pending = db.Database.GetMigrations().Where(m => !applied.Contains(m)).ToList();
            if (pending.Count == 0)
                return;

            var missing = await FindMissingTablesAsync(db, ct);
            if (missing.Count == RequiredTables.Length)
            {
                await db.Database.MigrateAsync(ct);
                return;
            }

            if (missing.Count > 0)
            {
                logger.LogError(
                    "GENESIS-PERSISTENCE: partial posting_core schema detected, missing tables: {Missing}. Failing closed.",
                    string.Join(", ", missing));
                return;
            }

            await EnsureHistoryTableAsync(db, ct);
            foreach (var migrationId in pending)
            {
                await db.Database.ExecuteSqlRawAsync(
                    "IF NOT EXISTS (SELECT 1 FROM [posting_core].[__EFMigrationsHistory] WHERE [MigrationId] = {0}) " +
                    "INSERT INTO [posting_core].[__EFMigrationsHistory] ([MigrationId], [ProductVersion]) VALUES ({0}, {1})",
                    new object[] { migrationId, ProductVersion }, ct);
            }

            await db.Database.MigrateAsync(ct);
        }

        private static string ProductVersion =>
            typeof(DbContext).Assembly.GetName().Version?.ToString(3) ?? "10.0.0";

        private static async Task<List<string>> FindMissingTablesAsync(DbContext db, CancellationToken ct)
        {
            var conn = db.Database.GetDbConnection();
            var wasOpen = conn.State == System.Data.ConnectionState.Open;
            if (!wasOpen) await conn.OpenAsync(ct);

            var existing = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            await using (var cmd = conn.CreateCommand())
            {
                cmd.CommandText =
                    "SELECT t.name FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id " +
                    "WHERE s.name = 'posting_core' AND t.name IN (" +
                    string.Join(",", RequiredTables.Select(t => $"'{t}'")) + ")";
                await using var reader = await cmd.ExecuteReaderAsync(ct);
                while (await reader.ReadAsync(ct))
                    existing.Add(reader.GetString(0));
            }

            if (!wasOpen) await conn.CloseAsync();
            return RequiredTables.Where(t => !existing.Contains(t)).ToList();
        }

        private static Task EnsureHistoryTableAsync(DbContext db, CancellationToken ct) =>
            db.Database.ExecuteSqlRawAsync(
                "IF SCHEMA_ID('posting_core') IS NULL EXEC('CREATE SCHEMA [posting_core]');" +
                "IF OBJECT_ID(N'[posting_core].[__EFMigrationsHistory]', 'U') IS NULL " +
                "CREATE TABLE [posting_core].[__EFMigrationsHistory] (" +
                "[MigrationId] nvarchar(150) NOT NULL PRIMARY KEY, " +
                "[ProductVersion] nvarchar(32) NOT NULL)", ct);
    }
}
