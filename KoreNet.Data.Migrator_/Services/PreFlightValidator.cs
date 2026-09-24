using Microsoft.Extensions.Logging;
using Npgsql;

namespace KoreNet.Data.Migrator.Services;

public class PreFlightValidator
{
    private readonly string _pgCs;
    private readonly ILogger<PreFlightValidator> _logger;

    public PreFlightValidator(string pgCs, ILogger<PreFlightValidator> logger)
    {
        _pgCs = pgCs;
        _logger = logger;
    }

    public async Task<PreFlightResult> ValidateAsync(CancellationToken ct = default)
    {
        var result = new PreFlightResult();

        result.PostgresAccessible = await CheckPostgresAsync(ct);
        if (!result.PostgresAccessible)
        {
            result.Error = "PostgreSQL is not accessible.";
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

    private async Task<bool> CheckPostgresAsync(CancellationToken ct)
    {
        try
        {
            await using var conn = new NpgsqlConnection(_pgCs);
            await conn.OpenAsync(ct);
            await using var cmd = new NpgsqlCommand("SELECT 1", conn);
            await cmd.ExecuteScalarAsync(ct);
            _logger.LogInformation("PostgreSQL connection: OK");
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "PostgreSQL connection failed");
            return false;
        }
    }

    private async Task<bool> CheckNoActiveMigrationAsync(CancellationToken ct)
    {
        try
        {
            await using var conn = new NpgsqlConnection(_pgCs);
            await conn.OpenAsync(ct);
            await using var cmd = new NpgsqlCommand(
                "SELECT EXISTS(SELECT 1 FROM pg_locks WHERE locktype = 'advisory' "
                + "AND database = (SELECT oid FROM pg_database WHERE datname = current_database()) "
                + "AND (classid = 777777 OR (classid = 0 AND objid = 777777 AND objsubid = 1)))", conn);
            if (await cmd.ExecuteScalarAsync(ct) is true)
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
        await using var conn = new NpgsqlConnection(_pgCs);
        await conn.OpenAsync(ct);
        await using var transaction = await conn.BeginTransactionAsync(System.Data.IsolationLevel.RepeatableRead, ct);
        await using var readOnly = new NpgsqlCommand("SET TRANSACTION READ ONLY", conn, transaction);
        await readOnly.ExecuteNonQueryAsync(ct);

        await using var cmd = new NpgsqlCommand(@"
            SELECT table_schema, table_name
            FROM information_schema.tables t
            WHERE table_type = 'BASE TABLE'
              AND table_schema NOT IN ('pg_catalog', 'information_schema')
            ORDER BY table_schema, table_name", conn, transaction);

        var tables = new List<(string Schema, string Table)>();
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
            tables.Add((reader.GetString(0), reader.GetString(1)));
        await reader.CloseAsync();
        using var identifiers = new NpgsqlCommandBuilder();
        foreach (var (schema, table) in tables)
        {
            var tableName = identifiers.QuoteIdentifier(schema) + "." + identifiers.QuoteIdentifier(table);
            await using var count = new NpgsqlCommand($"SELECT COUNT(*) FROM {tableName}", conn, transaction);
            count.CommandTimeout = 600;
            var rowCount = Convert.ToInt64(await count.ExecuteScalarAsync(ct));
            result.TableRowCounts[tableName] = rowCount;
            result.PostgresTotalRows = checked(result.PostgresTotalRows + rowCount);
        }
        await transaction.RollbackAsync(ct);

        result.PostgresTableCount = result.TableRowCounts.Count;
        _logger.LogInformation("PostgreSQL snapshot: {Count} tables, {Rows} exact total rows",
            result.PostgresTableCount, result.PostgresTotalRows);
    }
}
