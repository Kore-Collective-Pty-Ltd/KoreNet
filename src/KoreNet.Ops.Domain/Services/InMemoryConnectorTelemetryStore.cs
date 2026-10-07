using System.Data.Common;
using KoreNet.Common.Persistence;
namespace KoreNet.Ops.Domain.Services;

using System.Text.Json;
using KoreNet.Ops.Domain.Interfaces;

/// <summary>
/// PRODUCTION: managed-store connector telemetry store (provider via KoreDb —
/// SQL Server under the MSSQL-only estate; legacy pg arm retained until WO-2026-1005 WS-07).
/// Version 7.7.7 — No InMemory fallback.
/// </summary>
public sealed class PostgresConnectorTelemetryStore : IConnectorTelemetryStore
{
    private readonly string _connectionString;

    public PostgresConnectorTelemetryStore(string connectionString)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString),
            "[PRODUCTION ENFORCEMENT] Connector Telemetry Store requires a database connection string.");
    }

    public async Task RecordExecutionAsync(ConnectorExecutionRecord record, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql(@"INSERT INTO connector_telemetry (connector_id, timestamp, record_json)
            VALUES (@connectorId, @ts, @json)", null, null);
        cmd.AddParam("connectorId", record.ConnectorId);
        cmd.AddParam("ts", record.Timestamp);
        cmd.AddParam("json", JsonSerializer.Serialize(record));
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task<IReadOnlyList<ConnectorExecutionRecord>> GetRecordsInWindowAsync(
        string connectorId,
        DateTimeOffset windowStart,
        DateTimeOffset windowEnd,
        CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql(@"SELECT record_json FROM connector_telemetry
            WHERE connector_id = @connectorId AND timestamp >= @windowStart AND timestamp <= @windowEnd
            ORDER BY timestamp", null, null);
        cmd.AddParam("connectorId", connectorId);
        cmd.AddParam("windowStart", windowStart);
        cmd.AddParam("windowEnd", windowEnd);
        var results = new List<ConnectorExecutionRecord>();
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            var json = reader.GetString(0);
            var rec = JsonSerializer.Deserialize<ConnectorExecutionRecord>(json);
            if (rec != null) results.Add(rec);
        }
        return results;
    }
}
