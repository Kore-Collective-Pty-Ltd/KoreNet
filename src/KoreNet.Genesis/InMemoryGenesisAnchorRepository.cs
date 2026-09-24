using System.Collections.Concurrent;
using System.Text.Json;
using KoreNet.Genesis.Models;

namespace KoreNet.Genesis;

/// <summary>
/// PRODUCTION: PostgreSQL-backed Genesis Anchor Repository.
/// Provides append-only storage with full persistence.
/// Version: 7.7.7 - Phase 1 Genesis Anchoring
/// </summary>
public class PostgresGenesisAnchorRepository : IGenesisAnchorRepository
{
    private readonly string _connectionString;

    public PostgresGenesisAnchorRepository(string connectionString)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString),
            "[PRODUCTION ENFORCEMENT] Genesis Anchor Repository requires a PostgreSQL connection string.");
    }

    public async Task InsertAnchorAsync(GenesisAnchorRecord anchor, CancellationToken ct = default)
    {
        await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"INSERT INTO genesis_anchors (epoch_id, state, anchored_at_utc, anchor_json)
            VALUES (@epochId, @state, @anchoredAt, @json) RETURNING id";
        cmd.Parameters.AddWithValue("epochId", anchor.EpochId);
        cmd.Parameters.AddWithValue("state", anchor.State.ToString());
        cmd.Parameters.AddWithValue("anchoredAt", anchor.AnchoredAtUtc);
        cmd.Parameters.AddWithValue("json", JsonSerializer.Serialize(anchor));
        var id = await cmd.ExecuteScalarAsync(ct);
        anchor.Id = Convert.ToInt64(id);
    }

    public async Task<GenesisAnchorRecord?> GetCurrentEpochAsync(CancellationToken ct = default)
    {
        await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT anchor_json FROM genesis_anchors WHERE state = 'ANCHORED' ORDER BY anchored_at_utc DESC LIMIT 1";
        var json = await cmd.ExecuteScalarAsync(ct) as string;
        return json != null ? JsonSerializer.Deserialize<GenesisAnchorRecord>(json) : null;
    }

    public async Task<GenesisAnchorRecord?> GetEpochByIdAsync(string epochId, CancellationToken ct = default)
    {
        await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT anchor_json FROM genesis_anchors WHERE epoch_id = @epochId";
        cmd.Parameters.AddWithValue("epochId", epochId);
        var json = await cmd.ExecuteScalarAsync(ct) as string;
        return json != null ? JsonSerializer.Deserialize<GenesisAnchorRecord>(json) : null;
    }

    public async Task<List<GenesisAnchorRecord>> GetEpochHistoryAsync(int limit = 100, CancellationToken ct = default)
    {
        await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT anchor_json FROM genesis_anchors ORDER BY anchored_at_utc DESC LIMIT @limit";
        cmd.Parameters.AddWithValue("limit", limit);
        var results = new List<GenesisAnchorRecord>();
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            var json = reader.GetString(0);
            var record = JsonSerializer.Deserialize<GenesisAnchorRecord>(json);
            if (record != null) results.Add(record);
        }
        return results;
    }

    public async Task MarkEpochSupersededAsync(string epochId, CancellationToken ct = default)
    {
        await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "UPDATE genesis_anchors SET state = 'SUPERSEDED' WHERE epoch_id = @epochId";
        cmd.Parameters.AddWithValue("epochId", epochId);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task UpdateEpochStateAsync(GenesisAnchorRecord anchor, CancellationToken ct = default)
    {
        await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "UPDATE genesis_anchors SET state = @state, anchor_json = @json WHERE epoch_id = @epochId";
        cmd.Parameters.AddWithValue("state", anchor.State.ToString());
        cmd.Parameters.AddWithValue("json", JsonSerializer.Serialize(anchor));
        cmd.Parameters.AddWithValue("epochId", anchor.EpochId);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task InsertAuditLogAsync(GenesisAuditLogEntry entry, CancellationToken ct = default)
    {
        await using var conn = new Npgsql.NpgsqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"INSERT INTO genesis_audit_logs (epoch_id, timestamp_utc, entry_json)
            VALUES (@epochId, @ts, @json) RETURNING id";
        cmd.Parameters.AddWithValue("epochId", entry.EpochId);
        cmd.Parameters.AddWithValue("ts", entry.TimestampUtc);
        cmd.Parameters.AddWithValue("json", JsonSerializer.Serialize(entry));
        var id = await cmd.ExecuteScalarAsync(ct);
        entry.Id = Convert.ToInt64(id);
    }

    public IEnumerable<GenesisAuditLogEntry> GetAuditLogs(string epochId)
    {
        using var conn = new Npgsql.NpgsqlConnection(_connectionString);
        conn.Open();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT entry_json FROM genesis_audit_logs WHERE epoch_id = @epochId ORDER BY timestamp_utc";
        cmd.Parameters.AddWithValue("epochId", epochId);
        var results = new List<GenesisAuditLogEntry>();
        using var reader = cmd.ExecuteReader();
        while (reader.Read())
        {
            var json = reader.GetString(0);
            var entry = JsonSerializer.Deserialize<GenesisAuditLogEntry>(json);
            if (entry != null) results.Add(entry);
        }
        return results;
    }

    public IEnumerable<GenesisAnchorRecord> ExportAll()
    {
        using var conn = new Npgsql.NpgsqlConnection(_connectionString);
        conn.Open();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT anchor_json FROM genesis_anchors ORDER BY id";
        var results = new List<GenesisAnchorRecord>();
        using var reader = cmd.ExecuteReader();
        while (reader.Read())
        {
            var json = reader.GetString(0);
            var record = JsonSerializer.Deserialize<GenesisAnchorRecord>(json);
            if (record != null) results.Add(record);
        }
        return results;
    }

    public void ImportAll(IEnumerable<GenesisAnchorRecord> anchors)
    {
        using var conn = new Npgsql.NpgsqlConnection(_connectionString);
        conn.Open();
        foreach (var anchor in anchors)
        {
            using var cmd = conn.CreateCommand();
            cmd.CommandText = @"INSERT INTO genesis_anchors (epoch_id, state, anchored_at_utc, anchor_json)
                VALUES (@epochId, @state, @anchoredAt, @json) ON CONFLICT (epoch_id) DO NOTHING";
            cmd.Parameters.AddWithValue("epochId", anchor.EpochId);
            cmd.Parameters.AddWithValue("state", anchor.State.ToString());
            cmd.Parameters.AddWithValue("anchoredAt", anchor.AnchoredAtUtc);
            cmd.Parameters.AddWithValue("json", JsonSerializer.Serialize(anchor));
            cmd.ExecuteNonQuery();
        }
    }
}
