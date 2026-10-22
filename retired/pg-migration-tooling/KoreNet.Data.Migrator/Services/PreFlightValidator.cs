using System.Data.Common;
using KoreNet.Common.Persistence;
using Microsoft.Extensions.Logging;

namespace KoreNet.Data.Migrator.Services;

public class PreFlightValidator
{
    private readonly string _cs;
    private readonly bool _isSql;
    private readonly ILogger<PreFlightValidator> _logger;

    public PreFlightValidator(string connectionString, ILogger<PreFlightValidator> logger)
    {
        _cs = connectionString;
        _isSql = KoreDb.IsSqlServer(KoreDb.Provider());
        _logger = logger;
    }

    public async Task<PreFlightResult> ValidateAsync(CancellationToken ct = default)
    {
        var result = new PreFlightResult();

        result.PostgresAccessible = await CheckDatabaseAsync(ct);
        if (!result.PostgresAccessible)
        {
            result.Error = "Database is not accessible.";
            _logger.LogError(result.Error);
            return result;
        }

        result.NoActiveMigrationJob = await CheckNoActiveMigrationAsync(ct);
        if (!result.NoActiveMigrationJob)
        {
            result.Error = "An active migration job is already running.";
            _logger.LogError(result.Error);
            return result;
        }

        await TakeSchemaSnapshot(result, ct);

        result.Passed = result.PostgresAccessible
            && result.NoActiveMigrationJob
            && result.PostgresTableCount > 0;

        _logger.LogInformation("Pre-flight validation {Status}: {TableCount} tables, {TotalRows} total rows",
            result.Passed ? "PASSED" : "FAILED", result.PostgresTableCount, result.PostgresTotalRows);

        return result;
    }

    private async Task<bool> CheckDatabaseAsync(CancellationToken ct)
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(_cs);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = "SELECT 1";
            await cmd.ExecuteScalarAsync(ct);
            _logger.LogInformation("Database connection: OK");
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Database connection failed");
            return false;
        }
    }

    private async Task<bool> CheckNoActiveMigrationAsync(CancellationToken ct)
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(_cs);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = _isSql
                // SqlServer application locks surface in dm_tran_locks as APPLICATION
                // resources; the migrator lock token is "korenet_migration" (777777
                // legacy pg advisory key mapped to a named app lock).
                ? """
                  SELECT COUNT(*) FROM sys.dm_tran_locks
                  WHERE resource_type = 'APPLICATION'
                    AND (resource_description LIKE '%korenet_migration%' OR resource_description LIKE '%777777%')
                  """
                : "SELECT COUNT(*) FROM pg_locks WHERE locktype = 'advisory' "
                + "AND database = (SELECT oid FROM pg_database WHERE datname = current_database()) "
                + "AND (classid = 777777 OR (classid = 0 AND objid = 777777 AND objsubid = 1))";
            if (Convert.ToInt32(await cmd.ExecuteScalarAsync(ct)) > 0)
            {
                _logger.LogWarning("Active migration advisory lock detected");
                return false;
            }

            _logger.LogInformation("No active migration job detected");
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Could not check for active migrations; verification failed");
            return false;
        }
    }

    private async Task TakeSchemaSnapshot(PreFlightResult result, CancellationToken ct)
    {
        await using var conn = KoreDb.CreateResolved(_cs);
        await conn.OpenAsync(ct);
        await using var transaction = await conn.BeginTransactionAsync(System.Data.IsolationLevel.RepeatableRead, ct);
        if (!_isSql)
        {
            // PostgreSQL-only session flag; SqlServer has no per-transaction
            // read-only switch — the RepeatableRead tx + rollback achieves the
            // same snapshot guarantee.
            await using var readOnly = conn.CreateCommand();
            readOnly.Transaction = transaction;
            readOnly.CommandText = "SET TRANSACTION READ ONLY";
            await readOnly.ExecuteNonQueryAsync(ct);
        }

        var schemaFilter = _isSql
            ? "table_schema NOT IN ('sys', 'INFORMATION_SCHEMA')"
            : "table_schema NOT IN ('pg_catalog', 'information_schema')";
        await using var cmd = conn.CreateCommand();
        cmd.Transaction = transaction;
        cmd.CommandText = $@"
            SELECT table_schema, table_name
            FROM information_schema.tables t
            WHERE table_type = 'BASE TABLE'
              AND {schemaFilter}
            ORDER BY table_schema, table_name";

        var tables = new List<(string Schema, string Table)>();
        await using (var reader = await cmd.ExecuteReaderAsync(ct))
        {
            while (await reader.ReadAsync(ct))
                tables.Add((reader.GetString(0), reader.GetString(1)));
        }
        foreach (var (schema, table) in tables)
        {
            var tableName = KoreDb.QuoteIdent(schema) + "." + KoreDb.QuoteIdent(table);
            await using var count = conn.CreateCommand();
            count.Transaction = transaction;
            count.CommandText = $"SELECT COUNT(*) FROM {tableName}";
            count.CommandTimeout = 600;
            var rowCount = Convert.ToInt64(await count.ExecuteScalarAsync(ct));
            result.TableRowCounts[tableName] = rowCount;
            result.PostgresTotalRows = checked(result.PostgresTotalRows + rowCount);
        }
        await transaction.RollbackAsync(ct);

        result.PostgresTableCount = result.TableRowCounts.Count;
        _logger.LogInformation("Schema snapshot: {Count} tables, {Rows} exact total rows",
            result.PostgresTableCount, result.PostgresTotalRows);
    }
}
