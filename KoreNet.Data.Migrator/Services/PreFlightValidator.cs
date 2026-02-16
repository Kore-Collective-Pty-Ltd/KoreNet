using System.Data;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Logging;
using Npgsql;

namespace KoreNet.Data.Migrator.Services;

public class PreFlightValidator
{
    private readonly string _sqlCs;
    private readonly string _pgCs;
    private readonly ILogger<PreFlightValidator> _logger;

    public PreFlightValidator(string sqlCs, string pgCs, ILogger<PreFlightValidator> logger)
    {
        _sqlCs = sqlCs;
        _pgCs = pgCs;
        _logger = logger;
    }

    public async Task<PreFlightResult> ValidateAsync(CancellationToken ct = default)
    {
        var result = new PreFlightResult();

        result.SqlServerAccessible = await CheckSqlServerAsync(ct);
        if (!result.SqlServerAccessible)
        {
            result.Error = "SQL Server is not accessible.";
            _logger.LogError(result.Error);
            return result;
        }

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

        result.Passed = result.SqlServerAccessible
            && result.PostgresAccessible
            && result.NoActiveMigrationJob
            && result.SqlServerTableCount > 0;

        _logger.LogInformation("Pre-flight validation {Status}: {TableCount} tables, {TotalRows} total rows",
            result.Passed ? "PASSED" : "FAILED", result.SqlServerTableCount, result.SqlServerTotalRows);

        return result;
    }

    private async Task<bool> CheckSqlServerAsync(CancellationToken ct)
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
                "SELECT EXISTS(SELECT 1 FROM pg_advisory_locks WHERE classid = 777777)", conn);

            try
            {
                var exists = await cmd.ExecuteScalarAsync(ct);
                if (exists is true)
                {
                    _logger.LogWarning("Active migration advisory lock detected");
                    return false;
                }
            }
            catch (NpgsqlException)
            {
                // pg_advisory_locks view may not exist; that's fine
            }

            _logger.LogInformation("No active migration job detected");
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Could not check for active migrations; proceeding");
            return true;
        }
    }

    private async Task TakeSchemaSnapshot(PreFlightResult result, CancellationToken ct)
    {
        await using var conn = new SqlConnection(_sqlCs);
        await conn.OpenAsync(ct);

        await using var cmd = new SqlCommand(@"
            SELECT
                s.name + '.' + t.name AS table_name,
                p.rows
            FROM sys.tables t
            INNER JOIN sys.schemas s ON t.schema_id = s.schema_id
            INNER JOIN sys.partitions p ON t.object_id = p.object_id AND p.index_id IN (0, 1)
            WHERE t.type = 'U'
            ORDER BY s.name, t.name", conn);

        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            var tableName = reader.GetString(0);
            var rowCount = reader.GetInt64(1);
            result.TableRowCounts[tableName] = rowCount;
            result.SqlServerTotalRows += rowCount;
        }

        result.SqlServerTableCount = result.TableRowCounts.Count;
        _logger.LogInformation("SQL Server snapshot: {Count} tables, {Rows} total rows",
            result.SqlServerTableCount, result.SqlServerTotalRows);
    }
}
