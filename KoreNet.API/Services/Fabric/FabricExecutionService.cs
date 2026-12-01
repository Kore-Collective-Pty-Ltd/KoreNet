using System.Text.Json;
using System.Text.RegularExpressions;
using KoreNet.Common.Persistence;
using Microsoft.Data.SqlClient;

namespace KoreNet.API.Services.Gateway;

/// <summary>
/// Bounded execution plane for /internal/fabric/execute. Applies runbook
/// mutations synchronously against the Fabric SQL Server database instead of
/// accepting them silently. Fail-closed: only "sql.execute" is supported;
/// only a single DML/SELECT statement per request; DDL is refused outright.
/// The legacy "postgres.execute" operation is decommissioned — the PostgreSQL
/// execution plane was removed when the platform went SQL Server-only.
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
    private const string SupportedOperation = "sql.execute";

    private static readonly HashSet<string> AllowedFirstKeywords = new(StringComparer.OrdinalIgnoreCase)
    {
        "SELECT", "INSERT", "UPDATE", "DELETE", "WITH", "MERGE"
    };

    private static readonly HashSet<string> ForbiddenKeywords = new(StringComparer.OrdinalIgnoreCase)
    {
        "DROP", "ALTER", "CREATE", "TRUNCATE", "GRANT", "REVOKE", "DENY",
        "BACKUP", "RESTORE", "DBCC", "SHUTDOWN", "RECONFIGURE", "EXEC", "EXECUTE",
        "DECLARE", "FETCH", "CLOSE", "LOCK", "COMMENT", "BULK", "OPENROWSET",
        "OPENDATASOURCE", "OPENQUERY", "CALL_CHAIN_FORBIDDEN"
    };

    // Positional placeholders: $1..$N (legacy contract) are rewritten to @p1..@pN.
    private static readonly Regex PositionalPlaceholder = new(
        @"(?<![\w$])\$(\d+)", RegexOptions.Compiled);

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
        if (string.Equals(operation, "postgres.execute", StringComparison.Ordinal))
        {
            return new FabricExecutionResult(
                false, null,
                "unsupported_operation: 'postgres.execute' is decommissioned — " +
                "PostgreSQL was removed; use 'sql.execute' with T-SQL against the Fabric SQL database.",
                null);
        }

        if (!string.Equals(operation, SupportedOperation, StringComparison.Ordinal))
        {
            return new FabricExecutionResult(
                false, null,
                $"unsupported_operation: '{operation}'. Only '{SupportedOperation}' is wired to the execution plane.",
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

        var connectionString = KoreDb.ResolveConnectionString(_configuration, "FabricDb");
        if (string.IsNullOrWhiteSpace(connectionString))
        {
            return new FabricExecutionResult(
                false, null,
                "execution plane unavailable: no FabricDb SQL Server connection string configured",
                kind);
        }

        var translatedSql = PositionalPlaceholder.Replace(sql, "@p$1");

        await using var connection = new SqlConnection(connectionString);
        await connection.OpenAsync(cancellationToken);
        await using var command = new SqlCommand(translatedSql, connection);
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
            "[FabricExecution] {Kind} applied against FabricDb, rowsAffected={RowsAffected}",
            kind, affected);
        return new FabricExecutionResult(true, affected, null, kind);
    }

    private static void BindParameters(SqlCommand command, Dictionary<string, JsonElement> payload)
    {
        if (!payload.TryGetValue("parameters", out var pEl) || pEl.ValueKind != JsonValueKind.Array)
        {
            return;
        }

        // Positional parameters bind to @p1..@pN in declaration order; callers
        // may also use named @parameters directly in the SQL text.
        var index = 0;
        foreach (var element in pEl.EnumerateArray())
        {
            index++;
            command.Parameters.Add(new SqlParameter($"@p{index}", ToSqlValue(element)));
        }
    }

    private static object ToSqlValue(JsonElement element) => element.ValueKind switch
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
}
