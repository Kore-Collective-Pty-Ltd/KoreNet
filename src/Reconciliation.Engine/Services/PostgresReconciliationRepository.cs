using Dapper;
using KoreNet.Common.Persistence;
using KoreNet.Reconciliation.Engine.Models;
using System.Data.Common;
using System.Text.Json;

namespace KoreNet.Reconciliation.Engine.Services;

public sealed class PostgresReconciliationRepository : IReconciliationRepository
{
    private readonly IConfiguration _config;
    private readonly string _connStr;
    private readonly bool _sqlServer;
    private static readonly JsonSerializerOptions _json = new(JsonSerializerDefaults.Web);

    public PostgresReconciliationRepository(IConfiguration config)
    {
        _config = config;
        _connStr = config["Postgres:ConnectionString"]
            ?? throw new InvalidOperationException("Postgres:ConnectionString is required");
        _sqlServer = KoreDb.IsSqlServer(KoreDb.Provider(config));
    }

    // ledger_entries -> ledger.ledger_entries; reconciliation_exceptions -> reconcile.reconciliation_exceptions
    private DbConnection Open() => KoreDb.CreateResolved(_connStr, _config);

    public async Task SaveEntryAsync(LedgerEntry entry, CancellationToken ct = default)
    {
        await using var conn = Open();
        var json = JsonSerializer.Serialize(entry, _json);
        var parameters = new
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
        };
        if (_sqlServer)
        {
            await conn.ExecuteAsync(
                """
                MERGE INTO ledger.ledger_entries AS t
                USING (SELECT @id AS id) AS s ON t.id = s.id
                WHEN MATCHED THEN UPDATE SET
                    t.match_status = @matchStatus,
                    t.data         = @data
                WHEN NOT MATCHED THEN INSERT (id, asset, net, tx_intent_id, settlement_id, match_status, entry_timestamp, ingested_at, data)
                    VALUES (@id, @asset, @net, @txIntentId, @settlementId, @matchStatus, @entryTimestamp, @ingestedAt, @data);
                """,
                parameters);
            return;
        }
        await conn.ExecuteAsync(
            """
            INSERT INTO ledger_entries (id, asset, net, tx_intent_id, settlement_id, match_status, entry_timestamp, ingested_at, data)
            VALUES (@id, @asset, @net, @txIntentId, @settlementId, @matchStatus, @entryTimestamp, @ingestedAt, @data::jsonb)
            ON CONFLICT (id) DO UPDATE SET
                match_status = EXCLUDED.match_status,
                data         = EXCLUDED.data
            """,
            parameters);
    }

    public async Task<LedgerEntry?> GetEntryAsync(string id, CancellationToken ct = default)
    {
        await using var conn = Open();
        var json = await conn.QuerySingleOrDefaultAsync<string>(
            _sqlServer
                ? "SELECT data FROM ledger.ledger_entries WHERE id = @id"
                : "SELECT data FROM ledger_entries WHERE id = @id",
            new { id });
        return json is null ? null : JsonSerializer.Deserialize<LedgerEntry>(json, _json);
    }

    public async Task<IReadOnlyList<LedgerEntry>> FindCandidatesAsync(
        string asset, string net, string? txIntentId, string? settlementId, CancellationToken ct = default)
    {
        await using var conn = Open();
        var rows = await conn.QueryAsync<string>(
            _sqlServer
                ? """
                  SELECT data FROM ledger.ledger_entries
                  WHERE asset = @asset AND net = @net
                    AND match_status = 'Unmatched'
                    AND (
                        (@txIntentId IS NOT NULL AND tx_intent_id = @txIntentId)
                        OR
                        (@settlementId IS NOT NULL AND settlement_id = @settlementId)
                    )
                  """
                : """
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
            _sqlServer
                ? "SELECT data FROM ledger.ledger_entries WHERE match_status = 'Unmatched' AND ingested_at < @cutoff"
                : "SELECT data FROM ledger_entries WHERE match_status = 'Unmatched' AND ingested_at < @cutoff",
            new { cutoff });
        return rows.Select(r => JsonSerializer.Deserialize<LedgerEntry>(r, _json)!).ToList();
    }

    public async Task SaveExceptionAsync(ReconciliationException ex, CancellationToken ct = default)
    {
        await using var conn = Open();
        var json = JsonSerializer.Serialize(ex, _json);
        var parameters = new { id = ex.Id, exceptionType = ex.ExceptionType, resolved = ex.Resolved, detectedAt = ex.DetectedAt, data = json };
        if (_sqlServer)
        {
            await conn.ExecuteAsync(
                """
                MERGE INTO reconcile.reconciliation_exceptions AS t
                USING (SELECT @id AS id) AS s ON t.id = s.id
                WHEN MATCHED THEN UPDATE SET
                    t.resolved = @resolved,
                    t.data     = @data
                WHEN NOT MATCHED THEN INSERT (id, exception_type, resolved, detected_at, data)
                    VALUES (@id, @exceptionType, @resolved, @detectedAt, @data);
                """,
                parameters);
            return;
        }
        await conn.ExecuteAsync(
            """
            INSERT INTO reconciliation_exceptions (id, exception_type, resolved, detected_at, data)
            VALUES (@id, @exceptionType, @resolved, @detectedAt, @data::jsonb)
            ON CONFLICT (id) DO UPDATE SET
                resolved = EXCLUDED.resolved,
                data     = EXCLUDED.data
            """,
            parameters);
    }

    public async Task<IReadOnlyList<ReconciliationException>> GetUnresolvedExceptionsAsync(
        CancellationToken ct = default)
    {
        await using var conn = Open();
        var rows = await conn.QueryAsync<string>(
            _sqlServer
                ? "SELECT data FROM reconcile.reconciliation_exceptions WHERE resolved = 0 ORDER BY detected_at DESC"
                : "SELECT data FROM reconciliation_exceptions WHERE resolved = false ORDER BY detected_at DESC");
        return rows.Select(r => JsonSerializer.Deserialize<ReconciliationException>(r, _json)!).ToList();
    }
}
