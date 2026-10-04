using System.Data;
using System.Data.Common;
using KoreNet.Common.Krpt;
using KoreNet.Common.Persistence;

namespace KoreNet.Persistence.Postgres.Krpt;

public sealed class PostgresKrptVersionDeployedReceiptSource : IKrptVersionDeployedReceiptSource
{
    private readonly DbDataSource _dataSource;
    private readonly string _database;
    private readonly Guid _tenant;

    public PostgresKrptVersionDeployedReceiptSource(DbDataSource dataSource, string database, Guid tenant)
    {
        ArgumentNullException.ThrowIfNull(dataSource);
        if (string.IsNullOrWhiteSpace(database) || database.Length > 128 || database.Any(char.IsControl) || tenant == Guid.Empty)
            throw new ArgumentException("An explicit executor database and tenant are required.");
        _dataSource = dataSource;
        _database = database;
        _tenant = tenant;
    }

    public async Task<KrptVersionDeployedStoredRun?> ReadAsync(string tenantId, string correlationId, CancellationToken ct)
    {
        if (!Guid.TryParseExact(tenantId, "D", out var tenant) || tenant != _tenant ||
            !Guid.TryParseExact(correlationId, "D", out var correlation) || correlation == Guid.Empty)
            throw new UnauthorizedAccessException("Executor receipt scope mismatch.");
        var sqlServer = KoreDb.IsSqlServer(KoreDb.Provider());
        await using var connection = await _dataSource.OpenConnectionAsync(ct);
        if (!string.Equals(connection.Database, _database, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Executor receipt database mismatch.");
        await using var transaction = await connection.BeginTransactionAsync(IsolationLevel.RepeatableRead, ct);
        if (!sqlServer)
        {
            await using var readOnly = connection.Command("SET TRANSACTION READ ONLY", (DbTransaction)transaction);
            await readOnly.ExecuteNonQueryAsync(ct);
        }
        var sql = sqlServer
            ? """
                 SELECT runbook_id, phase,
                     CASE WHEN DATALENGTH(result) <= @p3 THEN result ELSE NULL END,
                     result_sha256, recorded_at,
                   COALESCE(DATALENGTH(result), 0) AS result_bytes
            FROM executor_persistence.runs
            WHERE tenant_id = @p1 AND correlation_id = @p2
            """
            : """
                 SELECT runbook_id, phase,
                     CASE WHEN octet_length(result) <= $3 THEN result ELSE NULL END,
                     result_sha256, recorded_at,
                   COALESCE(octet_length(result), 0) AS result_bytes
            FROM executor_persistence.runs
            WHERE tenant_id = $1 AND correlation_id = $2
            """;
        await using var command = connection.Command(sql, (DbTransaction)transaction);
        command.AddParam(tenant);
        command.AddParam(correlation);
        command.AddParam(KrptVersionDeployedProducer.MaximumResultBytes);
        command.CommandTimeout = 10;
        await using var reader = await command.ExecuteReaderAsync(CommandBehavior.SequentialAccess, ct);
        if (!await reader.ReadAsync(ct)) return null;
        var runbook = reader.GetString(0);
        var phase = reader.GetString(1);
        var result = reader.IsDBNull(2) ? null : reader.GetString(2);
        var digest = reader.IsDBNull(3) ? null : reader.GetString(3);
        var recordedAt = reader.IsDBNull(4) ? DateTimeOffset.MinValue : new DateTimeOffset(reader.GetDateTime(4));
        if (reader.GetInt32(5) > KrptVersionDeployedProducer.MaximumResultBytes)
            throw new InvalidOperationException("Executor receipt exceeds its size limit.");
        return new(tenantId, correlationId, runbook, phase, result, digest, recordedAt,
            $"executor_persistence.runs/{Uri.EscapeDataString(_database)}/{tenant:D}/{correlation:D}");
    }
}
