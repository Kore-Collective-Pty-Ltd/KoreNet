using System.Text.Json;
using Microsoft.Data.SqlClient;
using Stp.Module.Models;
using Stp.Module.Services;

namespace Stp.Engine.Services;

/// <summary>
/// Durable transfer store — the persist-before-submit + atomic-idempotent-claim
/// contract of IStpStore backed by SQL. The canonical transfer is serialized
/// whole; state, selected route, external reference and settlement record ids
/// are indexed so hydration rebuilds a faithful TransferRecord after restarts.
/// Claim is one-winner-per-idempotencyKey via unique constraint — a concurrent
/// loser re-reads the winner's record.
/// </summary>
public sealed class SqlStpStore : IStpStore
{
    private readonly string _connectionString;
    private bool _schemaReady;

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
    };

    public SqlStpStore(IConfiguration configuration)
    {
        _connectionString = configuration.GetConnectionString("FabricSqlDb")
            ?? configuration.GetConnectionString("FabricDb")
            ?? configuration["DATABASE_CONNECTION_STRING"]
            ?? throw new InvalidOperationException("SqlStpStore requires ConnectionStrings:FabricSqlDb");
    }

    public async Task<(TransferRecord Record, bool Created)> ClaimByIdempotencyKeyAsync(
        CanonicalTransfer transfer, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);

        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            INSERT INTO stp_transfers
                (PaymentId, IdempotencyKey, State, TransferJson, CreatedUtc, UpdatedUtc)
            VALUES (@PaymentId, @IdempotencyKey, @State, @Json, SYSUTCDATETIME(), SYSUTCDATETIME())
            """;
        cmd.Parameters.AddWithValue("@PaymentId", transfer.PaymentId);
        cmd.Parameters.AddWithValue("@IdempotencyKey", transfer.IdempotencyKey);
        cmd.Parameters.AddWithValue("@State", transfer.State);
        cmd.Parameters.AddWithValue("@Json", JsonSerializer.Serialize(transfer, JsonOptions));
        try
        {
            await cmd.ExecuteNonQueryAsync(ct);
        }
        catch (SqlException ex) when (ex.Number is 2601 or 2627)
        {
            var existing = await GetInternalAsync(conn, "IdempotencyKey", transfer.IdempotencyKey, ct);
            if (existing is not null) return (existing, false);
            throw;
        }

        return (new TransferRecord { Transfer = transfer }, true);
    }

    public async Task<TransferRecord?> GetByPaymentIdAsync(string paymentId, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        return await GetInternalAsync(conn, "PaymentId", paymentId, ct);
    }

    public async Task<TransferRecord?> GetByIdempotencyKeyAsync(string idempotencyKey, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        return await GetInternalAsync(conn, "IdempotencyKey", idempotencyKey, ct);
    }

    public async Task TransitionAsync(string paymentId, string toState, CancellationToken ct)
    {
        var (conn, record) = await LoadForUpdateAsync(paymentId, ct);
        await using (conn)
        {
            if (!StpStates.CanTransition(record.State, toState))
                throw new InvalidOperationException(
                    $"illegal transition {record.State} -> {toState} for transfer '{paymentId}'");
            record.State = toState;
            record.Transfer.State = toState;
            record.UpdatedAtUtc = DateTimeOffset.UtcNow;
            await UpdateRowAsync(conn, paymentId, record, ct);
        }
    }

    public async Task RecordRouteAsync(string paymentId, string rail, string provider, CancellationToken ct)
    {
        var (conn, record) = await LoadForUpdateAsync(paymentId, ct);
        await using (conn)
        {
            record.SelectedRail = rail;
            record.SelectedProvider = provider;
            record.Transfer.SelectedRail = rail;
            record.Transfer.SelectedProvider = provider;
            record.Transfer.RouteAttempts.Add(new RouteAttempt { Rail = rail, Provider = provider });
            record.UpdatedAtUtc = DateTimeOffset.UtcNow;
            await UpdateRowAsync(conn, paymentId, record, ct);
        }
    }

    public async Task RecordExternalReferenceAsync(string paymentId, string externalRef, CancellationToken ct)
    {
        var (conn, record) = await LoadForUpdateAsync(paymentId, ct);
        await using (conn)
        {
            record.ExternalReference = externalRef;
            record.Transfer.ExternalReference = externalRef;
            record.UpdatedAtUtc = DateTimeOffset.UtcNow;
            await UpdateRowAsync(conn, paymentId, record, ct);
        }
    }

    public async Task<IReadOnlyList<string>> GetSettlementRecordIdsAsync(
        string paymentId, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText =
            "SELECT RecordId FROM stp_transfer_settlement_records WHERE PaymentId = @PaymentId";
        cmd.Parameters.AddWithValue("@PaymentId", paymentId);
        var ids = new List<string>();
        await using var r = await cmd.ExecuteReaderAsync(ct);
        while (await r.ReadAsync(ct)) ids.Add(r.GetString(0));
        return ids;
    }

    public async Task AddSettlementRecordIdAsync(string paymentId, string recordId, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            IF NOT EXISTS (SELECT 1 FROM stp_transfer_settlement_records
                           WHERE PaymentId = @PaymentId AND RecordId = @RecordId)
            INSERT INTO stp_transfer_settlement_records (PaymentId, RecordId, CreatedUtc)
            VALUES (@PaymentId, @RecordId, SYSUTCDATETIME());
            """;
        cmd.Parameters.AddWithValue("@PaymentId", paymentId);
        cmd.Parameters.AddWithValue("@RecordId", recordId);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    private async Task<(SqlConnection Conn, TransferRecord Record)> LoadForUpdateAsync(
        string paymentId, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        var record = await GetInternalAsync(conn, "PaymentId", paymentId, ct);
        if (record is null)
        {
            await conn.DisposeAsync();
            throw new InvalidOperationException($"transfer '{paymentId}' not found");
        }
        return (conn, record);
    }

    private async Task<TransferRecord?> GetInternalAsync(
        SqlConnection conn, string keyColumn, string keyValue, CancellationToken ct)
    {
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $"""
            SELECT PaymentId, State, SelectedRail, SelectedProvider, ExternalReference,
                   TransferJson, CreatedUtc, UpdatedUtc
            FROM stp_transfers WHERE {keyColumn} = @Key
            """;
        cmd.Parameters.AddWithValue("@Key", keyValue);

        string paymentId, state, json;
        string? rail, provider, extRef;
        DateTime created, updated;
        await using (var r = await cmd.ExecuteReaderAsync(ct))
        {
            if (!await r.ReadAsync(ct)) return null;
            paymentId = r.GetString(0);
            state = r.GetString(1);
            rail = r.IsDBNull(2) ? null : r.GetString(2);
            provider = r.IsDBNull(3) ? null : r.GetString(3);
            extRef = r.IsDBNull(4) ? null : r.GetString(4);
            json = r.GetString(5);
            created = r.GetDateTime(6);
            updated = r.GetDateTime(7);
        }

        var transfer = JsonSerializer.Deserialize<CanonicalTransfer>(json, JsonOptions)
            ?? throw new InvalidOperationException(
                $"stored transfer '{paymentId}' is not deserializable");
        transfer.State = state;
        transfer.SelectedRail = rail;
        transfer.SelectedProvider = provider;
        transfer.ExternalReference = extRef;

        var record = new TransferRecord
        {
            Transfer = transfer,
            State = state,
            SelectedRail = rail,
            SelectedProvider = provider,
            ExternalReference = extRef,
            CreatedAtUtc = new DateTimeOffset(DateTime.SpecifyKind(created, DateTimeKind.Utc)),
            UpdatedAtUtc = new DateTimeOffset(DateTime.SpecifyKind(updated, DateTimeKind.Utc)),
        };
        foreach (var id in await GetSettlementRecordIdsAsync(paymentId, ct))
            record.SettlementRecordIds.Add(id);
        return record;
    }

    private static async Task UpdateRowAsync(
        SqlConnection conn, string paymentId, TransferRecord record, CancellationToken ct)
    {
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            UPDATE stp_transfers SET
                State = @State, SelectedRail = @Rail, SelectedProvider = @Provider,
                ExternalReference = @ExtRef, TransferJson = @Json, UpdatedUtc = SYSUTCDATETIME()
            WHERE PaymentId = @PaymentId
            """;
        cmd.Parameters.AddWithValue("@PaymentId", paymentId);
        cmd.Parameters.AddWithValue("@State", record.State);
        cmd.Parameters.AddWithValue("@Rail", (object?)record.SelectedRail ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@Provider", (object?)record.SelectedProvider ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@ExtRef", (object?)record.ExternalReference ?? DBNull.Value);
        cmd.Parameters.AddWithValue("@Json", JsonSerializer.Serialize(record.Transfer, JsonOptions));
        await cmd.ExecuteNonQueryAsync(ct);
    }

    private async Task EnsureSchemaAsync(CancellationToken ct)
    {
        if (_schemaReady) return;
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            IF OBJECT_ID('dbo.stp_transfers', 'U') IS NULL
            CREATE TABLE dbo.stp_transfers (
                PaymentId NVARCHAR(128) NOT NULL PRIMARY KEY,
                IdempotencyKey NVARCHAR(256) NOT NULL,
                State NVARCHAR(32) NOT NULL,
                SelectedRail NVARCHAR(64) NULL,
                SelectedProvider NVARCHAR(64) NULL,
                ExternalReference NVARCHAR(256) NULL,
                TransferJson NVARCHAR(MAX) NOT NULL,
                CreatedUtc DATETIME2 NOT NULL,
                UpdatedUtc DATETIME2 NOT NULL,
                CONSTRAINT UQ_stp_transfers_idem UNIQUE (IdempotencyKey)
            );
            IF OBJECT_ID('dbo.stp_transfer_settlement_records', 'U') IS NULL
            CREATE TABLE dbo.stp_transfer_settlement_records (
                PaymentId NVARCHAR(128) NOT NULL,
                RecordId NVARCHAR(128) NOT NULL,
                CreatedUtc DATETIME2 NOT NULL,
                CONSTRAINT PK_stp_transfer_settlement_records PRIMARY KEY (PaymentId, RecordId)
            );
            """;
        await cmd.ExecuteNonQueryAsync(ct);
        _schemaReady = true;
    }
}
