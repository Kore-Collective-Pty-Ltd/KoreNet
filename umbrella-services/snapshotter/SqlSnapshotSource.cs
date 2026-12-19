using System.Text.Json.Nodes;
using Azure.Core;
using Microsoft.Data.SqlClient;

namespace UmbrellaSnapshotter;

public sealed class SqlSnapshotSource(IConfiguration configuration, TokenCredential credential)
{
    private static readonly string[] OperationalTerms =
    [
        "payment", "settlement", "ledger", "vault", "approval", "reconciliation", "exception",
        "transaction", "corridor", "rail", "sla", "audit", "umbrella", "snapshot", "finality",
        "nostro", "account", "bank"
    ];

    public string? GetConnectionString() => ConfigurationHelper.FirstNonEmpty(configuration,
        "SNAPSHOT_SQL_CONNECTION_STRING",
        "FABRIC_DB_CONNECTION_STRING",
        "ConnectionStrings__FabricSqlDb",
        "ConnectionStrings__FabricDb",
        "KORENET_SQL_CONNECTION_STRING",
        "ConnectionStrings__DefaultConnection");

    public async Task<SqlAcquisitionResult> AcquireAsync(CancellationToken cancellationToken)
    {
        var result = new JsonObject();
        var connectionString = GetConnectionString();
        if (string.IsNullOrWhiteSpace(connectionString))
        {
            result["status"] = "UNCONFIGURED";
            result["error"] = "No Fabric/KoreNet SQL connection string is configured";
            return new SqlAcquisitionResult(result, false);
        }

        try
        {
            await using var connection = await SqlConnectionFactory.OpenAsync(connectionString, credential, cancellationToken);
            result["status"] = "OK";
            result["database"] = await ScalarStringAsync(connection, "SELECT DB_NAME()", cancellationToken);
            result["serverVersion"] = connection.ServerVersion;
            result["capturedAtUtc"] = DateTimeOffset.UtcNow.ToString("O");

            var tables = await ReadTableStatisticsAsync(connection, cancellationToken);
            result["tables"] = tables;
            result["databaseRole"] = await TryScalarStringAsync(connection,
                "SELECT COALESCE((SELECT dp.[name] FROM sys.database_role_members drm " +
                "INNER JOIN sys.database_principals dp ON dp.principal_id = drm.role_principal_id " +
                "WHERE drm.member_principal_id = USER_ID() AND dp.[name] IN ('db_owner','db_datawriter','db_datareader') " +
                "ORDER BY CASE dp.[name] WHEN 'db_owner' THEN 1 WHEN 'db_datawriter' THEN 2 ELSE 3 END OFFSET 0 ROWS FETCH NEXT 1 ROWS ONLY), 'unresolved')",
                cancellationToken);
            return new SqlAcquisitionResult(result, true);
        }
        catch (Exception error) when (error is SqlException or InvalidOperationException or ArgumentException or TaskCanceledException)
        {
            result["status"] = "FAILED";
            result["errorType"] = error.GetType().Name;
            result["error"] = error is SqlException sql ? SqlConnectionFactory.PublicError(sql) : "SQL acquisition failed";
            return new SqlAcquisitionResult(result, false);
        }
    }

    private static async Task<JsonObject> ReadTableStatisticsAsync(SqlConnection connection, CancellationToken cancellationToken)
    {
        const string sql = """
            SELECT s.[name] AS [schema], t.[name] AS [table], SUM(CAST(p.[rows] AS bigint)) AS [rowCount]
            FROM sys.tables t
            INNER JOIN sys.schemas s ON s.[schema_id] = t.[schema_id]
            INNER JOIN sys.partitions p ON p.[object_id] = t.[object_id]
            WHERE p.index_id IN (0, 1)
            GROUP BY s.[name], t.[name]
            ORDER BY s.[name], t.[name]
            """;

        var rows = new List<(string Schema, string Table, long RowCount)>();
        await using (var command = new SqlCommand(sql, connection) { CommandTimeout = 20 })
        await using (var reader = await command.ExecuteReaderAsync(cancellationToken))
        {
            while (await reader.ReadAsync(cancellationToken))
            {
                rows.Add((reader.GetString(0), reader.GetString(1), reader.IsDBNull(2) ? 0 : reader.GetInt64(2)));
            }
        }

        var operational = new JsonArray();
        var largest = new JsonArray();
        foreach (var row in rows.Where(IsOperationalTable).Take(100)) operational.Add(TableRow(row));
        foreach (var row in rows.OrderByDescending(row => row.RowCount).Take(30)) largest.Add(TableRow(row));

        return new JsonObject
        {
            ["totalTables"] = rows.Count,
            ["operationalTableCount"] = rows.Count(IsOperationalTable),
            ["operationalTables"] = operational,
            ["largestTables"] = largest
        };
    }

    private static bool IsOperationalTable((string Schema, string Table, long RowCount) row)
    {
        var compound = (row.Schema + "." + row.Table).ToLowerInvariant();
        return OperationalTerms.Any(compound.Contains);
    }

    private static JsonObject TableRow((string Schema, string Table, long RowCount) row) => new()
    {
        ["schema"] = row.Schema,
        ["table"] = row.Table,
        ["rowCount"] = row.RowCount
    };

    private static async Task<string?> ScalarStringAsync(SqlConnection connection, string sql, CancellationToken cancellationToken)
    {
        await using var command = new SqlCommand(sql, connection) { CommandTimeout = 10 };
        return (await command.ExecuteScalarAsync(cancellationToken))?.ToString();
    }

    private static async Task<string?> TryScalarStringAsync(SqlConnection connection, string sql, CancellationToken cancellationToken)
    {
        try { return await ScalarStringAsync(connection, sql, cancellationToken); }
        catch (SqlException) { return "unavailable"; }
    }
}

public sealed record SqlAcquisitionResult(JsonObject Payload, bool Successful);
