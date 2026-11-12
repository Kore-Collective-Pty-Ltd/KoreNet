using System.Data;
using System.Text.Json;
using System.Text.RegularExpressions;
using Npgsql;

namespace KoreNet.API.Services.Gateway;

/// <summary>
/// Bounded execution plane for /internal/fabric/execute. Applies runbook
/// mutations synchronously against korenet_fabric instead of accepting them
/// silently. Fail-closed: only "postgres.execute" is supported; only a single
/// DML/SELECT statement per request; DDL is refused outright.
/// </summary>
public interface IFabricExecutionService
{
    Task<FabricExecutionResult> ExecuteAsync(
        string operation,
        Dictionary<string, JsonElement>? payload,
        CancellationToken cancellationToken = default);
}

public sealed record FabricExecutionResult(
    bool Success,
    int? RowsAffected,
    string? Error,
    string? StatementKind,
    List<Dictionary<string, object?>>? Rows = null);

public sealed class FabricExecutionService : IFabricExecutionService
{
    private static readonly HashSet<string> AllowedFirstKeywords = new(StringComparer.OrdinalIgnoreCase)
    {
        "SELECT", "INSERT", "UPDATE", "DELETE", "WITH", "DO", "CALL", "MERGE"
    };

    private static readonly HashSet<string> ForbiddenKeywords = new(StringComparer.OrdinalIgnoreCase)
    {
        "DROP", "ALTER", "CREATE", "TRUNCATE", "GRANT", "REVOKE", "COPY",
        "VACUUM", "ANALYZE", "CLUSTER", "REINDEX", "LISTEN", "NOTIFY",
        "UNLISTEN", "SET", "RESET", "SHOW", "PREPARE", "EXECUTE", "DEALLOCATE",
        "DECLARE", "FETCH", "CLOSE", "LOCK", "SECURITY", "COMMENT", "IMPORT",
        "DISCARD", "CHECKPOINT", "LOAD", "CALL_CHAIN_FORBIDDEN"
    };

    private readonly IConfiguration _configuration;
    private readonly ILogger<FabricExecutionService> _logger;

    public FabricExecutionService(
        IConfiguration configuration,
        ILogger<FabricExecutionService> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<FabricExecutionResult> ExecuteAsync(
        string operation,
        Dictionary<string, JsonElement>? payload,
        CancellationToken cancellationToken = default)
    {
        if (!string.Equals(operation, "postgres.execute", StringComparison.Ordinal))
        {
            return new FabricExecutionResult(
                false, null,
                $"unsupported_operation: '{operation}'. Only 'postgres.execute' is wired to the execution plane.",
                null);
        }

        if (payload == null
            || !payload.TryGetValue("sql", out var sqlEl)
            || sqlEl.ValueKind != JsonValueKind.String)
        {
            return new FabricExecutionResult(false, null, "missing payload.sql", null);
        }

        var sql = sqlEl.GetString() ?? string.Empty;
        var kind = Classify(sql, out var rejectReason);
        if (kind is null)
        {
            return new FabricExecutionResult(false, null, rejectReason, null);
        }

        var connectionString = ResolveConnectionString();
        if (string.IsNullOrWhiteSpace(connectionString))
        {
            return new FabricExecutionResult(
                false, null,
                "execution plane unavailable: no FabricDb Npgsql connection string configured",
                kind);
        }

        await using var connection = new NpgsqlConnection(connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = new NpgsqlCommand(sql, connection);
        BindParameters(command, payload);

        if (string.Equals(kind, "SELECT", StringComparison.OrdinalIgnoreCase))
        {
            await using var reader = await command.ExecuteReaderAsync(cancellationToken);
            var rows = new List<Dictionary<string, object?>>();
            while (await reader.ReadAsync(cancellationToken))
            {
                var row = new Dictionary<string, object?>(reader.FieldCount);
                for (var i = 0; i < reader.FieldCount; i++)
                {
                    row[reader.GetName(i)] = reader.IsDBNull(i) ? null : reader.GetValue(i);
                }
                rows.Add(row);
            }
            return new FabricExecutionResult(true, rows.Count, null, kind, rows);
        }

        var affected = await command.ExecuteNonQueryAsync(cancellationToken);
        _logger.LogInformation(
            "[FabricExecution] {Kind} applied against korenet_fabric, rowsAffected={RowsAffected}",
            kind, affected);
        return new FabricExecutionResult(true, affected, null, kind);
    }

    private static void BindParameters(NpgsqlCommand command, Dictionary<string, JsonElement> payload)
    {
        if (!payload.TryGetValue("parameters", out var pEl) || pEl.ValueKind != JsonValueKind.Array)
        {
            return;
        }

        // Unnamed parameters bind positionally to $1..$N in declaration
        // order (the payload contract uses PostgreSQL-style placeholders).
        foreach (var element in pEl.EnumerateArray())
        {
            command.Parameters.Add(new NpgsqlParameter { Value = ToNpgsqlValue(element) });
        }
    }

    private static object ToNpgsqlValue(JsonElement element) => element.ValueKind switch
    {
        JsonValueKind.String => element.GetString()!,
        JsonValueKind.Number => element.TryGetInt64(out var l)
            ? l
            : element.GetDecimal(),
        JsonValueKind.True => true,
        JsonValueKind.False => false,
        JsonValueKind.Null => DBNull.Value,
        _ => element.GetRawText(),
    };

    /// <summary>
    /// Single-statement, allowlisted-verb gate. Returns the first keyword on
    /// success; null with a reason on refusal.
    /// </summary>
    private static string? Classify(string sql, out string? reason)
    {
        reason = null;
        var trimmed = sql.Trim();
        if (trimmed.Length == 0)
        {
            reason = "empty sql";
            return null;
        }

        var firstKeyword = Regex.Match(trimmed, @"^\(?\s*([A-Za-z]+)").Groups[1].Value;
        if (firstKeyword.Length == 0)
        {
            reason = "unparseable sql";
            return null;
        }

        if (ForbiddenKeywords.Contains(firstKeyword))
        {
            reason = $"refused_statement_kind: '{firstKeyword}' is not permitted on the execution plane";
            return null;
        }

        if (!AllowedFirstKeywords.Contains(firstKeyword))
        {
            reason = $"refused_statement_kind: '{firstKeyword}' not in allowlist";
            return null;
        }

        // Second statement guard: a ';' followed by more non-whitespace SQL
        // means the caller is trying to chain statements.
        var statementBoundary = trimmed.IndexOf(';');
        if (statementBoundary >= 0 && trimmed[(statementBoundary + 1)..].Trim().Length > 0)
        {
            reason = "refused_multi_statement: exactly one statement per request";
            return null;
        }

        return firstKeyword;
    }

    /// <summary>
    /// FabricDb resolves to SQL Server in this deployment; the execution plane
    /// needs the real korenet_fabric Postgres conn. Walk candidates and keep
    /// only Npgsql-shaped strings (Host=/postgres host), never a tcp: SQL conn.
    /// </summary>
    private string ResolveConnectionString()
    {
        string?[] candidates =
        {
            Environment.GetEnvironmentVariable("FABRIC_PG_CONNECTION_STRING"),
            Environment.GetEnvironmentVariable("POSTGRESQL__CONNECTIONSTRING"),
            Environment.GetEnvironmentVariable("KORENET_PG_CONNECTION_STRING"),
            Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING"),
            _configuration["Postgres:ConnectionString"],
            _configuration["FabricDb:PostgresConnectionString"],
            _configuration.GetConnectionString("PostgresConnection"),
            _configuration.GetConnectionString("FabricDb"),
            _configuration.GetConnectionString("KoreNetDb"),
        };

        foreach (var candidate in candidates)
        {
            if (LooksLikePostgres(candidate))
            {
                return candidate!;
            }
        }
        return string.Empty;
    }

    private static bool LooksLikePostgres(string? cs) =>
        !string.IsNullOrWhiteSpace(cs)
        && (cs.Contains("Host=", StringComparison.OrdinalIgnoreCase)
            || cs.Contains(".postgres.", StringComparison.OrdinalIgnoreCase))
        && !cs.Contains("Server=tcp:", StringComparison.OrdinalIgnoreCase);
}
