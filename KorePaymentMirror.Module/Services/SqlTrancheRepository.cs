using System.Text.Json;
using KoreNet.Common.Persistence;
using KorePaymentMirror.Module.Models;
using Microsoft.Data.SqlClient;

namespace KorePaymentMirror.Module.Services;

/// <summary>
/// PRODUCTION: Azure SQL-backed tranche repository.
/// All payment mirror tranches are persisted in KoreNetProd.dbo.payment_mirror_tranches.
/// No in-memory fallback. Fails fast if the database is unreachable.
/// </summary>
public sealed class SqlTrancheRepository : ITrancheRepository
{
    private readonly string _connectionString;
    private bool _schemaInitialised;
    private readonly SemaphoreSlim _schemaLock = new(1, 1);

    private const string CreateTableSql = @"
        IF OBJECT_ID(N'dbo.payment_mirror_tranches', 'U') IS NULL
        CREATE TABLE dbo.payment_mirror_tranches (
            uetr                    NVARCHAR(450) NOT NULL PRIMARY KEY,
            customer_kore_id        NVARCHAR(200) NOT NULL,
            asset                   NVARCHAR(100) NOT NULL,
            recipient               NVARCHAR(200) NOT NULL,
            destination_vault       NVARCHAR(200) NOT NULL,
            minted_amount           DECIMAL(38,8) NOT NULL,
            outstanding             DECIMAL(38,8) NOT NULL,
            fiat_redeemed           DECIMAL(38,8) NOT NULL,
            proceeds_captured       DECIMAL(38,8) NOT NULL,
            minted_at               DATETIMEOFFSET NOT NULL,
            settled_at              DATETIMEOFFSET NULL,
            status                  NVARCHAR(50) NOT NULL,
            rail_ref                NVARCHAR(200) NOT NULL,
            tx_hash_mint            NVARCHAR(200) NULL,
            tx_hash_settle          NVARCHAR(200) NULL,
            tx_hash_redeem          NVARCHAR(200) NULL,
            tx_hash_proceeds        NVARCHAR(200) NULL,
            receipt_nft_token_id    NVARCHAR(200) NULL
        );
        IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_payment_mirror_tranches_status')
            CREATE INDEX idx_payment_mirror_tranches_status ON dbo.payment_mirror_tranches (status);
    ";

    private const string SelectColumns = @"
        uetr, customer_kore_id, asset, recipient, destination_vault,
        minted_amount, outstanding, fiat_redeemed, proceeds_captured,
        minted_at, settled_at, status, rail_ref,
        tx_hash_mint, tx_hash_settle, tx_hash_redeem, tx_hash_proceeds, receipt_nft_token_id";

    public SqlTrancheRepository(string connectionString)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
    }

    private async Task EnsureSchemaAsync()
    {
        if (_schemaInitialised) return;
        await _schemaLock.WaitAsync();
        try
        {
            if (_schemaInitialised) return;
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync();
            await using var cmd = conn.Command(CreateTableSql, null);
            await cmd.ExecuteNonQueryAsync();
            _schemaInitialised = true;
        }
        finally { _schemaLock.Release(); }
    }

    public async Task UpsertAsync(Tranche tranche, CancellationToken ct = default)
    {
        await EnsureSchemaAsync();
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.Command(@"
            MERGE dbo.payment_mirror_tranches AS t
            USING (SELECT @uetr AS uetr) AS s
            ON t.uetr = s.uetr
            WHEN MATCHED THEN UPDATE SET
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
            WHEN NOT MATCHED THEN INSERT
                (uetr, customer_kore_id, asset, recipient, destination_vault,
                 minted_amount, outstanding, fiat_redeemed, proceeds_captured,
                 minted_at, settled_at, status, rail_ref,
                 tx_hash_mint, tx_hash_settle, tx_hash_redeem, tx_hash_proceeds, receipt_nft_token_id)
                VALUES
                (@uetr, @customerKoreId, @asset, @recipient, @destinationVault,
                 @mintedAmount, @outstanding, @fiatRedeemed, @proceedsCaptured,
                 @mintedAt, @settledAt, @status, @railRef,
                 @txHashMint, @txHashSettle, @txHashRedeem, @txHashProceeds, @receiptNftTokenId);", null);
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
        await EnsureSchemaAsync();
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.Command(
            $"SELECT {SelectColumns} FROM dbo.payment_mirror_tranches WHERE uetr = @uetr", null);
        cmd.AddParam("uetr", uetr);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        if (!await reader.ReadAsync(ct)) return null;
        return MapRow(reader);
    }

    public async Task<IReadOnlyList<Tranche>> ListAsync(TrancheStatus? status, int limit, CancellationToken ct = default)
    {
        await EnsureSchemaAsync();
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        string sql;
        if (status.HasValue)
        {
            sql = $@"
                SELECT TOP (@limit) {SelectColumns}
                FROM dbo.payment_mirror_tranches
                WHERE status = @status
                ORDER BY minted_at DESC";
        }
        else
        {
            sql = $@"
                SELECT TOP (@limit) {SelectColumns}
                FROM dbo.payment_mirror_tranches
                ORDER BY minted_at DESC";
        }
        await using var cmd = conn.Command(sql, null);
        if (status.HasValue) cmd.AddParam("status", status.Value.ToString());
        cmd.AddParam("limit", limit);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        var result = new List<Tranche>();
        while (await reader.ReadAsync(ct))
            result.Add(MapRow(reader));
        return result;
    }

    private static Tranche MapRow(System.Data.Common.DbDataReader r) => new(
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
