namespace KoreNet.Ops.Domain.Services;

using System.Text.Json;
using KoreNet.Ops.Domain.Interfaces;

/// <summary>
/// PRODUCTION: PostgreSQL-backed connector telemetry store.
/// Version 7.7.7 — No InMemory fallback.
/// </summary>
public sealed class PostgresConnectorTelemetryStore : IConnectorTelemetryStore
{
    private readonly string _connectionString;

    public PostgresConnectorTelemetryStore(string connectionString)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString),
            "[PRODUCTION ENFORCEMENT] Connector Telemetry Store requires a PostgreSQL connection string.");
    }

    public async Task RecordExecutionAsync(ConnectorExecutionRecord record, CancellationToken ct = default)
    {
        await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"INSERT INTO connector_telemetry (connector_id, timestamp, record_json)
            VALUES (@connectorId, @ts, @json)";
        cmd.Parameters.AddWithValue("connectorId", record.ConnectorId);
        cmd.Parameters.AddWithValue("ts", record.Timestamp);
        cmd.Parameters.AddWithValue("json", JsonSerializer.Serialize(record));
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task<IReadOnlyList<ConnectorExecutionRecord>> GetRecordsInWindowAsync(
        string connectorId,
        DateTimeOffset windowStart,
        DateTimeOffset windowEnd,
        CancellationToken ct = default)
    {
        await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"SELECT record_json FROM connector_telemetry 
            WHERE connector_id = @connectorId AND timestamp >= @windowStart AND timestamp <= @windowEnd
            ORDER BY timestamp";
        cmd.Parameters.AddWithValue("connectorId", connectorId);
        cmd.Parameters.AddWithValue("windowStart", windowStart);
        cmd.Parameters.AddWithValue("windowEnd", windowEnd);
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
