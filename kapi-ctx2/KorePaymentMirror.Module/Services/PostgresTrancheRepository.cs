using System.Data.Common;
using System.Text.Json;
using KoreNet.Common.Persistence;
using KorePaymentMirror.Module.Models;

namespace KorePaymentMirror.Module.Services;

/// <summary>
/// PRODUCTION: SQL Server-backed tranche repository (Azure SQL / KoreNetProd).
/// All payment mirror tranches are persisted in the consolidated database.
/// No in-memory fallback. Fails fast if the database is unreachable.
/// </summary>
public sealed class PostgresTrancheRepository : ITrancheRepository
{
    private readonly string _connectionString;

    private const string CreateTableSql = @"
        IF OBJECT_ID(N'dbo.payment_mirror_tranches', 'U') IS NULL
        CREATE TABLE dbo.payment_mirror_tranches (
            uetr                    nvarchar(450)   NOT NULL PRIMARY KEY,
            customer_kore_id        nvarchar(450)   NOT NULL,
            asset                   nvarchar(100)   NOT NULL,
            recipient               nvarchar(500)   NOT NULL,
            destination_vault       nvarchar(500)   NOT NULL,
            minted_amount           decimal(38,8)   NOT NULL,
            outstanding             decimal(38,8)   NOT NULL,
            fiat_redeemed           decimal(38,8)   NOT NULL,
            proceeds_captured       decimal(38,8)   NOT NULL,
            minted_at               datetimeoffset  NOT NULL,
            settled_at              datetimeoffset  NULL,
            status                  nvarchar(50)    NOT NULL,
            rail_ref                nvarchar(200)   NOT NULL,
            tx_hash_mint            nvarchar(200)   NULL,
            tx_hash_settle          nvarchar(200)   NULL,
            tx_hash_redeem          nvarchar(200)   NULL,
            tx_hash_proceeds        nvarchar(200)   NULL,
            receipt_nft_token_id    nvarchar(200)   NULL
        );
        IF NOT EXISTS (SELECT 1 FROM sys.indexes
                       WHERE name = N'IX_payment_mirror_tranches_status'
                         AND object_id = OBJECT_ID(N'dbo.payment_mirror_tranches'))
            CREATE INDEX IX_payment_mirror_tranches_status
                ON dbo.payment_mirror_tranches (status);
    ";

    public PostgresTrancheRepository()
    {
        _connectionString = KoreDb.ResolveConnectionString(null, "MirrorDb")
            ?? throw new InvalidOperationException(
                "SQL Server connection string is not configured; PaymentMirror refuses to start (fail-closed).");
        EnsureSchemaAsync().GetAwaiter().GetResult();
    }

    private async Task EnsureSchemaAsync()
    {
        await using var conn = KoreDb.Create(_connectionString);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = CreateTableSql;
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task UpsertAsync(Tranche tranche, CancellationToken ct = default)
    {
        await using var conn = KoreDb.Create(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            IF EXISTS (SELECT 1 FROM dbo.payment_mirror_tranches WITH (UPDLOCK, HOLDLOCK) WHERE uetr = @uetr)
                UPDATE dbo.payment_mirror_tranches SET
                    customer_kore_id        = @customerKoreId,
                    asset                   = @asset,
                    recipient               = @recipient,
                    destination_vault       = @destinationVault,
                    minted_amount           = @mintedAmount,
                    outstanding             = @outstanding,
                    fiat_redeemed           = @fiatRedeemed,
                    proceeds_captured       = @proceedsCaptured,
                    minted_at               = @mintedAt,
                    settled_at              = @settledAt,
                    status                  = @status,
                    rail_ref                = @railRef,
                    tx_hash_mint            = @txHashMint,
                    tx_hash_settle          = @txHashSettle,
                    tx_hash_redeem          = @txHashRedeem,
                    tx_hash_proceeds        = @txHashProceeds,
                    receipt_nft_token_id    = @receiptNftTokenId
                WHERE uetr = @uetr;
            ELSE
                INSERT INTO dbo.payment_mirror_tranches
                    (uetr, customer_kore_id, asset, recipient, destination_vault,
                     minted_amount, outstanding, fiat_redeemed, proceeds_captured,
                     minted_at, settled_at, status, rail_ref,
                     tx_hash_mint, tx_hash_settle, tx_hash_redeem, tx_hash_proceeds, receipt_nft_token_id)
                VALUES
                    (@uetr, @customerKoreId, @asset, @recipient, @destinationVault,
                     @mintedAmount, @outstanding, @fiatRedeemed, @proceedsCaptured,
                     @mintedAt, @settledAt, @status, @railRef,
                     @txHashMint, @txHashSettle, @txHashRedeem, @txHashProceeds, @receiptNftTokenId);";
        cmd.AddParam("uetr", tranche.Uetr);
        cmd.AddParam("customerKoreId", tranche.CustomerKoreId);
        cmd.AddParam("asset", tranche.Asset);
        cmd.AddParam("recipient", tranche.Recipient);
        cmd.AddParam("destinationVault", tranche.DestinationVault);
        cmd.AddParam("mintedAmount", tranche.MintedAmount);
        cmd.AddParam("outstanding", tranche.Outstanding);
        cmd.AddParam("fiatRedeemed", tranche.FiatRedeemed);
        cmd.AddParam("proceedsCaptured", tranche.ProceedsCaptured);
        cmd.AddParam("mintedAt", tranche.MintedAt);
        cmd.AddParam("settledAt", (object?)tranche.SettledAt ?? DBNull.Value);
        cmd.AddParam("status", tranche.Status.ToString());
        cmd.AddParam("railRef", tranche.RailRef);
        cmd.AddParam("txHashMint", (object?)tranche.TxHashMint ?? DBNull.Value);
        cmd.AddParam("txHashSettle", (object?)tranche.TxHashSettle ?? DBNull.Value);
        cmd.AddParam("txHashRedeem", (object?)tranche.TxHashRedeem ?? DBNull.Value);
        cmd.AddParam("txHashProceeds", (object?)tranche.TxHashProceeds ?? DBNull.Value);
        cmd.AddParam("receiptNftTokenId", (object?)tranche.ReceiptNftTokenId ?? DBNull.Value);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task<Tranche?> GetAsync(string uetr, CancellationToken ct = default)
    {
        await using var conn = KoreDb.Create(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = @"
            SELECT uetr, customer_kore_id, asset, recipient, destination_vault,
                   minted_amount, outstanding, fiat_redeemed, proceeds_captured,
                   minted_at, settled_at, status, rail_ref,
                   tx_hash_mint, tx_hash_settle, tx_hash_redeem, tx_hash_proceeds, receipt_nft_token_id
            FROM dbo.payment_mirror_tranches WHERE uetr = @uetr";
        cmd.AddParam("uetr", uetr);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        if (!await reader.ReadAsync(ct)) return null;
        return MapRow(reader);
    }

    public async Task<IReadOnlyList<Tranche>> ListAsync(TrancheStatus? status, int limit, CancellationToken ct = default)
    {
        await using var conn = KoreDb.Create(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        var sql = @"
            SELECT TOP (@limit) uetr, customer_kore_id, asset, recipient, destination_vault,
                   minted_amount, outstanding, fiat_redeemed, proceeds_captured,
                   minted_at, settled_at, status, rail_ref,
                   tx_hash_mint, tx_hash_settle, tx_hash_redeem, tx_hash_proceeds, receipt_nft_token_id
            FROM dbo.payment_mirror_tranches";
        if (status.HasValue)
        {
            sql += @"
                WHERE status = @status
                ORDER BY minted_at DESC";
            cmd.AddParam("status", status.Value.ToString());
        }
        else
        {
            sql += @"
                ORDER BY minted_at DESC";
        }
        cmd.CommandText = sql;
        cmd.AddParam("limit", limit);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        var result = new List<Tranche>();
        while (await reader.ReadAsync(ct))
            result.Add(MapRow(reader));
        return result;
    }

    private static Tranche MapRow(DbDataReader r) => new(
        Uetr: r.GetString(0),
        CustomerKoreId: r.GetString(1),
        Asset: r.GetString(2),
        Recipient: r.GetString(3),
        DestinationVault: r.GetString(4),
        MintedAmount: r.GetDecimal(5),
        Outstanding: r.GetDecimal(6),
        FiatRedeemed: r.GetDecimal(7),
        ProceedsCaptured: r.GetDecimal(8),
        MintedAt: r.GetFieldValue<DateTimeOffset>(9),
        SettledAt: r.IsDBNull(10) ? null : r.GetFieldValue<DateTimeOffset>(10),
        Status: Enum.Parse<TrancheStatus>(r.GetString(11)),
        RailRef: r.GetString(12),
        TxHashMint: r.IsDBNull(13) ? null : r.GetString(13),
        TxHashSettle: r.IsDBNull(14) ? null : r.GetString(14),
        TxHashRedeem: r.IsDBNull(15) ? null : r.GetString(15),
        TxHashProceeds: r.IsDBNull(16) ? null : r.GetString(16),
        ReceiptNftTokenId: r.IsDBNull(17) ? null : r.GetString(17)
    );
}
