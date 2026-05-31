using Dapper;
using KoreNet.Settlement.StateMachine.Models;
using Npgsql;
using System.Text.Json;

namespace KoreNet.Settlement.StateMachine.Services;

/// <summary>
/// Postgres-backed settlement ledger.  Table: settlement_records (id, data jsonb).
/// </summary>
public sealed class PostgresSettlementRepository : ISettlementRepository
{
    private readonly string _connStr;
    private static readonly JsonSerializerOptions _json = new(JsonSerializerDefaults.Web);

    public PostgresSettlementRepository(IConfiguration config)
    {
        _connStr = config["Postgres:ConnectionString"]
            ?? throw new InvalidOperationException("Postgres:ConnectionString is required");
    }

    private NpgsqlConnection Open() => new(_connStr);

    public async Task<SettlementRecord?> GetAsync(string id, CancellationToken ct = default)
    {
        await using var conn = Open();
        var json = await conn.QuerySingleOrDefaultAsync<string>(
            "SELECT data FROM settlement_records WHERE id = @id", new { id });
        return json is null ? null : JsonSerializer.Deserialize<SettlementRecord>(json, _json);
    }

    public async Task SaveAsync(SettlementRecord record, CancellationToken ct = default)
    {
        await using var conn = Open();
        var json = JsonSerializer.Serialize(record, _json);
        await conn.ExecuteAsync(
            """
            INSERT INTO settlement_records (id, state, correlation_id, created_at, updated_at, data)
            VALUES (@id, @state, @correlationId, @createdAt, @updatedAt, @data::jsonb)
            ON CONFLICT (id) DO UPDATE SET
                state          = EXCLUDED.state,
                updated_at     = EXCLUDED.updated_at,
                data           = EXCLUDED.data
            """,
            new
            {
                id             = record.Id,
                state          = record.State.ToString(),
                correlationId  = record.CorrelationId,
                createdAt      = record.CreatedAt,
                updatedAt      = record.UpdatedAt,
                data           = json
            });
    }

    public async Task<IReadOnlyList<SettlementRecord>> ListByStateAsync(
        SettlementState state, CancellationToken ct = default)
    {
        await using var conn = Open();
        var rows = await conn.QueryAsync<string>(
            "SELECT data FROM settlement_records WHERE state = @state",
            new { state = state.ToString() });
        return rows
            .Select(r => JsonSerializer.Deserialize<SettlementRecord>(r, _json)!)
            .ToList();
    }
}
