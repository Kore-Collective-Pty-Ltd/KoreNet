using System.Collections.Concurrent;
using System.Text.Json;
using KoreNet.Genesis.Models;
using System.Data.Common;
using KoreNet.Common.Persistence;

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
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql(@"INSERT INTO ledger.genesis_anchors (epoch_id, state, anchored_at_utc, anchor_json)
            VALUES (@epochId, @state, @anchoredAt, @json) RETURNING id", null, "korenet_fabric");
        cmd.AddParam("epochId", anchor.EpochId);
        cmd.AddParam("state", anchor.State.ToString());
        cmd.AddParam("anchoredAt", anchor.AnchoredAtUtc);
        cmd.AddParam("json", JsonSerializer.Serialize(anchor));
        var id = await cmd.ExecuteScalarAsync(ct);
        anchor.Id = Convert.ToInt64(id);
    }

    public async Task<GenesisAnchorRecord?> GetCurrentEpochAsync(CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql("SELECT anchor_json FROM ledger.genesis_anchors WHERE state = 'ANCHORED' ORDER BY anchored_at_utc DESC LIMIT 1", null, "korenet_fabric");
        var json = await cmd.ExecuteScalarAsync(ct) as string;
        return json != null ? JsonSerializer.Deserialize<GenesisAnchorRecord>(json) : null;
    }

    public async Task<GenesisAnchorRecord?> GetEpochByIdAsync(string epochId, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql("SELECT anchor_json FROM ledger.genesis_anchors WHERE epoch_id = @epochId", null, "korenet_fabric");
        cmd.AddParam("epochId", epochId);
        var json = await cmd.ExecuteScalarAsync(ct) as string;
        return json != null ? JsonSerializer.Deserialize<GenesisAnchorRecord>(json) : null;
    }

    public async Task<List<GenesisAnchorRecord>> GetEpochHistoryAsync(int limit = 100, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql("SELECT anchor_json FROM ledger.genesis_anchors ORDER BY anchored_at_utc DESC LIMIT @limit", null, "korenet_fabric");
        cmd.AddParam("limit", limit);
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
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql("UPDATE ledger.genesis_anchors SET state = 'SUPERSEDED' WHERE epoch_id = @epochId", null, "korenet_fabric");
        cmd.AddParam("epochId", epochId);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task UpdateEpochStateAsync(GenesisAnchorRecord anchor, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql("UPDATE ledger.genesis_anchors SET state = @state, anchor_json = @json WHERE epoch_id = @epochId", null, "korenet_fabric");
        cmd.AddParam("state", anchor.State.ToString());
        cmd.AddParam("json", JsonSerializer.Serialize(anchor));
        cmd.AddParam("epochId", anchor.EpochId);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task InsertAuditLogAsync(GenesisAuditLogEntry entry, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql(@"INSERT INTO genesis_audit_logs (epoch_id, timestamp_utc, entry_json)
            VALUES (@epochId, @ts, @json) RETURNING id", null, "korenet_fabric");
        cmd.AddParam("epochId", entry.EpochId);
        cmd.AddParam("ts", entry.TimestampUtc);
        cmd.AddParam("json", JsonSerializer.Serialize(entry));
        var id = await cmd.ExecuteScalarAsync(ct);
        entry.Id = Convert.ToInt64(id);
    }

    public IEnumerable<GenesisAuditLogEntry> GetAuditLogs(string epochId)
    {
        using var conn = KoreDb.CreateResolved(_connectionString);
        conn.Open();
        if (!KoreDb.RelationExistsAsync(conn, null, "genesis_audit_logs").GetAwaiter().GetResult())
            return new List<GenesisAuditLogEntry>();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql("SELECT entry_json FROM genesis_audit_logs WHERE epoch_id = @epochId ORDER BY timestamp_utc", null, "korenet_fabric");
        cmd.AddParam("epochId", epochId);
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
        using var conn = KoreDb.CreateResolved(_connectionString);
        conn.Open();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql("SELECT anchor_json FROM ledger.genesis_anchors ORDER BY id", null, "korenet_fabric");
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
        using var conn = KoreDb.CreateResolved(_connectionString);
        conn.Open();
        foreach (var anchor in anchors)
        {
            using var cmd = conn.CreateCommand();
            cmd.CommandText = KoreDb.Sql(@"INSERT INTO ledger.genesis_anchors (epoch_id, state, anchored_at_utc, anchor_json)
                VALUES (@epochId, @state, @anchoredAt, @json) ON CONFLICT (epoch_id) DO NOTHING", null, "korenet_fabric");
            cmd.AddParam("epochId", anchor.EpochId);
            cmd.AddParam("state", anchor.State.ToString());
            cmd.AddParam("anchoredAt", anchor.AnchoredAtUtc);
            cmd.AddParam("json", JsonSerializer.Serialize(anchor));
            cmd.ExecuteNonQuery();
        }
    }
}
