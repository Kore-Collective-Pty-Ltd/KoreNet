using System.Text.Json;
using Npgsql;
using RTGSConnector.Module.Models;

namespace RTGSConnector.Module.Services;

public interface IRtgsLedger
{
    Task<bool> PingAsync();
    Task UpsertAsync(SettlementRecord record);
    Task<SettlementRecord?> GetAsync(string uetr);
    Task<IReadOnlyList<SettlementRecord>> ListAsync(SettlementRail rail, int limit = 100);
    Task UpdateStateAsync(string uetr, ApoState newState, string? railReference = null);
}

/// <summary>
/// Azure-PostgreSQL-backed settlement ledger. Fail-closed: if
/// POSTGRES_CONNECTION_STRING is missing or unreachable, all calls throw and
/// the readiness probe returns 503. No in-memory fallback is used — that
/// would violate the "no stubs / no fallbacks" contract.
/// </summary>
public sealed class PostgresRtgsLedger : IRtgsLedger
{
    private readonly string _connectionString;
    private readonly ILogger<PostgresRtgsLedger> _log;
    private bool _schemaInitialised;
    private readonly SemaphoreSlim _schemaLock = new(1, 1);

    public PostgresRtgsLedger(IConfiguration cfg, ILogger<PostgresRtgsLedger> log)
    {
        _log = log;
        _connectionString =
               cfg["POSTGRES_CONNECTION_STRING"]
            ?? cfg["Postgres:ConnectionString"]
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? throw new InvalidOperationException(
                "POSTGRES_CONNECTION_STRING is not configured; RTGSConnector refuses to start (fail-closed).");
    }

    public async Task<bool> PingAsync()
    {
        try
        {
            await using var c = new NpgsqlConnection(_connectionString);
            await c.OpenAsync();
            await using var cmd = new NpgsqlCommand("SELECT 1;", c);
            return (int)(await cmd.ExecuteScalarAsync() ?? 0) == 1;
        }
        catch (Exception ex)
        {
            _log.LogError(ex, "RTGS ledger ping failed");
            return false;
        }
    }

    private async Task EnsureSchemaAsync()
    {
        if (_schemaInitialised) return;
        await _schemaLock.WaitAsync();
        try
        {
            if (_schemaInitialised) return;
            await using var c = new NpgsqlConnection(_connectionString);
            await c.OpenAsync();
            const string ddl = @"
                CREATE TABLE IF NOT EXISTS rtgs_settlement (
                    uetr            TEXT PRIMARY KEY,
                    rail            TEXT NOT NULL,
                    amount          NUMERIC(30,8) NOT NULL,
                    currency        TEXT NOT NULL,
                    state           TEXT NOT NULL,
                    rail_reference  TEXT,
                    payload         JSONB NOT NULL,
                    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                CREATE INDEX IF NOT EXISTS ix_rtgs_settlement_rail_state
                    ON rtgs_settlement (rail, state);
                CREATE INDEX IF NOT EXISTS ix_rtgs_settlement_updated_at
                    ON rtgs_settlement (updated_at DESC);";
            await using var cmd = new NpgsqlCommand(ddl, c);
            await cmd.ExecuteNonQueryAsync();
            _schemaInitialised = true;
        }
        finally { _schemaLock.Release(); }
    }

    public async Task UpsertAsync(SettlementRecord r)
    {
        await EnsureSchemaAsync();
        await using var c = new NpgsqlConnection(_connectionString);
        await c.OpenAsync();
        const string sql = @"
            INSERT INTO rtgs_settlement(uetr, rail, amount, currency, state, rail_reference, payload, created_at, updated_at)
            VALUES(@uetr, @rail, @amount, @currency, @state, @ref, @payload::jsonb, @created, @updated)
            ON CONFLICT (uetr) DO UPDATE
                SET rail = EXCLUDED.rail,
                    amount = EXCLUDED.amount,
                    currency = EXCLUDED.currency,
                    state = EXCLUDED.state,
                    rail_reference = EXCLUDED.rail_reference,
                    payload = EXCLUDED.payload,
                    updated_at = EXCLUDED.updated_at;";
        await using var cmd = new NpgsqlCommand(sql, c);
        cmd.Parameters.AddWithValue("uetr", r.Uetr);
        cmd.Parameters.AddWithValue("rail", r.Rail.ToString());
        cmd.Parameters.AddWithValue("amount", r.Amount);
        cmd.Parameters.AddWithValue("currency", r.Currency);
        cmd.Parameters.AddWithValue("state", r.State.ToString());
        cmd.Parameters.AddWithValue("ref", (object?)r.RailReference ?? DBNull.Value);
        cmd.Parameters.AddWithValue("payload", r.PayloadJson);
        cmd.Parameters.AddWithValue("created", r.CreatedAt);
        cmd.Parameters.AddWithValue("updated", r.UpdatedAt);
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task<SettlementRecord?> GetAsync(string uetr)
    {
        await EnsureSchemaAsync();
        await using var c = new NpgsqlConnection(_connectionString);
        await c.OpenAsync();
        const string sql = @"SELECT rail, amount, currency, state, rail_reference, payload, created_at, updated_at
                             FROM rtgs_settlement WHERE uetr=@uetr;";
        await using var cmd = new NpgsqlCommand(sql, c);
        cmd.Parameters.AddWithValue("uetr", uetr);
        await using var rd = await cmd.ExecuteReaderAsync();
        if (!await rd.ReadAsync()) return null;
        return new SettlementRecord(
            uetr,
            Enum.Parse<SettlementRail>(rd.GetString(0)),
            rd.GetDecimal(1),
            rd.GetString(2),
            Enum.Parse<ApoState>(rd.GetString(3)),
            rd.IsDBNull(4) ? null : rd.GetString(4),
            rd.GetDateTime(6),
            rd.GetDateTime(7),
            rd.GetString(5));
    }

    public async Task<IReadOnlyList<SettlementRecord>> ListAsync(SettlementRail rail, int limit = 100)
    {
        await EnsureSchemaAsync();
        await using var c = new NpgsqlConnection(_connectionString);
        await c.OpenAsync();
        const string sql = @"SELECT uetr, amount, currency, state, rail_reference, payload, created_at, updated_at
                             FROM rtgs_settlement WHERE rail=@rail
                             ORDER BY updated_at DESC LIMIT @lim;";
        await using var cmd = new NpgsqlCommand(sql, c);
        cmd.Parameters.AddWithValue("rail", rail.ToString());
        cmd.Parameters.AddWithValue("lim", limit);
        var list = new List<SettlementRecord>();
        await using var rd = await cmd.ExecuteReaderAsync();
        while (await rd.ReadAsync())
        {
            list.Add(new SettlementRecord(
                rd.GetString(0),
                rail,
                rd.GetDecimal(1),
                rd.GetString(2),
                Enum.Parse<ApoState>(rd.GetString(3)),
                rd.IsDBNull(4) ? null : rd.GetString(4),
                rd.GetDateTime(6),
                rd.GetDateTime(7),
                rd.GetString(5)));
        }
        return list;
    }

    public async Task UpdateStateAsync(string uetr, ApoState newState, string? railReference = null)
    {
        await EnsureSchemaAsync();
        await using var c = new NpgsqlConnection(_connectionString);
        await c.OpenAsync();
        const string sql = @"UPDATE rtgs_settlement
                             SET state=@state, rail_reference=COALESCE(@ref, rail_reference), updated_at=NOW()
                             WHERE uetr=@uetr;";
        await using var cmd = new NpgsqlCommand(sql, c);
        cmd.Parameters.AddWithValue("uetr", uetr);
        cmd.Parameters.AddWithValue("state", newState.ToString());
        cmd.Parameters.AddWithValue("ref", (object?)railReference ?? DBNull.Value);
        await cmd.ExecuteNonQueryAsync();
    }
}
