using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.API.Models;
using Npgsql;

namespace KoreNet.API.Services.StandardBank;

/// <summary>Outcome of persisting a genuine inbound bank acknowledgement.</summary>
public enum BankAckPersistOutcome
{
    /// <summary>Written to settlement.bank_ack against a matched payment.</summary>
    Persisted,

    /// <summary>Already recorded — the same ack was replayed.</summary>
    Duplicate,

    /// <summary>No settlement.payment row carries this UETR, so the ack cannot be attributed.</summary>
    UnmatchedPayment,

    /// <summary>No database connection string is configured.</summary>
    NotConfigured,

    /// <summary>Persistence failed; the ack is retained in the in-memory store only.</summary>
    Failed,
}

public interface IStandardBankBankAckPersister
{
    Task<BankAckPersistOutcome> PersistAsync(
        StandardBankIso20022InboundAckRequest ack,
        CancellationToken ct = default);

    /// <summary>Resolve the UETR(s) recorded against a KoreID so an audit can poll bank status by KoreID.</summary>
    Task<IReadOnlyList<Guid>> ResolveUetrsByKoreIdAsync(
        string koreId,
        CancellationToken ct = default);
}

/// <summary>
/// Persists GENUINE Standard Bank acknowledgements (pain.002 / pacs.002) to
/// settlement.bank_ack. The ack is attributed to an existing settlement.payment row by
/// UETR; when no such payment exists the ack is reported as unmatched and NOT written —
/// creating a payment row to satisfy the foreign key would manufacture a settlement
/// record the bank never confirmed.
/// </summary>
public sealed class StandardBankBankAckPersister : IStandardBankBankAckPersister
{
    private const string BankName = "Standard Bank";
    private const string BankSwift = "SBZAZAJJ";
    private const string CreatedBy = "standardbank-iso20022-webhook";

    private readonly string _connectionString;
    private readonly ILogger<StandardBankBankAckPersister> _logger;

    public StandardBankBankAckPersister(
        IConfiguration configuration,
        ILogger<StandardBankBankAckPersister> logger)
    {
        _logger = logger;

        var cs = configuration.GetConnectionString("DefaultConnection")
            ?? configuration.GetConnectionString("FabricDb");
        if (string.IsNullOrWhiteSpace(cs) || cs.StartsWith("${") || cs.StartsWith("#{"))
        {
            cs = Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_POSTGRESQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricDb");
        }

        _connectionString = cs ?? string.Empty;
    }

    public async Task<BankAckPersistOutcome> PersistAsync(
        StandardBankIso20022InboundAckRequest ack,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(_connectionString))
        {
            _logger.LogError(
                "HIGH bank-ack persistence unavailable (no connection string) uetr={Uetr} errorTopic={ErrorTopic}",
                ack.Uetr, "korenet-settlement-errors");
            return BankAckPersistOutcome.NotConfigured;
        }

        if (!Guid.TryParse(ack.Uetr?.Trim(), out var uetr))
        {
            _logger.LogError(
                "HIGH bank-ack rejected: UETR is not a valid UUID uetr={Uetr} errorTopic={ErrorTopic}",
                ack.Uetr, "korenet-settlement-errors");
            return BankAckPersistOutcome.UnmatchedPayment;
        }

        try
        {
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);

            var paymentId = await ResolvePaymentIdAsync(conn, uetr, ct);
            if (paymentId is null)
            {
                _logger.LogWarning(
                    "Standard Bank ack received for a UETR with no settlement.payment row — not persisted "
                    + "(ack retained in memory only) uetr={Uetr} messageType={MessageType} status={Status}",
                    uetr, ack.MessageType, ack.TransactionStatus ?? ack.GroupStatus);
                return BankAckPersistOutcome.UnmatchedPayment;
            }

            return await InsertAckAsync(conn, paymentId.Value, ack, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "HIGH bank-ack persistence failed uetr={Uetr} messageType={MessageType} errorTopic={ErrorTopic}",
                uetr, ack.MessageType, "korenet-settlement-errors");
            return BankAckPersistOutcome.Failed;
        }
    }

    public async Task<IReadOnlyList<Guid>> ResolveUetrsByKoreIdAsync(
        string koreId,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(_connectionString))
        {
            _logger.LogError(
                "HIGH KoreID->UETR resolution unavailable (no connection string) koreId={KoreId} errorTopic={ErrorTopic}",
                koreId, "korenet-settlement-errors");
            return Array.Empty<Guid>();
        }

        if (!Guid.TryParse(koreId?.Trim(), out var koreGuid))
        {
            _logger.LogWarning(
                "KoreID->UETR resolution skipped: KoreID is not a valid UUID koreId={KoreId}", koreId);
            return Array.Empty<Guid>();
        }

        try
        {
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            const string sql = "SELECT uetr FROM settlement.payment WHERE kore_id = @koreId AND uetr IS NOT NULL";
            await using var cmd = new NpgsqlCommand(sql, conn);
            cmd.Parameters.AddWithValue("koreId", koreGuid);
            var uetrs = new List<Guid>();
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                if (!reader.IsDBNull(0))
                {
                    uetrs.Add(reader.GetGuid(0));
                }
            }
            return uetrs;
        }
        catch (Exception ex)
        {
            _logger.LogError(
                ex,
                "HIGH KoreID->UETR resolution failed koreId={KoreId} errorTopic={ErrorTopic}",
                koreId, "korenet-settlement-errors");
            return Array.Empty<Guid>();
        }
    }

    private static async Task<Guid?> ResolvePaymentIdAsync(
        NpgsqlConnection conn,
        Guid uetr,
        CancellationToken ct)
    {
        const string sql = "SELECT id FROM settlement.payment WHERE uetr = @uetr LIMIT 1";
        await using var cmd = new NpgsqlCommand(sql, conn);
        cmd.Parameters.AddWithValue("uetr", uetr);
        var result = await cmd.ExecuteScalarAsync(ct);
        return result is Guid id ? id : null;
    }

    private static async Task<BankAckPersistOutcome> InsertAckAsync(
        NpgsqlConnection conn,
        Guid paymentId,
        StandardBankIso20022InboundAckRequest ack,
        CancellationToken ct)
    {
        // Only the status the bank actually sent is recorded; nothing is inferred.
        var ackStatus = Trim(ack.TransactionStatus) ?? Trim(ack.GroupStatus) ?? "RECEIVED";
        var payloadHash = ComputeHash(ack.Iso20022Xml);
        var metadata = JsonSerializer.Serialize(new
        {
            source = ack.Source,
            runbookId = ack.RunbookId,
            koreId = ack.KoreId,
            groupStatus = ack.GroupStatus,
            transactionStatus = ack.TransactionStatus,
        });

        const string sql = """
            INSERT INTO settlement.bank_ack
                (id, payment_id, bank_role, bank_name, swift, ack_status, ack_ref, ack_at,
                 raw_payload_hash, message_type, reason_code, reason_description,
                 metadata_json, created_at, created_by)
            SELECT @id, @paymentId, @bankRole, @bankName, @swift, @ackStatus, NULL, @ackAt,
                   @hash, @messageType, @reasonCode, NULL, @metadata::jsonb, @createdAt, @createdBy
            WHERE NOT EXISTS (
                SELECT 1 FROM settlement.bank_ack
                WHERE payment_id = @paymentId
                  AND message_type = @messageType
                  AND raw_payload_hash IS NOT DISTINCT FROM @hash)
            """;

        var now = DateTime.UtcNow;
        await using var cmd = new NpgsqlCommand(sql, conn);
        cmd.Parameters.AddWithValue("id", Guid.NewGuid());
        cmd.Parameters.AddWithValue("paymentId", paymentId);
        cmd.Parameters.AddWithValue("bankRole", "DEBTOR_AGENT");
        cmd.Parameters.AddWithValue("bankName", BankName);
        cmd.Parameters.AddWithValue("swift", BankSwift);
        cmd.Parameters.AddWithValue("ackStatus", Truncate(ackStatus, 30));
        cmd.Parameters.AddWithValue("ackAt", now);
        cmd.Parameters.AddWithValue("hash", (object?)payloadHash ?? DBNull.Value);
        cmd.Parameters.AddWithValue("messageType", Truncate(ack.MessageType, 50));
        cmd.Parameters.AddWithValue("reasonCode", (object?)Truncate(Trim(ack.StatusReason), 50) ?? DBNull.Value);
        cmd.Parameters.AddWithValue("metadata", metadata);
        cmd.Parameters.AddWithValue("createdAt", now);
        cmd.Parameters.AddWithValue("createdBy", CreatedBy);

        var written = await cmd.ExecuteNonQueryAsync(ct);
        return written > 0 ? BankAckPersistOutcome.Persisted : BankAckPersistOutcome.Duplicate;
    }

    private static string? ComputeHash(string? xml)
    {
        if (string.IsNullOrWhiteSpace(xml))
        {
            return null;
        }

        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(xml))).ToLowerInvariant();
    }

    private static string? Trim(string? value) =>
        string.IsNullOrWhiteSpace(value) ? null : value.Trim();

    private static string? Truncate(string? value, int max) =>
        value is null || value.Length <= max ? value : value[..max];
}
