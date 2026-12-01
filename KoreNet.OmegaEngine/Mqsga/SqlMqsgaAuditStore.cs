using System.Data;
using System.Data.Common;
using System.Text.Json;

namespace KoreNet.OmegaEngine.Mqsga;

/// <summary>
/// MSSQL-backed <see cref="IMqsgaAuditStore"/> — schema omega_mqsga
/// (migrations-sql/omega-mqsga-audit-store.sql). The host injects the
/// authenticated <see cref="DbConnection"/>; this class owns no credentials.
/// Reports insert once — there is no update path, the seal commits to content.
/// </summary>
public sealed class SqlMqsgaAuditStore : IMqsgaAuditStore
{
    private const string Schema = "omega_mqsga";
    private static readonly JsonSerializerOptions Json = new();

    private readonly DbConnection _connection;

    public SqlMqsgaAuditStore(DbConnection connection) => _connection = connection;

    public string PersistenceMode => $"mssql:{Schema}";

    public async Task<MqsgaAuditReport?> GetAsync(string auditId, CancellationToken cancellationToken = default)
    {
        await EnsureOpenAsync(cancellationToken);
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = $"SELECT report_json FROM {Schema}.audits WHERE audit_id = @id;";
        Bind(cmd, "@id", auditId);
        var json = await cmd.ExecuteScalarAsync(cancellationToken) as string;
        return json is null ? null : JsonSerializer.Deserialize<MqsgaAuditReport>(json, Json);
    }

    public async Task<IReadOnlyList<MqsgaAuditReport>> GetAllAsync(CancellationToken cancellationToken = default)
    {
        var items = new List<MqsgaAuditReport>();
        await EnsureOpenAsync(cancellationToken);
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = $"SELECT report_json FROM {Schema}.audits ORDER BY completed_at DESC, audit_id;";
        await using var r = await cmd.ExecuteReaderAsync(cancellationToken);
        while (await r.ReadAsync(cancellationToken))
            items.Add(JsonSerializer.Deserialize<MqsgaAuditReport>(r.GetString(0), Json)!);
        return items;
    }

    public async Task<IReadOnlyList<MqsgaAuditReport>> GetBySubjectAsync(
        string subjectId, CancellationToken cancellationToken = default)
    {
        var items = new List<MqsgaAuditReport>();
        await EnsureOpenAsync(cancellationToken);
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = $"SELECT report_json FROM {Schema}.audits WHERE subject_id = @s ORDER BY completed_at, audit_id;";
        Bind(cmd, "@s", subjectId);
        await using var r = await cmd.ExecuteReaderAsync(cancellationToken);
        while (await r.ReadAsync(cancellationToken))
            items.Add(JsonSerializer.Deserialize<MqsgaAuditReport>(r.GetString(0), Json)!);
        return items;
    }

    public async Task SaveAsync(MqsgaAuditReport report, CancellationToken cancellationToken = default)
    {
        await EnsureOpenAsync(cancellationToken);
        await using var cmd = _connection.CreateCommand();
        // PK violation surfaces as an error — audits are immutable, never upserted.
        cmd.CommandText = $"""
            INSERT INTO {Schema}.audits
                (audit_id, kind, subject_id, auditor_identity, outcome, audit_complete, completed_at, report_json, recorded_at)
            VALUES (@id, @k, @s, @a, @o, @c, @t, @j, SYSDATETIMEOFFSET());
            """;
        Bind(cmd, "@id", report.AuditId);
        Bind(cmd, "@k", report.Kind.ToString());
        Bind(cmd, "@s", report.SubjectId);
        Bind(cmd, "@a", report.AuditorIdentity);
        Bind(cmd, "@o", report.Outcome.ToString());
        Bind(cmd, "@c", report.AuditComplete);
        Bind(cmd, "@t", report.CompletedAt);
        Bind(cmd, "@j", JsonSerializer.Serialize(report, Json));
        await cmd.ExecuteNonQueryAsync(cancellationToken);
    }

    private async Task EnsureOpenAsync(CancellationToken cancellationToken)
    {
        if (_connection.State != ConnectionState.Open)
            await _connection.OpenAsync(cancellationToken);
    }

    private static void Bind(DbCommand cmd, string name, object value)
    {
        var p = cmd.CreateParameter();
        p.ParameterName = name;
        p.Value = value;
        cmd.Parameters.Add(p);
    }
}
