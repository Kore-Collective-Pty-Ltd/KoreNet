using System.Data;
using System.Data.Common;
using System.Text.Json;

namespace KoreNet.OmegaEngine.TruthMesh;

/// <summary>
/// MSSQL persistence for the truth mesh — schema omega_truth
/// (migrations-sql/omega-truth-store.sql). Append-only: every committed
/// <see cref="TruthObject"/> version inserts a new row carrying its
/// cryptographic commitment, so the table is the durable audit trail and the
/// in-memory <see cref="TruthGraph"/> can be rehydrated on startup.
/// The host injects the authenticated <see cref="DbConnection"/>; this class
/// owns no credentials.
/// </summary>
public sealed class SqlTruthStore
{
    private const string Schema = "omega_truth";
    private static readonly JsonSerializerOptions Json = new();

    private readonly DbConnection _connection;

    public SqlTruthStore(DbConnection connection) => _connection = connection;

    /// <summary>Persists one committed truth-object version. Idempotent per (event_id, version).</summary>
    public async Task SaveAsync(TruthObject obj)
    {
        await EnsureOpenAsync();
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = $"""
            IF NOT EXISTS (SELECT 1 FROM {Schema}.objects WHERE event_id = @e AND version = @v)
            INSERT INTO {Schema}.objects (event_id, version, transaction_id, commitment, object_json, recorded_at)
            VALUES (@e, @v, @t, @c, @j, @r);
            """;
        Bind(cmd, "@e", obj.EventId);
        Bind(cmd, "@v", obj.Version);
        Bind(cmd, "@t", obj.TransactionId);
        Bind(cmd, "@c", TruthObjectCommitment.Of(obj));
        Bind(cmd, "@j", JsonSerializer.Serialize(obj, Json));
        Bind(cmd, "@r", obj.RecordedAt);
        await cmd.ExecuteNonQueryAsync();
    }

    /// <summary>All committed versions in record order — the hydration source for <see cref="TruthGraph"/>.</summary>
    public async Task<IReadOnlyList<TruthObject>> LoadAllAsync()
    {
        await EnsureOpenAsync();
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = $"SELECT object_json FROM {Schema}.objects ORDER BY recorded_at, event_id, version;";
        var objects = new List<TruthObject>();
        await using var r = await cmd.ExecuteReaderAsync();
        while (await r.ReadAsync())
        {
            var json = r.GetString(0);
            var obj = JsonSerializer.Deserialize<TruthObject>(json, Json);
            if (obj is not null) objects.Add(obj);
        }
        return objects;
    }

    private async Task EnsureOpenAsync()
    {
        if (_connection.State != ConnectionState.Open) await _connection.OpenAsync();
    }

    private static void Bind(DbCommand cmd, string name, object value)
    {
        var p = cmd.CreateParameter();
        p.ParameterName = name;
        p.Value = value;
        cmd.Parameters.Add(p);
    }
}
