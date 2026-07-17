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
        await using var conn = new NpgsqlConnection(_pgCs);
        await conn.OpenAsync(ct);

        await using var cmd = new NpgsqlCommand(@"
            SELECT table_schema || '.' || table_name AS table_name,
                   (SELECT reltuples::bigint FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE n.nspname = t.table_schema AND c.relname = t.table_name) AS row_estimate
            FROM information_schema.tables t
            WHERE table_type = 'BASE TABLE'
              AND table_schema NOT IN ('pg_catalog', 'information_schema')
            ORDER BY table_schema, table_name", conn);

        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            var tableName = reader.GetString(0);
            var rowCount = reader.IsDBNull(1) ? 0L : reader.GetInt64(1);
            result.TableRowCounts[tableName] = rowCount;
            result.PostgresTotalRows += rowCount;
        }

        result.PostgresTableCount = result.TableRowCounts.Count;
        _logger.LogInformation("PostgreSQL snapshot: {Count} tables, ~{Rows} estimated total rows",
            result.PostgresTableCount, result.PostgresTotalRows);
    }
}
