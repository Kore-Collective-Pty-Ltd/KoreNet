using System.Data;
using System.Data.Common;
using System.Text.Json;

namespace KoreNet.OmegaEngine.Cascades;

/// <summary>
/// MSSQL-backed <see cref="ICascadeStore"/>. Talks to an injected
/// <see cref="DbConnection"/> so the host supplies the authenticated
/// connection (Key Vault / Workload Identity per house rules) — this class
/// never owns credentials. Schema: migrations-sql/omega-cascade-store.sql.
/// </summary>
public sealed class SqlCascadeStore : ICascadeStore
{
    private const string Schema = "omega_cascade";
    private static readonly JsonSerializerOptions Json = new() { IncludeFields = false };

    private readonly DbConnection _connection;

    public SqlCascadeStore(DbConnection connection) => _connection = connection;

    public async Task<bool> TryRecordEventAsync(string eventId)
    {
        // Atomic conditional insert — a duplicate EventId affects 0 rows.
        const string sql = $"""
            INSERT INTO {Schema}.events (event_id, recorded_at)
            SELECT @id, SYSDATETIMEOFFSET()
            WHERE NOT EXISTS (SELECT 1 FROM {Schema}.events WHERE event_id = @id);
            """;
        var affected = await ExecuteNonQueryAsync(sql, cmd =>
            cmd.Parameters.Add(Param(cmd, "@id", eventId)));
        return affected > 0;
    }

    public Task AppendAuditAsync(CascadeAuditEntry entry) =>
        ExecuteNonQueryAsync(
            $"INSERT INTO {Schema}.audit (event_id, stage_id, action, detail, at) VALUES (@e, @s, @a, @d, @t);",
            cmd =>
            {
                cmd.Parameters.Add(Param(cmd, "@e", entry.EventId));
                cmd.Parameters.Add(Param(cmd, "@s", entry.StageId));
                cmd.Parameters.Add(Param(cmd, "@a", entry.Action));
                cmd.Parameters.Add(Param(cmd, "@d", (object?)entry.Detail ?? DBNull.Value));
                cmd.Parameters.Add(Param(cmd, "@t", entry.At));
            });

    public Task DeadLetterAsync(CascadeEvent evt, CascadeStage stage, string reason) =>
        ExecuteNonQueryAsync(
            $"INSERT INTO {Schema}.dead_letters (event_id, stage_id, reason, event_json, stage_json, at) VALUES (@e, @s, @r, @ej, @sj, @t);",
            cmd =>
            {
                cmd.Parameters.Add(Param(cmd, "@e", evt.EventId));
                cmd.Parameters.Add(Param(cmd, "@s", stage.StageId));
                cmd.Parameters.Add(Param(cmd, "@r", reason));
                cmd.Parameters.Add(Param(cmd, "@ej", JsonSerializer.Serialize(evt, Json)));
                cmd.Parameters.Add(Param(cmd, "@sj", JsonSerializer.Serialize(stage, Json)));
                cmd.Parameters.Add(Param(cmd, "@t", DateTimeOffset.UtcNow));
            });

    public Task SaveRunAsync(CascadeRun run) =>
        ExecuteNonQueryAsync(
            $"""
            MERGE {Schema}.runs WITH (HOLDLOCK) AS t
            USING (SELECT @e AS event_id) AS s ON t.event_id = s.event_id
            WHEN MATCHED THEN UPDATE SET run_id = @r, family = @f, status = @st, stages_json = @j, updated_at = SYSDATETIMEOFFSET()
            WHEN NOT MATCHED THEN INSERT (event_id, run_id, family, status, stages_json, updated_at)
                VALUES (@e, @r, @f, @st, @j, SYSDATETIMEOFFSET());
            """,
            cmd =>
            {
                cmd.Parameters.Add(Param(cmd, "@e", run.EventId));
                cmd.Parameters.Add(Param(cmd, "@r", run.RunId));
                cmd.Parameters.Add(Param(cmd, "@f", run.Family.ToString()));
                cmd.Parameters.Add(Param(cmd, "@st", run.Status.ToString()));
                cmd.Parameters.Add(Param(cmd, "@j", JsonSerializer.Serialize(run.Stages, Json)));
            });

    public async Task<CascadeRun?> GetRunAsync(string eventId)
    {
        await EnsureOpenAsync();
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = $"SELECT run_id, family, status, stages_json FROM {Schema}.runs WHERE event_id = @e;";
        cmd.Parameters.Add(Param(cmd, "@e", eventId));
        await using var reader = await cmd.ExecuteReaderAsync();
        if (!await reader.ReadAsync()) return null;

        var stages = JsonSerializer.Deserialize<List<StageRecord>>(reader.GetString(3), Json) ?? [];
        return new CascadeRun(
            reader.GetString(0), eventId,
            Enum.Parse<CascadeFamily>(reader.GetString(1)),
            Enum.Parse<RunStatus>(reader.GetString(2)),
            stages);
    }

    public async Task<IReadOnlyList<CascadeAuditEntry>> AuditTrailAsync(string eventId)
    {
        var entries = new List<CascadeAuditEntry>();
        await EnsureOpenAsync();
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = $"SELECT stage_id, action, detail, at FROM {Schema}.audit WHERE event_id = @e ORDER BY id;";
        cmd.Parameters.Add(Param(cmd, "@e", eventId));
        await using var reader = await cmd.ExecuteReaderAsync();
        while (await reader.ReadAsync())
        {
            entries.Add(new CascadeAuditEntry(
                eventId, reader.GetString(0), reader.GetString(1),
                reader.IsDBNull(2) ? "" : reader.GetString(2),
                reader.GetFieldValue<DateTimeOffset>(3)));
        }
        return entries;
    }

    public async Task<IReadOnlyList<(CascadeEvent Event, CascadeStage Stage, string Reason)>> DeadLettersAsync()
    {
        var items = new List<(CascadeEvent, CascadeStage, string)>();
        await EnsureOpenAsync();
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = $"SELECT event_json, stage_json, reason FROM {Schema}.dead_letters ORDER BY id;";
        await using var reader = await cmd.ExecuteReaderAsync();
        while (await reader.ReadAsync())
        {
            var evt = JsonSerializer.Deserialize<CascadeEvent>(reader.GetString(0), Json)!;
            var stage = JsonSerializer.Deserialize<CascadeStage>(reader.GetString(1), Json)!;
            items.Add((evt, stage, reader.GetString(2)));
        }
        return items;
    }

    private async Task<int> ExecuteNonQueryAsync(string sql, Action<DbCommand> bind)
    {
        await EnsureOpenAsync();
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = sql;
        bind(cmd);
        return await cmd.ExecuteNonQueryAsync();
    }

    private async Task EnsureOpenAsync()
    {
        if (_connection.State != ConnectionState.Open)
            await _connection.OpenAsync();
    }

    private static DbParameter Param(DbCommand cmd, string name, object value)
    {
        var p = cmd.CreateParameter();
        p.ParameterName = name;
        p.Value = value;
        return p;
    }
}
