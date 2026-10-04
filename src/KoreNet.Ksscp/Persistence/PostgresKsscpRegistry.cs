using System.Text.Json;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Registry;
using Npgsql;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreNet.Ksscp.Persistence;

/// <summary>
/// Postgres-backed <see cref="IKsscpRegistry{T}"/>. One shared table:
/// <c>ksscp_registry(registry text, id text, payload jsonb, updated_at timestamptz)</c>.
/// Records are stored as serialized JSON documents so every typed and generic
/// registry persists through the same shape.
/// </summary>
public sealed class PostgresKsscpRegistry<T> : IKsscpRegistry<T>
{
    private static readonly JsonSerializerOptions Json = KsscpJson.Options;

    private readonly string _connectionString;
    private readonly IKsscpEventSink _events;
    private readonly string _eventType;
    private bool _schemaEnsured;

    public string Name { get; }

    public PostgresKsscpRegistry(string name, string connectionString, IKsscpEventSink events, string? eventType = null)
    {
        Name = name;
        _connectionString = connectionString;
        _events = events;
        _eventType = eventType ?? $"KRPT.REGISTRY.{name.ToUpperInvariant()}_CHANGED";
    }

    /// <summary>Creates the shared registry table if absent. Called lazily on first use.</summary>
    public async Task EnsureSchemaAsync(DbConnection conn, CancellationToken ct)
    {
        var ddl = KoreDb.IsSqlServer(KoreDb.Provider())
            ? """
            IF OBJECT_ID(N'dbo.ksscp_registry', 'U') IS NULL
            CREATE TABLE dbo.ksscp_registry (
                registry    nvarchar(450)    NOT NULL,
                id          nvarchar(450)    NOT NULL,
                payload     nvarchar(max)    NOT NULL,
                updated_at  datetimeoffset   NOT NULL DEFAULT SYSUTCDATETIME(),
                PRIMARY KEY (registry, id)
            );
            """
            : """
            CREATE TABLE IF NOT EXISTS ksscp_registry (
                registry    text        NOT NULL,
                id          text        NOT NULL,
                payload     jsonb       NOT NULL,
                updated_at  timestamptz NOT NULL DEFAULT now(),
                PRIMARY KEY (registry, id)
            );
            """;
        await using var cmd = conn.Command(ddl);
        await cmd.ExecuteNonQueryAsync(ct);
        _schemaEnsured = true;
    }

    private async Task<DbConnection> OpenAsync(CancellationToken ct)
    {
        var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        if (!_schemaEnsured)
            await EnsureSchemaAsync(conn, ct);
        return conn;
    }

    public async Task<T?> GetAsync(string id, CancellationToken ct = default)
    {
        await using var conn = await OpenAsync(ct);
        const string sql = "SELECT payload FROM ksscp_registry WHERE registry = @r AND id = @i";
        await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
        cmd.AddParam("r", Name);
        cmd.AddParam("i", id);
        var payload = await cmd.ExecuteScalarAsync(ct) as string;
        return payload is null ? default : JsonSerializer.Deserialize<T>(payload, Json);
    }

    public async Task<IReadOnlyList<T>> ListAsync(CancellationToken ct = default)
    {
        await using var conn = await OpenAsync(ct);
        const string sql = "SELECT payload FROM ksscp_registry WHERE registry = @r";
        await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
        cmd.AddParam("r", Name);
        var results = new List<T>();
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            var item = JsonSerializer.Deserialize<T>(reader.GetString(0), Json);
            if (item is not null)
                results.Add(item);
        }
        return results;
    }

    public async Task PutAsync(string id, T record, string correlationId, CancellationToken ct = default)
    {
        await using var conn = await OpenAsync(ct);
        var sql = KoreDb.IsSqlServer(KoreDb.Provider())
            ? """
            MERGE dbo.ksscp_registry AS t
            USING (SELECT @r AS registry, @i AS id, @p AS payload) AS s
            ON t.registry = s.registry AND t.id = s.id
            WHEN MATCHED THEN UPDATE SET payload = s.payload, updated_at = SYSUTCDATETIME()
            WHEN NOT MATCHED THEN INSERT (registry, id, payload, updated_at)
                VALUES (s.registry, s.id, s.payload, SYSUTCDATETIME());
            """
            : """
            INSERT INTO ksscp_registry (registry, id, payload, updated_at)
            VALUES (@r, @i, @p::jsonb, now())
            ON CONFLICT (registry, id)
            DO UPDATE SET payload = @p::jsonb, updated_at = now();
            """;
        await using var cmd = conn.Command(sql);
        cmd.AddParam("r", Name);
        cmd.AddParam("i", id);
        cmd.AddParam("p", JsonSerializer.Serialize(record, Json));
        await cmd.ExecuteNonQueryAsync(ct);

        await _events.EmitAsync(new KsscpEvent
        {
            EventType = _eventType,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string> { ["registry"] = Name, ["recordId"] = id }
        }, ct);
    }
}
