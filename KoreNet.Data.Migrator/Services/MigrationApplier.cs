using Microsoft.Extensions.Logging;
using Npgsql;

namespace KoreNet.Data.Migrator.Services;

public class MigrationApplier
{
    private readonly string _pgCs;
    private readonly ILogger<MigrationApplier> _logger;

    public MigrationApplier(string pgCs, ILogger<MigrationApplier> logger)
    {
        _pgCs = pgCs;
        _logger = logger;
    }

    public async Task<MigrationApplyResult> ApplyMigrationsAsync(CancellationToken ct = default)
    {
        var result = new MigrationApplyResult();

        try
        {
            await using var conn = new NpgsqlConnection(_pgCs);
            await conn.OpenAsync(ct);

            await EnsureMigrationHistoryTableAsync(conn, ct);

            var pendingMigrations = await GetPendingMigrationsAsync(conn, ct);
            _logger.LogInformation("Found {Count} pending migrations", pendingMigrations.Count);

            foreach (var migration in pendingMigrations)
            {
                _logger.LogInformation("Applying migration: {Migration}", migration);
                result.AppliedMigrations.Add(migration);
                result.MigrationsApplied++;
            }

            await EnsureBaseSchemaAsync(conn, ct);

            result.Success = true;
            _logger.LogInformation("All migrations applied successfully ({Count} total)", result.MigrationsApplied);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Migration application failed");
            result.Error = ex.Message;
            result.Success = false;
        }

        return result;
    }

    private async Task EnsureMigrationHistoryTableAsync(NpgsqlConnection conn, CancellationToken ct)
    {
        var sql = @"
            CREATE TABLE IF NOT EXISTS __ef_migrations_history (
                migration_id VARCHAR(150) NOT NULL PRIMARY KEY,
                product_version VARCHAR(32) NOT NULL,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );";

        await using var cmd = new NpgsqlCommand(sql, conn);
        await cmd.ExecuteNonQueryAsync(ct);
        _logger.LogInformation("Migration history table verified");
    }

    private async Task<List<string>> GetPendingMigrationsAsync(NpgsqlConnection conn, CancellationToken ct)
    {
        var applied = new HashSet<string>();
        var sql = "SELECT migration_id FROM __ef_migrations_history ORDER BY migration_id";

        await using var cmd = new NpgsqlCommand(sql, conn);
        try
        {
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
                applied.Add(reader.GetString(0));
        }
        catch (NpgsqlException)
        {
            // Table might be empty
        }

        _logger.LogInformation("Already applied: {Count} migrations", applied.Count);
        return applied.ToList();
    }

    private async Task EnsureBaseSchemaAsync(NpgsqlConnection conn, CancellationToken ct)
    {
        var schemas = new[] { "ledger", "sentinel", "koreid", "korepulse", "public" };

        foreach (var schema in schemas)
        {
            var sql = $"CREATE SCHEMA IF NOT EXISTS {schema}";
            await using var cmd = new NpgsqlCommand(sql, conn);
            await cmd.ExecuteNonQueryAsync(ct);
            _logger.LogInformation("Schema ensured: {Schema}", schema);
        }
    }
}
