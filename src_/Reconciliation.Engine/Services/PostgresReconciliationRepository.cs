using Dapper;
using KoreNet.Reconciliation.Engine.Models;
using Npgsql;
using System.Text.Json;

namespace KoreNet.Reconciliation.Engine.Services;

public sealed class PostgresReconciliationRepository : IReconciliationRepository
{
    private readonly string _connStr;
    private static readonly JsonSerializerOptions _json = new(JsonSerializerDefaults.Web);

    public PostgresReconciliationRepository(IConfiguration config)
    {
        _connStr = config["Postgres:ConnectionString"]
            ?? throw new InvalidOperationException("Postgres:ConnectionString is required");
    }

    private NpgsqlConnection Open() => new(_connStr);

    public async Task SaveEntryAsync(LedgerEntry entry, CancellationToken ct = default)
    {
        await using var conn = Open();
        var json = JsonSerializer.Serialize(entry, _json);
        await conn.ExecuteAsync(
            """
            INSERT INTO ledger_entries (id, asset, net, tx_intent_id, settlement_id, match_status, entry_timestamp, ingested_at, data)
            VALUES (@id, @asset, @net, @txIntentId, @settlementId, @matchStatus, @entryTimestamp, @ingestedAt, @data::jsonb)
            ON CONFLICT (id) DO UPDATE SET
                match_status = EXCLUDED.match_status,
                data         = EXCLUDED.data
            """,
            new
            {
                id              = entry.Id,
                asset           = entry.Asset,
                net             = entry.Net,
                txIntentId      = entry.TxIntentId,
                settlementId    = entry.SettlementId,
                matchStatus     = entry.MatchStatus.ToString(),
                entryTimestamp  = entry.EntryTimestamp,
                ingestedAt      = entry.IngestedAt,
                data            = json
            });
    }

    public async Task<LedgerEntry?> GetEntryAsync(string id, CancellationToken ct = default)
    {
        await using var conn = Open();
        var json = await conn.QuerySingleOrDefaultAsync<string>(
            "SELECT data FROM ledger_entries WHERE id = @id", new { id });
        return json is null ? null : JsonSerializer.Deserialize<LedgerEntry>(json, _json);
    }

    public async Task<IReadOnlyList<LedgerEntry>> FindCandidatesAsync(
        string asset, string net, string? txIntentId, string? settlementId, CancellationToken ct = default)
    {
        await using var conn = Open();
        var rows = await conn.QueryAsync<string>(
            """
            SELECT data FROM ledger_entries
            WHERE asset = @asset AND net = @net
              AND match_status = 'Unmatched'
              AND (
                  (@txIntentId IS NOT NULL AND tx_intent_id = @txIntentId)
                  OR
                  (@settlementId IS NOT NULL AND settlement_id = @settlementId)
              )
            """,
            new { asset, net, txIntentId, settlementId });

        return rows.Select(r => JsonSerializer.Deserialize<LedgerEntry>(r, _json)!).ToList();
    }

    public async Task<IReadOnlyList<LedgerEntry>> FindStaleUnmatchedAsync(
        TimeSpan maxAge, CancellationToken ct = default)
    {
        var cutoff = DateTimeOffset.UtcNow - maxAge;
        await using var conn = Open();
        var rows = await conn.QueryAsync<string>(
            "SELECT data FROM ledger_entries WHERE match_status = 'Unmatched' AND ingested_at < @cutoff",
            new { cutoff });
        return rows.Select(r => JsonSerializer.Deserialize<LedgerEntry>(r, _json)!).ToList();
    }

    public async Task SaveExceptionAsync(ReconciliationException ex, CancellationToken ct = default)
    {
        await using var conn = Open();
        var json = JsonSerializer.Serialize(ex, _json);
        await conn.ExecuteAsync(
            """
            INSERT INTO reconciliation_exceptions (id, exception_type, resolved, detected_at, data)
            VALUES (@id, @exceptionType, @resolved, @detectedAt, @data::jsonb)
            ON CONFLICT (id) DO UPDATE SET
                resolved = EXCLUDED.resolved,
                data     = EXCLUDED.data
            """,
            new { id = ex.Id, exceptionType = ex.ExceptionType, resolved = ex.Resolved, detectedAt = ex.DetectedAt, data = json });
    }

    public async Task<IReadOnlyList<ReconciliationException>> GetUnresolvedExceptionsAsync(
        CancellationToken ct = default)
    {
        await using var conn = Open();
        var rows = await conn.QueryAsync<string>(
            "SELECT data FROM reconciliation_exceptions WHERE resolved = false ORDER BY detected_at DESC");
        return rows.Select(r => JsonSerializer.Deserialize<ReconciliationException>(r, _json)!).ToList();
    }
}
