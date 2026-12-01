using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Logging;

namespace KoreNet.Data.Migrator.Services;

public class PreFlightValidator
{
    private readonly string _sqlCs;
    private readonly ILogger<PreFlightValidator> _logger;

    public PreFlightValidator(string sqlCs, ILogger<PreFlightValidator> logger)
    {
        _sqlCs = sqlCs;
        _logger = logger;
    }

    public async Task<PreFlightResult> ValidateAsync(CancellationToken ct = default)
    {
        var result = new PreFlightResult();

        result.SqlServerAccessible = await CheckDatabaseAsync(ct);
        if (!result.SqlServerAccessible)
        {
            result.Error = "SQL Server is not accessible.";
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

        result.Passed = result.SqlServerAccessible
            && result.NoActiveMigrationJob
            && result.SqlServerTableCount > 0;

        _logger.LogInformation("Pre-flight validation {Status}: {TableCount} tables, {TotalRows} total rows",
            result.Passed ? "PASSED" : "FAILED", result.SqlServerTableCount, result.SqlServerTotalRows);

        return result;
    }

    private async Task<bool> CheckDatabaseAsync(CancellationToken ct)
    {
        try
        {
            await using var conn = new SqlConnection(_sqlCs);
            await conn.OpenAsync(ct);
            await using var cmd = new SqlCommand("SELECT 1", conn);
            await cmd.ExecuteScalarAsync(ct);
            _logger.LogInformation("SQL Server connection: OK");
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SQL Server connection failed");
            return false;
        }
    }

    private async Task<bool> CheckNoActiveMigrationAsync(CancellationToken ct)
    {
        try
        {
            await using var conn = new SqlConnection(_sqlCs);
            await conn.OpenAsync(ct);
            // Equivalent of the PostgreSQL advisory-lock check: an active
            // migration holds an exclusive application lock on this resource.
            await using var cmd = new SqlCommand(@"
                SELECT COUNT(*)
                FROM sys.dm_tran_locks
                WHERE resource_type = 'APPLICATION'
                  AND request_mode = 'Exclusive'
                  AND resource_description = 'KoreNetMigration'", conn);
            var active = Convert.ToInt32(await cmd.ExecuteScalarAsync(ct)) > 0;
            if (active)
            {
                _logger.LogWarning("Active migration application lock detected");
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
        await using var conn = new SqlConnection(_sqlCs);
        await conn.OpenAsync(ct);
        await using var transaction = (SqlTransaction)await conn.BeginTransactionAsync(System.Data.IsolationLevel.RepeatableRead, ct);

        await using var cmd = new SqlCommand(@"
            SELECT TABLE_SCHEMA, TABLE_NAME
            FROM INFORMATION_SCHEMA.TABLES
            WHERE TABLE_TYPE = 'BASE TABLE'
              AND TABLE_SCHEMA NOT IN ('sys', 'INFORMATION_SCHEMA')
            ORDER BY TABLE_SCHEMA, TABLE_NAME", conn, transaction);

        var tables = new List<(string Schema, string Table)>();
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
            tables.Add((reader.GetString(0), reader.GetString(1)));
        await reader.CloseAsync();
        foreach (var (schema, table) in tables)
        {
            var tableName = QuoteIdentifier(schema) + "." + QuoteIdentifier(table);
            await using var count = new SqlCommand($"SELECT COUNT(*) FROM {tableName}", conn, transaction);
            count.CommandTimeout = 600;
            var rowCount = Convert.ToInt64(await count.ExecuteScalarAsync(ct));
            result.TableRowCounts[tableName] = rowCount;
            result.SqlServerTotalRows = checked(result.SqlServerTotalRows + rowCount);
        }
        await transaction.RollbackAsync(ct);

        result.SqlServerTableCount = result.TableRowCounts.Count;
        _logger.LogInformation("SQL Server snapshot: {Count} tables, {Rows} exact total rows",
            result.SqlServerTableCount, result.SqlServerTotalRows);
    }

    internal static string QuoteIdentifier(string identifier) =>
        "[" + identifier.Replace("]", "]]", StringComparison.Ordinal) + "]";
}
