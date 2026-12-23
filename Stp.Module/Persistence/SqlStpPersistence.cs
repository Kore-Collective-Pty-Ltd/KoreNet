using System.Text.Json;
using Microsoft.Extensions.Configuration;
using KoreNet.Common.Persistence;
using Stp.Module.Models;
using Stp.Module.Services;

namespace Stp.Module.Persistence;

/// <summary>
/// Azure-SQL-backed persistence for the STP engine. Fail-closed throughout:
/// no in-memory fallback — if SQL is unreachable every call throws and the
/// readiness probe fails. Schema is created idempotently on first use.
///
/// Tables:
///   dbo.stp_transfer        — canonical transfer + state machine position
///   dbo.stp_route_attempt   — failover evidence per rail/provider attempt
///   dbo.stp_settlement_ref  — settlement receipt ids per payment
///   dbo.stp_koreledger      — KoreLedger postings (idempotent per paymentId)
///   dbo.stp_route           — route registry: certification evidence + enablement
///   dbo.stp_settlement_ops  — bank-side settlement ops: presettlement, bank ack,
///                             orchestration manifest, bank credit, release
/// </summary>
public static class SqlStpSchema
{
    public const string Ddl = @"
IF OBJECT_ID(N'dbo.stp_transfer', 'U') IS NULL
CREATE TABLE dbo.stp_transfer (
    payment_id        NVARCHAR(64)  NOT NULL PRIMARY KEY,
    idempotency_key   NVARCHAR(128) NOT NULL,
    correlation_id    NVARCHAR(64)  NOT NULL,
    state             NVARCHAR(64)  NOT NULL,
    transfer_json     NVARCHAR(MAX) NOT NULL,
    selected_rail     NVARCHAR(64)  NULL,
    selected_provider NVARCHAR(64)  NULL,
    external_ref      NVARCHAR(256) NULL,
    created_at        DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at        DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ux_stp_transfer_idempotency')
    CREATE UNIQUE INDEX ux_stp_transfer_idempotency ON dbo.stp_transfer (idempotency_key);

IF OBJECT_ID(N'dbo.stp_route_attempt', 'U') IS NULL
CREATE TABLE dbo.stp_route_attempt (
    id           BIGINT IDENTITY PRIMARY KEY,
    payment_id   NVARCHAR(64) NOT NULL,
    rail         NVARCHAR(64) NOT NULL,
    provider     NVARCHAR(64) NOT NULL,
    outcome      NVARCHAR(64) NULL,
    attempted_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);

IF OBJECT_ID(N'dbo.stp_settlement_ref', 'U') IS NULL
CREATE TABLE dbo.stp_settlement_ref (
    payment_id NVARCHAR(64)  NOT NULL,
    record_id  NVARCHAR(128) NOT NULL,
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_stp_settlement_ref PRIMARY KEY (payment_id, record_id)
);

IF OBJECT_ID(N'dbo.stp_koreledger', 'U') IS NULL
CREATE TABLE dbo.stp_koreledger (
    entry_id         NVARCHAR(128) NOT NULL PRIMARY KEY,
    payment_id       NVARCHAR(64)  NOT NULL,
    correlation_id   NVARCHAR(64)  NOT NULL,
    kore_id          NVARCHAR(128) NOT NULL,
    amount           DECIMAL(30,8) NOT NULL,
    currency         NVARCHAR(16)  NOT NULL,
    destination      NVARCHAR(256) NOT NULL,
    rail             NVARCHAR(64)  NOT NULL,
    external_ref     NVARCHAR(256) NOT NULL,
    posted_at        DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ux_stp_koreledger_payment')
    CREATE UNIQUE INDEX ux_stp_koreledger_payment ON dbo.stp_koreledger (payment_id);

IF OBJECT_ID(N'dbo.stp_route', 'U') IS NULL
CREATE TABLE dbo.stp_route (
    rail             NVARCHAR(64) NOT NULL,
    provider         NVARCHAR(64) NOT NULL,
    enabled          BIT NOT NULL DEFAULT 0,
    certification    NVARCHAR(MAX) NOT NULL,
    currencies       NVARCHAR(1024) NULL,
    priority         INT NOT NULL DEFAULT 100,
    updated_at       DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_stp_route PRIMARY KEY (rail, provider)
);

IF OBJECT_ID(N'dbo.stp_settlement_ops', 'U') IS NULL
CREATE TABLE dbo.stp_settlement_ops (
    payment_id  NVARCHAR(64)  NOT NULL,
    op_kind     NVARCHAR(32)  NOT NULL,
    payload_json NVARCHAR(MAX) NOT NULL,
    created_at  DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at  DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_stp_settlement_ops PRIMARY KEY (payment_id, op_kind)
);";
}


internal static class Db
{
    public static string ResolveConn(Microsoft.Extensions.Configuration.IConfiguration cfg) =>
        KoreDb.ResolveConnectionString(cfg, "FabricSqlDb")
        ?? throw new InvalidOperationException(
            "KORENET_SQL_CONNECTION_STRING / ConnectionStrings:FabricSqlDb not configured; STP refuses to start (fail-closed).");

    public static System.Data.Common.DbCommand Cmd(System.Data.Common.DbConnection c, string sql)
    {
        var cmd = c.CreateCommand();
        cmd.CommandText = sql;
        return cmd;
    }

    public static void Add(System.Data.Common.DbCommand cmd, string name, object? value)
    {
        var p = cmd.CreateParameter();
        p.ParameterName = "@" + name;
        p.Value = value ?? DBNull.Value;
        cmd.Parameters.Add(p);
    }
}


/// <summary>SQL-backed transfer store with atomic idempotency claim.</summary>
public sealed class SqlStpStore : IStpStore
{
    private readonly string _cs;
    private readonly SemaphoreSlim _schemaLock = new(1, 1);
    private bool _schemaReady;

    public SqlStpStore(IConfiguration cfg) => _cs = Db.ResolveConn(cfg);

    private async Task<System.Data.Common.DbConnection> OpenAsync()
    {
        if (!_schemaReady)
        {
            await _schemaLock.WaitAsync();
            try
            {
                if (!_schemaReady)
                {
                    await using var c = new Microsoft.Data.SqlClient.SqlConnection(_cs);
                    await c.OpenAsync();
                    await using var ddl = Db.Cmd(c, SqlStpSchema.Ddl);
                    await ddl.ExecuteNonQueryAsync();
                    _schemaReady = true;
                }
            }
            finally { _schemaLock.Release(); }
        }
        var conn = new Microsoft.Data.SqlClient.SqlConnection(_cs);
        await conn.OpenAsync();
        return conn;
    }

    public async Task<(TransferRecord Record, bool Created)> ClaimByIdempotencyKeyAsync(
        CanonicalTransfer transfer, CancellationToken ct)
    {
        await using var c = await OpenAsync();
        // Atomic claim: INSERT first; a unique-index violation means we lost the race.
        const string insert = @"
INSERT INTO dbo.stp_transfer (payment_id, idempotency_key, correlation_id, state, transfer_json)
VALUES (@pid, @idem, @corr, @state, @json);";
        try
        {
            await using var cmd = Db.Cmd(c, insert);
            Db.Add(cmd, "pid", transfer.PaymentId);
            Db.Add(cmd, "idem", transfer.IdempotencyKey);
            Db.Add(cmd, "corr", transfer.CorrelationId);
            Db.Add(cmd, "state", StpStates.RECEIVED);
            Db.Add(cmd, "json", JsonSerializer.Serialize(transfer));
            await cmd.ExecuteNonQueryAsync();
            return (new TransferRecord { Transfer = transfer }, true);
        }
        catch (Exception ex) when (ex.Message.Contains("UX_", StringComparison.OrdinalIgnoreCase)
                                || ex.Message.Contains("unique", StringComparison.OrdinalIgnoreCase)
                                || ex.Message.Contains("duplicate", StringComparison.OrdinalIgnoreCase))
        {
            var existing = await GetByIdempotencyKeyAsync(transfer.IdempotencyKey, ct);
            if (existing is not null) return (existing, false);
            throw;
        }
    }

    private static CanonicalTransfer Deserialize(string json) =>
        JsonSerializer.Deserialize<CanonicalTransfer>(json)
        ?? throw new InvalidOperationException("corrupt transfer_json");

    private static TransferRecord ToRecord(System.Data.Common.DbDataReader rd) => new()
    {
        Transfer = Deserialize(rd.GetString(rd.GetOrdinal("transfer_json"))),
        State = rd.GetString(rd.GetOrdinal("state")),
        SelectedRail = rd.IsDBNull(rd.GetOrdinal("selected_rail")) ? null : rd.GetString(rd.GetOrdinal("selected_rail")),
        SelectedProvider = rd.IsDBNull(rd.GetOrdinal("selected_provider")) ? null : rd.GetString(rd.GetOrdinal("selected_provider")),
        ExternalReference = rd.IsDBNull(rd.GetOrdinal("external_ref")) ? null : rd.GetString(rd.GetOrdinal("external_ref")),
        CreatedAtUtc = rd.GetDateTime(rd.GetOrdinal("created_at")),
        UpdatedAtUtc = rd.GetDateTime(rd.GetOrdinal("updated_at"))
    };

    private const string SelectCols =
        "SELECT payment_id, state, transfer_json, selected_rail, selected_provider, external_ref, created_at, updated_at FROM dbo.stp_transfer";

    public async Task<TransferRecord?> GetByPaymentIdAsync(string paymentId, CancellationToken ct)
    {
        await using var c = await OpenAsync();
        await using var cmd = Db.Cmd(c, SelectCols + " WHERE payment_id=@pid;");
        Db.Add(cmd, "pid", paymentId);
        await using var rd = await cmd.ExecuteReaderAsync(ct);
        if (!await rd.ReadAsync(ct)) return null;
        var rec = ToRecord(rd);
        await LoadSettlementRefsAsync(rec, ct);
        return rec;
    }

    public async Task<TransferRecord?> GetByIdempotencyKeyAsync(string idempotencyKey, CancellationToken ct)
    {
        await using var c = await OpenAsync();
        await using var cmd = Db.Cmd(c, SelectCols + " WHERE idempotency_key=@idem;");
        Db.Add(cmd, "idem", idempotencyKey);
        await using var rd = await cmd.ExecuteReaderAsync(ct);
        if (!await rd.ReadAsync(ct)) return null;
        var rec = ToRecord(rd);
        await LoadSettlementRefsAsync(rec, ct);
        return rec;
    }

    public async Task<IReadOnlyList<string>> ListByStateAsync(string state, int maxResults, CancellationToken ct)
    {
        await using var c = await OpenAsync();
        await using var cmd = Db.Cmd(c,
            "SELECT TOP (@n) payment_id FROM dbo.stp_transfer WHERE state=@state ORDER BY updated_at ASC;");
        Db.Add(cmd, "n", maxResults);
        Db.Add(cmd, "state", state);
        var ids = new List<string>();
        await using var rd = await cmd.ExecuteReaderAsync(ct);
        while (await rd.ReadAsync(ct))
            ids.Add(rd.GetString(0));
        return ids;
    }

    private async Task LoadSettlementRefsAsync(TransferRecord rec, CancellationToken ct)
    {
        foreach (var id in await GetSettlementRecordIdsAsync(rec.Transfer.PaymentId, ct))
            rec.SettlementRecordIds.Add(id);
    }

    public async Task TransitionAsync(string paymentId, string toState, CancellationToken ct)
    {
        await using var c = await OpenAsync();
        // Validate transition against the persisted current state — never trust callers.
        string current;
        var readCmd = Db.Cmd(c, "SELECT state FROM dbo.stp_transfer WHERE payment_id=@pid;");
        Db.Add(readCmd, "pid", paymentId);
        await using (var rd = await readCmd.ExecuteReaderAsync(ct))
        {
            if (!await rd.ReadAsync(ct))
                throw new InvalidOperationException($"transfer '{paymentId}' not found");
            current = rd.GetString(0);
        }
        if (!StpStates.CanTransition(current, toState))
            throw new InvalidOperationException($"illegal transition {current} -> {toState} for transfer '{paymentId}'");

        const string sql = @"
UPDATE dbo.stp_transfer SET state=@state, transfer_json=JSON_MODIFY(transfer_json, '$.State', @state), updated_at=SYSUTCDATETIME()
WHERE payment_id=@pid AND state=@expected;";
        await using var cmd = Db.Cmd(c, sql);
        Db.Add(cmd, "state", toState);
        Db.Add(cmd, "pid", paymentId);
        Db.Add(cmd, "expected", current);
        var rows = await cmd.ExecuteNonQueryAsync(ct);
        if (rows == 0)
            throw new InvalidOperationException($"concurrent state change on transfer '{paymentId}'");
    }

    public async Task RecordRouteAsync(string paymentId, string rail, string provider, CancellationToken ct)
    {
        await using var c = await OpenAsync();
        const string sql = @"
UPDATE dbo.stp_transfer SET selected_rail=@rail, selected_provider=@prov, updated_at=SYSUTCDATETIME() WHERE payment_id=@pid;
INSERT INTO dbo.stp_route_attempt (payment_id, rail, provider) VALUES (@pid, @rail, @prov);";
        await using var cmd = Db.Cmd(c, sql);
        Db.Add(cmd, "rail", rail);
        Db.Add(cmd, "prov", provider);
        Db.Add(cmd, "pid", paymentId);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task RecordExternalReferenceAsync(string paymentId, string externalRef, CancellationToken ct)
    {
        await using var c = await OpenAsync();
        const string sql = @"
UPDATE dbo.stp_transfer SET external_ref=@ref, transfer_json=JSON_MODIFY(transfer_json, '$.ExternalReference', @ref), updated_at=SYSUTCDATETIME()
WHERE payment_id=@pid;";
        await using var cmd = Db.Cmd(c, sql);
        Db.Add(cmd, "ref", externalRef);
        Db.Add(cmd, "pid", paymentId);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task<IReadOnlyList<string>> GetSettlementRecordIdsAsync(string paymentId, CancellationToken ct)
    {
        await using var c = await OpenAsync();
        await using var cmd = c.Command(KoreDb.Sql(
            "SELECT record_id FROM dbo.stp_settlement_ref WHERE payment_id=@pid ORDER BY created_at;", null, null));
        Db.Add(cmd, "pid", paymentId);
        var ids = new List<string>();
        await using var rd = await cmd.ExecuteReaderAsync(ct);
        while (await rd.ReadAsync(ct)) ids.Add(rd.GetString(0));
        return ids;
    }

    public async Task AddSettlementRecordIdAsync(string paymentId, string recordId, CancellationToken ct)
    {
        await using var c = await OpenAsync();
        const string sql = @"
IF NOT EXISTS (SELECT 1 FROM dbo.stp_settlement_ref WHERE payment_id=@pid AND record_id=@rid)
    INSERT INTO dbo.stp_settlement_ref (payment_id, record_id) VALUES (@pid, @rid);";
        await using var cmd = Db.Cmd(c, sql);
        Db.Add(cmd, "pid", paymentId);
        Db.Add(cmd, "rid", recordId);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task RecordSettlementOpAsync(string paymentId, string opKind, string payloadJson, CancellationToken ct)
    {
        await using var c = await OpenAsync();
        const string sql = @"
MERGE dbo.stp_settlement_ops WITH (HOLDLOCK) AS target
USING (SELECT @pid AS payment_id, @kind AS op_kind) AS src
    ON target.payment_id = src.payment_id AND target.op_kind = src.op_kind
WHEN MATCHED THEN
    UPDATE SET payload_json=@json, updated_at=SYSUTCDATETIME()
WHEN NOT MATCHED THEN
    INSERT (payment_id, op_kind, payload_json) VALUES (@pid, @kind, @json);";
        await using var cmd = Db.Cmd(c, sql);
        Db.Add(cmd, "pid", paymentId);
        Db.Add(cmd, "kind", opKind);
        Db.Add(cmd, "json", payloadJson);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task<string?> GetSettlementOpAsync(string paymentId, string opKind, CancellationToken ct)
    {
        await using var c = await OpenAsync();
        await using var cmd = Db.Cmd(c,
            "SELECT payload_json FROM dbo.stp_settlement_ops WHERE payment_id=@pid AND op_kind=@kind;");
        Db.Add(cmd, "pid", paymentId);
        Db.Add(cmd, "kind", opKind);
        var result = await cmd.ExecuteScalarAsync(ct);
        return result is string s ? s : null;
    }
}

/// <summary>SQL-backed KoreLedger — durable, idempotent per paymentId.</summary>
public sealed class SqlKoreLedgerWriter : IKoreLedgerWriter
{
    private readonly string _cs;
    private readonly SqlStpStore _schemaPartner;

    public SqlKoreLedgerWriter(IConfiguration cfg, SqlStpStore schemaPartner)
    {
        _cs = Db.ResolveConn(cfg);
        _schemaPartner = schemaPartner; // shares schema initialisation (same tables)
    }

    private async Task<System.Data.Common.DbConnection> OpenAsync()
    {
        // Trigger shared schema creation via the store, then open.
        await _schemaPartner.GetByPaymentIdAsync("__schema_probe__", default);
        var conn = new Microsoft.Data.SqlClient.SqlConnection(_cs);
        await conn.OpenAsync();
        return conn;
    }

    public async Task<KoreLedgerEntry> PostAsync(NormalizedSettlementEvent evt, CancellationToken ct)
    {
        var existing = await GetByPaymentIdAsync(evt.PaymentId, ct);
        if (existing is not null) return existing; // idempotent posting

        await using var c = await OpenAsync();
        var entry = new KoreLedgerEntry
        {
            EntryId = $"KLE-{evt.PaymentId}",
            PaymentId = evt.PaymentId,
            CorrelationId = evt.CorrelationId,
            BeneficialHolderKoreId = evt.BeneficialHolderKoreId,
            Amount = evt.Amount,
            Currency = evt.Currency,
            DestinationAddress = evt.DestinationAddress,
            Rail = evt.Rail,
            ExternalReference = evt.ExternalReference
        };
        const string sql = @"
INSERT INTO dbo.stp_koreledger (entry_id, payment_id, correlation_id, kore_id, amount, currency, destination, rail, external_ref)
VALUES (@eid, @pid, @corr, @kid, @amt, @ccy, @dst, @rail, @ref);";
        try
        {
            await using var cmd = Db.Cmd(c, sql);
            Db.Add(cmd, "eid", entry.EntryId);
            Db.Add(cmd, "pid", entry.PaymentId);
            Db.Add(cmd, "corr", entry.CorrelationId);
            Db.Add(cmd, "kid", entry.BeneficialHolderKoreId);
            Db.Add(cmd, "amt", entry.Amount);
            Db.Add(cmd, "ccy", entry.Currency);
            Db.Add(cmd, "dst", entry.DestinationAddress);
            Db.Add(cmd, "rail", entry.Rail);
            Db.Add(cmd, "ref", entry.ExternalReference);
            await cmd.ExecuteNonQueryAsync(ct);
            return entry;
        }
        catch (Exception ex) when (ex.Message.Contains("unique", StringComparison.OrdinalIgnoreCase)
                                || ex.Message.Contains("duplicate", StringComparison.OrdinalIgnoreCase))
        {
            // Lost a concurrent posting race — the winner's row is authoritative.
            var winner = await GetByPaymentIdAsync(evt.PaymentId, ct);
            if (winner is not null) return winner;
            throw;
        }
    }

    public async Task<KoreLedgerEntry?> GetByPaymentIdAsync(string paymentId, CancellationToken ct)
    {
        await using var c = await OpenAsync();
        await using var cmd = c.Command(KoreDb.Sql(
            "SELECT entry_id, payment_id, correlation_id, kore_id, amount, currency, destination, rail, external_ref, posted_at FROM dbo.stp_koreledger WHERE payment_id=@pid;",
            null, null));
        Db.Add(cmd, "pid", paymentId);
        await using var rd = await cmd.ExecuteReaderAsync(ct);
        if (!await rd.ReadAsync(ct)) return null;
        return new KoreLedgerEntry
        {
            EntryId = rd.GetString(0),
            PaymentId = rd.GetString(1),
            CorrelationId = rd.GetString(2),
            BeneficialHolderKoreId = rd.GetString(3),
            Amount = rd.GetDecimal(4),
            Currency = rd.GetString(5),
            DestinationAddress = rd.GetString(6),
            Rail = rd.GetString(7),
            ExternalReference = rd.GetString(8),
            PostedAtUtc = rd.GetDateTime(9)
        };
    }
}

/// <summary>SQL-backed route registry — certification evidence survives restarts.</summary>
public sealed class SqlRouteRegistry : IRouteRegistry
{
    private readonly string _cs;
    private readonly SqlStpStore _schemaPartner;

    public SqlRouteRegistry(IConfiguration cfg, SqlStpStore schemaPartner)
    {
        _cs = Db.ResolveConn(cfg);
        _schemaPartner = schemaPartner;
    }

    private async Task<System.Data.Common.DbConnection> OpenAsync()
    {
        await _schemaPartner.GetByPaymentIdAsync("__schema_probe__", default);
        var conn = new Microsoft.Data.SqlClient.SqlConnection(_cs);
        await conn.OpenAsync();
        return conn;
    }

    private static RouteEntry Map(System.Data.Common.DbDataReader rd)
    {
        var cert = JsonSerializer.Deserialize<RouteCertification>(rd.GetString(3)) ?? new RouteCertification();
        var currencies = rd.IsDBNull(4) ? new HashSet<string>(StringComparer.OrdinalIgnoreCase)
            : new HashSet<string>(rd.GetString(4).Split(',', StringSplitOptions.RemoveEmptyEntries), StringComparer.OrdinalIgnoreCase);
        return new RouteEntry
        {
            Rail = rd.GetString(0),
            Provider = rd.GetString(1),
            Enabled = rd.GetBoolean(2),
            Certification = cert,
            SupportedCurrencies = currencies,
            Priority = rd.GetInt32(5)
        };
    }

    public IReadOnlyList<RouteEntry> GetRoutes()
    {
        return GetRoutesAsync().GetAwaiter().GetResult();
    }

    private async Task<List<RouteEntry>> GetRoutesAsync()
    {
        await using var c = await OpenAsync();
        await using var cmd = c.Command(KoreDb.Sql(
            "SELECT rail, provider, enabled, certification, currencies, priority FROM dbo.stp_route;", null, null));
        var list = new List<RouteEntry>();
        await using var rd = await cmd.ExecuteReaderAsync();
        while (await rd.ReadAsync()) list.Add(Map(rd));
        return list.OrderBy(r => r.Priority).ToList();
    }

    public RouteEntry? Get(string rail, string provider)
    {
        return GetAsync(rail, provider).GetAwaiter().GetResult();
    }

    private async Task<RouteEntry?> GetAsync(string rail, string provider)
    {
        await using var c = await OpenAsync();
        await using var cmd = c.Command(KoreDb.Sql(
            "SELECT rail, provider, enabled, certification, currencies, priority FROM dbo.stp_route WHERE rail=@rail AND provider=@prov;",
            null, null));
        Db.Add(cmd, "rail", rail);
        Db.Add(cmd, "prov", provider);
        await using var rd = await cmd.ExecuteReaderAsync();
        return await rd.ReadAsync() ? Map(rd) : null;
    }

    public void Upsert(RouteEntry route)
    {
        UpsertAsync(route).GetAwaiter().GetResult();
    }

    private async Task UpsertAsync(RouteEntry route)
    {
        await using var c = await OpenAsync();
        const string sql = @"
MERGE dbo.stp_route AS t
USING (SELECT @rail AS rail, @prov AS provider) AS s ON t.rail=s.rail AND t.provider=s.provider
WHEN MATCHED THEN UPDATE SET enabled=@en, certification=@cert, currencies=@curr, priority=@pri, updated_at=SYSUTCDATETIME()
WHEN NOT MATCHED THEN INSERT (rail, provider, enabled, certification, currencies, priority) VALUES (@rail, @prov, @en, @cert, @curr, @pri);";
        await using var cmd = Db.Cmd(c, sql);
        Db.Add(cmd, "rail", route.Rail);
        Db.Add(cmd, "prov", route.Provider);
        Db.Add(cmd, "en", route.Enabled);
        Db.Add(cmd, "cert", JsonSerializer.Serialize(route.Certification));
        Db.Add(cmd, "curr", route.SupportedCurrencies.Count == 0 ? (object)DBNull.Value : string.Join(',', route.SupportedCurrencies));
        Db.Add(cmd, "pri", route.Priority);
        await cmd.ExecuteNonQueryAsync();
    }

    public void Disable(string rail, string provider)
    {
        DisableAsync(rail, provider).GetAwaiter().GetResult();
    }

    private async Task DisableAsync(string rail, string provider)
    {
        await using var c = await OpenAsync();
        await using var cmd = c.Command(KoreDb.Sql(
            "UPDATE dbo.stp_route SET enabled=0, updated_at=SYSUTCDATETIME() WHERE rail=@rail AND provider=@prov;", null, null));
        Db.Add(cmd, "rail", rail);
        Db.Add(cmd, "prov", provider);
        await cmd.ExecuteNonQueryAsync();
    }
}
