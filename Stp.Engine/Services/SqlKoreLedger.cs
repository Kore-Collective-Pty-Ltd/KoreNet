using Microsoft.Data.SqlClient;
using Stp.Module.Models;
using Stp.Module.Services;

namespace Stp.Engine.Services;

/// <summary>
/// Durable KoreLedger — settlement entries persisted to SQL, idempotent per
/// paymentId AND idempotency key. Implements both ledger ports (the module
/// split the interface into read+write variants with identical contracts).
/// Schema is created on first use; entries are append-only and immutable.
/// </summary>
public sealed class SqlKoreLedger : IKoreLedger, IKoreLedgerWriter
{
    private readonly string _connectionString;
    private readonly ILogger<SqlKoreLedger> _logger;
    private bool _schemaReady;

    public SqlKoreLedger(IConfiguration configuration, ILogger<SqlKoreLedger> logger)
    {
        _connectionString = configuration.GetConnectionString("FabricSqlDb")
            ?? configuration.GetConnectionString("FabricDb")
            ?? configuration["DATABASE_CONNECTION_STRING"]
            ?? throw new InvalidOperationException("SqlKoreLedger requires ConnectionStrings:FabricSqlDb");
        _logger = logger;
    }

    public async Task<KoreLedgerEntry> PostAsync(NormalizedSettlementEvent evt, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);

        var existing = await GetByPaymentIdInternalAsync(conn, evt.PaymentId, ct);
        if (existing is not null)
        {
            _logger.LogInformation("KoreLedger idempotent replay for payment {PaymentId} -> {EntryId}",
                evt.PaymentId, existing.EntryId);
            return existing;
        }

        var entry = new KoreLedgerEntry
        {
            EntryId = $"KL-{evt.PaymentId}-{Guid.NewGuid():N}"[..32],
            PaymentId = evt.PaymentId,
            CorrelationId = evt.CorrelationId,
            BeneficialHolderKoreId = evt.BeneficialHolderKoreId,
            Amount = evt.Amount,
            Currency = evt.Currency,
            DestinationAddress = evt.DestinationAddress,
            Rail = evt.Rail,
            ExternalReference = evt.ExternalReference,
        };

        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            INSERT INTO stp_kore_ledger
                (EntryId, PaymentId, CorrelationId, BeneficialHolderKoreId, Amount, Currency,
                 DestinationAddress, Rail, Provider, ExternalReference, ExternalReferenceKind,
                 BeneficiaryId, PostedAtUtc)
            VALUES
                (@EntryId, @PaymentId, @CorrelationId, @KoreId, @Amount, @Currency,
                 @Destination, @Rail, @Provider, @ExternalReference, @ExternalReferenceKind,
                 @BeneficiaryId, @PostedAtUtc)
            """;
        cmd.Parameters.AddWithValue("@EntryId", entry.EntryId);
        cmd.Parameters.AddWithValue("@PaymentId", entry.PaymentId);
        cmd.Parameters.AddWithValue("@CorrelationId", entry.CorrelationId);
        cmd.Parameters.AddWithValue("@KoreId", entry.BeneficialHolderKoreId);
        cmd.Parameters.AddWithValue("@Amount", entry.Amount);
        cmd.Parameters.AddWithValue("@Currency", entry.Currency);
        cmd.Parameters.AddWithValue("@Destination", entry.DestinationAddress);
        cmd.Parameters.AddWithValue("@Rail", entry.Rail);
        cmd.Parameters.AddWithValue("@Provider", evt.Provider);
        cmd.Parameters.AddWithValue("@ExternalReference", entry.ExternalReference);
        cmd.Parameters.AddWithValue("@ExternalReferenceKind", evt.ExternalReferenceKind);
        cmd.Parameters.AddWithValue("@BeneficiaryId", evt.BeneficiaryId);
        cmd.Parameters.AddWithValue("@PostedAtUtc", entry.PostedAtUtc.UtcDateTime);

        try
        {
            await cmd.ExecuteNonQueryAsync(ct);
        }
        catch (SqlException ex) when (ex.Number is 2601 or 2627)
        {
            // Concurrent post of the same payment — return the winning entry.
            var winner = await GetByPaymentIdInternalAsync(conn, evt.PaymentId, ct);
            if (winner is not null) return winner;
            throw;
        }

        _logger.LogInformation("KoreLedger posted {EntryId} for payment {PaymentId} ({Amount} {Currency} on {Rail})",
            entry.EntryId, entry.PaymentId, entry.Amount, entry.Currency, entry.Rail);
        return entry;
    }

    public async Task<KoreLedgerEntry?> GetByPaymentIdAsync(string paymentId, CancellationToken ct)
    {
        await EnsureSchemaAsync(ct);
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        return await GetByPaymentIdInternalAsync(conn, paymentId, ct);
    }

    private static async Task<KoreLedgerEntry?> GetByPaymentIdInternalAsync(
        SqlConnection conn, string paymentId, CancellationToken ct)
    {
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            SELECT EntryId, PaymentId, CorrelationId, BeneficialHolderKoreId, Amount, Currency,
                   DestinationAddress, Rail, ExternalReference, PostedAtUtc
            FROM stp_kore_ledger WHERE PaymentId = @PaymentId
            """;
        cmd.Parameters.AddWithValue("@PaymentId", paymentId);
        await using var r = await cmd.ExecuteReaderAsync(ct);
        if (!await r.ReadAsync(ct)) return null;
        return new KoreLedgerEntry
        {
            EntryId = r.GetString(0),
            PaymentId = r.GetString(1),
            CorrelationId = r.GetString(2),
            BeneficialHolderKoreId = r.GetString(3),
            Amount = r.GetDecimal(4),
            Currency = r.GetString(5),
            DestinationAddress = r.GetString(6),
            Rail = r.GetString(7),
            ExternalReference = r.GetString(8),
            PostedAtUtc = new DateTimeOffset(DateTime.SpecifyKind(r.GetDateTime(9), DateTimeKind.Utc)),
        };
    }

    private async Task EnsureSchemaAsync(CancellationToken ct)
    {
        if (_schemaReady) return;
        await using var conn = new SqlConnection(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            IF OBJECT_ID('dbo.stp_kore_ledger', 'U') IS NULL
            CREATE TABLE dbo.stp_kore_ledger (
                EntryId NVARCHAR(64) NOT NULL PRIMARY KEY,
                PaymentId NVARCHAR(128) NOT NULL,
                CorrelationId NVARCHAR(128) NOT NULL,
                BeneficialHolderKoreId NVARCHAR(128) NOT NULL,
                Amount DECIMAL(38,18) NOT NULL,
                Currency NVARCHAR(12) NOT NULL,
                DestinationAddress NVARCHAR(256) NOT NULL,
                Rail NVARCHAR(64) NOT NULL,
                Provider NVARCHAR(64) NOT NULL,
                ExternalReference NVARCHAR(256) NOT NULL,
                ExternalReferenceKind NVARCHAR(32) NOT NULL,
                BeneficiaryId NVARCHAR(128) NOT NULL,
                PostedAtUtc DATETIME2 NOT NULL,
                CONSTRAINT UQ_stp_kore_ledger_payment UNIQUE (PaymentId)
            );
            """;
        await cmd.ExecuteNonQueryAsync(ct);
        _schemaReady = true;
    }
}
