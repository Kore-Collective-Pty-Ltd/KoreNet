using Dapper;
using KoreNet.Common.Persistence;
using KoreNet.Settlement.StateMachine.Models;
using System.Data.Common;
using System.Text.Json;

namespace KoreNet.Settlement.StateMachine.Services;

/// <summary>
/// Postgres-backed settlement ledger.  Table: settlement_records (id, data jsonb).
/// Provider-dual: on SqlServer writes go to settlement.settlement_records via MERGE.
/// </summary>
public sealed class PostgresSettlementRepository : ISettlementRepository
{
    private readonly IConfiguration _config;
    private readonly string _connStr;
    private readonly bool _sqlServer;
    private static readonly JsonSerializerOptions _json = new(JsonSerializerDefaults.Web);

    public PostgresSettlementRepository(IConfiguration config)
    {
        _config = config;
        _connStr = config["Postgres:ConnectionString"]
            ?? throw new InvalidOperationException("Postgres:ConnectionString is required");
        _sqlServer = KoreDb.IsSqlServer(KoreDb.Provider(config));
    }

    private DbConnection Open() => KoreDb.CreateResolved(_connStr, _config);

    public async Task<SettlementRecord?> GetAsync(string id, CancellationToken ct = default)
    {
        await using var conn = Open();
        var json = await conn.QuerySingleOrDefaultAsync<string>(
            _sqlServer
                ? "SELECT data FROM settlement.settlement_records WHERE id = @id"
                : "SELECT data FROM settlement_records WHERE id = @id",
            new { id });
        return json is null ? null : JsonSerializer.Deserialize<SettlementRecord>(json, _json);
    }

    public async Task SaveAsync(SettlementRecord record, CancellationToken ct = default)
    {
        await using var conn = Open();
        var json = JsonSerializer.Serialize(record, _json);
        var parameters = new
        {
            id             = record.Id,
            state          = record.State.ToString(),
            correlationId  = record.CorrelationId,
            createdAt      = record.CreatedAt,
            updatedAt      = record.UpdatedAt,
            data           = json
        };
        if (_sqlServer)
        {
            await conn.ExecuteAsync(
                """
                MERGE INTO settlement.settlement_records AS t
                USING (SELECT @id AS id) AS s ON t.id = s.id
                WHEN MATCHED THEN UPDATE SET
                    t.state      = @state,
                    t.updated_at = @updatedAt,
                    t.data       = @data
                WHEN NOT MATCHED THEN INSERT (id, state, correlation_id, created_at, updated_at, data)
                    VALUES (@id, @state, @correlationId, @createdAt, @updatedAt, @data);
                """,
                parameters);
            return;
        }
        await conn.ExecuteAsync(
            """
            INSERT INTO settlement_records (id, state, correlation_id, created_at, updated_at, data)
            VALUES (@id, @state, @correlationId, @createdAt, @updatedAt, @data::jsonb)
            ON CONFLICT (id) DO UPDATE SET
                state          = EXCLUDED.state,
                updated_at     = EXCLUDED.updated_at,
                data           = EXCLUDED.data
            """,
            parameters);
    }

    public async Task<IReadOnlyList<SettlementRecord>> ListByStateAsync(
        SettlementState state, CancellationToken ct = default)
    {
        await using var conn = Open();
        var rows = await conn.QueryAsync<string>(
            _sqlServer
                ? "SELECT data FROM settlement.settlement_records WHERE state = @state"
                : "SELECT data FROM settlement_records WHERE state = @state",
            new { state = state.ToString() });
        return rows
            .Select(r => JsonSerializer.Deserialize<SettlementRecord>(r, _json)!)
            .ToList();
    }
}
