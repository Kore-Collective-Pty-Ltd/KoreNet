using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Implementation of IKoreTransactionToVisibilityMapper that maps KoreNet transactions
/// to OmniView VisibilityRecords for universal visibility tracking.
/// </summary>
public sealed class KoreTransactionToVisibilityMapper : IKoreTransactionToVisibilityMapper
{
    /// <summary>
    /// Maps a KoreTransaction to a VisibilityRecord.
    /// Uses deterministic ID generation based on transaction ID for idempotency.
    /// </summary>
    /// <param name="transaction">The KoreNet transaction to map.</param>
    /// <returns>A VisibilityRecord representing the transaction.</returns>
    public VisibilityRecord Map(KoreTransaction transaction)
    {
        ArgumentNullException.ThrowIfNull(transaction);

        return new VisibilityRecord
        {
            // Use deterministic GUID based on transaction ID for idempotency
            Id = GenerateDeterministicGuid(transaction.Id),
            SourceSystem = transaction.SourceSystem,
            VaultId = transaction.VaultId ?? string.Empty,
            BankAccountNumber = transaction.BankAccountNumber,
            BankName = transaction.BankName,
            SwiftOrIban = transaction.BankSwift,
            KoreId = transaction.KoreId,
            Uetr = transaction.Uetr,
            Amount = transaction.Amount,
            Currency = transaction.Currency,
            Direction = MapDirection(transaction.Direction),
            TimestampUtc = transaction.CreatedAtUtc,
            Status = MapStatus(transaction.Status, transaction.GlPosted),
            ErrorCode = string.IsNullOrEmpty(transaction.LastError) ? null : "TX_ERROR",
            ErrorDescription = transaction.LastError
        };
    }

    /// <summary>
    /// Maps multiple KoreTransactions to VisibilityRecords.
    /// </summary>
    /// <param name="transactions">The KoreNet transactions to map.</param>
    /// <returns>A collection of VisibilityRecords.</returns>
    public IEnumerable<VisibilityRecord> MapMany(IEnumerable<KoreTransaction> transactions)
    {
        ArgumentNullException.ThrowIfNull(transactions);

        foreach (var transaction in transactions)
        {
            yield return Map(transaction);
        }
    }

    /// <summary>
    /// Generates a deterministic GUID based on the transaction ID.
    /// This ensures that re-ingesting the same transaction produces the same VisibilityRecord ID.
    /// </summary>
    private static Guid GenerateDeterministicGuid(Guid transactionId)
    {
        // Use a namespace GUID for OmniView visibility records
        var namespaceGuid = new Guid("6ba7b810-9dad-11d1-80b4-00c04fd430c8"); // DNS namespace UUID
        var nameBytes = transactionId.ToByteArray();
        var namespaceBytes = namespaceGuid.ToByteArray();

        // XOR the bytes to create a deterministic but different GUID
        var resultBytes = new byte[16];
        for (int i = 0; i < 16; i++)
        {
            resultBytes[i] = (byte)(nameBytes[i] ^ namespaceBytes[i]);
        }

        // Set version to 5 (SHA-1 based) and variant
        resultBytes[6] = (byte)((resultBytes[6] & 0x0F) | 0x50);
        resultBytes[8] = (byte)((resultBytes[8] & 0x3F) | 0x80);

        return new Guid(resultBytes);
    }

    /// <summary>
    /// Maps transaction direction to VisibilityRecord direction format.
    /// </summary>
    private static string MapDirection(string direction)
    {
        return direction?.ToUpperInvariant() switch
        {
            "OUT" or "DEBIT" or "DR" => "Out",
            "IN" or "CREDIT" or "CR" => "In",
            _ => "Out" // Default to Out for unknown directions
        };
    }

    /// <summary>
    /// Maps transaction status to VisibilityRecord status.
    /// </summary>
    private static string MapStatus(string status, bool glPosted)
    {
        // If GL posted, consider it as Posted
        if (glPosted)
        {
            return "Posted";
        }

        return status?.ToUpperInvariant() switch
        {
            "COMPLETED" or "SETTLED" or "SUCCESS" or "POSTED" => "Posted",
            "PENDING" or "PROCESSING" or "IN_PROGRESS" => "Pending",
            "VISIBLE" or "AVAILABLE" => "Visible",
            "ERROR" or "FAILED" or "REJECTED" => "Error",
            _ => "Pending" // Default to Pending for unknown statuses
        };
    }
}
