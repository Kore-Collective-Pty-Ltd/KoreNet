using System.Data;
using System.Data.Common;

namespace KoreNet.OmegaEngine.EndState;

/// <summary>
/// MSSQL-backed <see cref="IRemediationActionStore"/> — schema omega_endstate,
/// table remediation_actions (migrations-sql/omega-endstate-store.sql §2).
/// Append-only; the host injects the authenticated <see cref="DbConnection"/>.
/// </summary>
public sealed class SqlRemediationActionStore : IRemediationActionStore
{
    private const string Schema = "omega_endstate";
    private readonly DbConnection _connection;

    public SqlRemediationActionStore(DbConnection connection) => _connection = connection;

    public string PersistenceMode => $"mssql:{Schema}";

    public async Task SaveAsync(OmegaRemediationAction action, CancellationToken cancellationToken = default)
    {
        await EnsureOpenAsync(cancellationToken);
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = $"""
            INSERT INTO {Schema}.remediation_actions
                (action_id, catalogue_id, action, actor, outcome, detail, recorded_at)
            VALUES (@id, @c, @a, @actor, @o, @d, @t);
            """;
        Bind(cmd, "@id", action.ActionId);
        Bind(cmd, "@c", action.CatalogueId);
        Bind(cmd, "@a", action.Action);
        Bind(cmd, "@actor", action.Actor);
        Bind(cmd, "@o", action.Outcome);
        Bind(cmd, "@d", (object?)action.Detail ?? DBNull.Value);
        Bind(cmd, "@t", action.RecordedAt);
        await cmd.ExecuteNonQueryAsync(cancellationToken);
    }

    public async Task<IReadOnlyList<OmegaRemediationAction>> GetHistoryAsync(
        string catalogueId, CancellationToken cancellationToken = default)
    {
        var items = new List<OmegaRemediationAction>();
        await EnsureOpenAsync(cancellationToken);
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = $"""
            SELECT action_id, catalogue_id, action, actor, outcome, detail, recorded_at
            FROM {Schema}.remediation_actions WHERE catalogue_id = @c ORDER BY recorded_at, id;
            """;
        Bind(cmd, "@c", catalogueId);
        await using var r = await cmd.ExecuteReaderAsync(cancellationToken);
        while (await r.ReadAsync(cancellationToken))
            items.Add(Read(r));
        return items;
    }

    public async Task<IReadOnlyDictionary<string, OmegaRemediationAction>> GetLatestAsync(
        CancellationToken cancellationToken = default)
    {
        var items = new Dictionary<string, OmegaRemediationAction>(StringComparer.Ordinal);
        await EnsureOpenAsync(cancellationToken);
        await using var cmd = _connection.CreateCommand();
        cmd.CommandText = $"""
            SELECT action_id, catalogue_id, action, actor, outcome, detail, recorded_at
            FROM {Schema}.remediation_actions a
            WHERE a.id = (SELECT MAX(x.id) FROM {Schema}.remediation_actions x WHERE x.catalogue_id = a.catalogue_id);
            """;
        await using var r = await cmd.ExecuteReaderAsync(cancellationToken);
        while (await r.ReadAsync(cancellationToken))
        {
            var a = Read(r);
            items[a.CatalogueId] = a;
        }
        return items;
    }

    private static OmegaRemediationAction Read(DbDataReader r) => new(
        r.GetString(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetString(4),
        r.IsDBNull(5) ? null : r.GetString(5), r.GetFieldValue<DateTimeOffset>(6));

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
