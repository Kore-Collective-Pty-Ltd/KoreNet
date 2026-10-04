using System.Data.Common;
using System.Text.Json;
using KoreNet.Common.Persistence;
using KorePaymentMirror.Module.Models;

namespace KorePaymentMirror.Module.Services;

/// <summary>
/// PRODUCTION: PostgreSQL-backed tranche repository.
/// All payment mirror tranches are persisted in the korenet_fabric database.
/// No in-memory fallback. Fails fast if the database is unreachable.
/// </summary>
public sealed class PostgresTrancheRepository : ITrancheRepository
{
    private readonly string _connectionString;

    private const string CreateTableSql = @"
        CREATE TABLE IF NOT EXISTS payment_mirror_tranches (
            uetr                    TEXT        PRIMARY KEY,
            customer_kore_id        TEXT        NOT NULL,
            asset                   TEXT        NOT NULL,
            recipient               TEXT        NOT NULL,
            destination_vault       TEXT        NOT NULL,
            minted_amount           NUMERIC     NOT NULL,
            outstanding             NUMERIC     NOT NULL,
            fiat_redeemed           NUMERIC     NOT NULL,
            proceeds_captured       NUMERIC     NOT NULL,
            minted_at               TIMESTAMPTZ NOT NULL,
            settled_at              TIMESTAMPTZ,
            status                  TEXT        NOT NULL,
            rail_ref                TEXT        NOT NULL,
            tx_hash_mint            TEXT,
            tx_hash_settle          TEXT,
            tx_hash_redeem          TEXT,
            tx_hash_proceeds        TEXT,
            receipt_nft_token_id    TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_payment_mirror_tranches_status ON payment_mirror_tranches (status);
    ";

    public PostgresTrancheRepository(string connectionString)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
        EnsureSchemaAsync().GetAwaiter().GetResult();
    }

    private async Task EnsureSchemaAsync()
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Ddl(CreateTableSql);
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task UpsertAsync(Tranche tranche, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.IsSqlServer(KoreDb.Provider())
            ? @"
            MERGE dbo.payment_mirror_tranches WITH (HOLDLOCK) AS T
            USING (SELECT @uetr AS uetr) S ON T.uetr = S.uetr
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
                 @txHashMint, @txHashSettle, @txHashRedeem, @txHashProceeds, @receiptNftTokenId);"
            : @"
            INSERT INTO payment_mirror_tranches
                (uetr, customer_kore_id, asset, recipient, destination_vault,
                 minted_amount, outstanding, fiat_redeemed, proceeds_captured,
                 minted_at, settled_at, status, rail_ref,
                 tx_hash_mint, tx_hash_settle, tx_hash_redeem, tx_hash_proceeds, receipt_nft_token_id)
            VALUES
                (@uetr, @customerKoreId, @asset, @recipient, @destinationVault,
                 @mintedAmount, @outstanding, @fiatRedeemed, @proceedsCaptured,
                 @mintedAt, @settledAt, @status, @railRef,
                 @txHashMint, @txHashSettle, @txHashRedeem, @txHashProceeds, @receiptNftTokenId)
            ON CONFLICT (uetr) DO UPDATE SET
                customer_kore_id        = EXCLUDED.customer_kore_id,
                asset                   = EXCLUDED.asset,
                recipient               = EXCLUDED.recipient,
                destination_vault       = EXCLUDED.destination_vault,
                minted_amount           = EXCLUDED.minted_amount,
                outstanding             = EXCLUDED.outstanding,
                fiat_redeemed           = EXCLUDED.fiat_redeemed,
                proceeds_captured       = EXCLUDED.proceeds_captured,
                minted_at               = EXCLUDED.minted_at,
                settled_at              = EXCLUDED.settled_at,
                status                  = EXCLUDED.status,
                rail_ref                = EXCLUDED.rail_ref,
                tx_hash_mint            = EXCLUDED.tx_hash_mint,
                tx_hash_settle          = EXCLUDED.tx_hash_settle,
                tx_hash_redeem          = EXCLUDED.tx_hash_redeem,
                tx_hash_proceeds        = EXCLUDED.tx_hash_proceeds,
                receipt_nft_token_id    = EXCLUDED.receipt_nft_token_id";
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
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = KoreDb.Sql(@"
            SELECT uetr, customer_kore_id, asset, recipient, destination_vault,
                   minted_amount, outstanding, fiat_redeemed, proceeds_captured,
                   minted_at, settled_at, status, rail_ref,
                   tx_hash_mint, tx_hash_settle, tx_hash_redeem, tx_hash_proceeds, receipt_nft_token_id
            FROM payment_mirror_tranches WHERE uetr = @uetr");
        cmd.AddParam("uetr", uetr);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        if (!await reader.ReadAsync(ct)) return null;
        return MapRow(reader);
    }

    public async Task<IReadOnlyList<Tranche>> ListAsync(TrancheStatus? status, int limit, CancellationToken ct = default)
    {
        await using var conn = KoreDb.CreateResolved(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        if (status.HasValue)
        {
            cmd.CommandText = KoreDb.Sql(@"
                SELECT uetr, customer_kore_id, asset, recipient, destination_vault,
                       minted_amount, outstanding, fiat_redeemed, proceeds_captured,
                       minted_at, settled_at, status, rail_ref,
                       tx_hash_mint, tx_hash_settle, tx_hash_redeem, tx_hash_proceeds, receipt_nft_token_id
                FROM payment_mirror_tranches
                WHERE status = @status
                ORDER BY minted_at DESC LIMIT @limit");
            cmd.AddParam("status", status.Value.ToString());
        }
        else
        {
            cmd.CommandText = KoreDb.Sql(@"
                SELECT uetr, customer_kore_id, asset, recipient, destination_vault,
                       minted_amount, outstanding, fiat_redeemed, proceeds_captured,
                       minted_at, settled_at, status, rail_ref,
                       tx_hash_mint, tx_hash_settle, tx_hash_redeem, tx_hash_proceeds, receipt_nft_token_id
                FROM payment_mirror_tranches
                ORDER BY minted_at DESC LIMIT @limit");
        }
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
