using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Interface for mapping KoreNet transactions to OmniView VisibilityRecords.
/// </summary>
public interface IKoreTransactionToVisibilityMapper
{
    /// <summary>
    /// Maps a KoreTransaction to a VisibilityRecord for OmniView tracking.
    /// </summary>
    /// <param name="transaction">The KoreNet transaction to map.</param>
    /// <returns>A VisibilityRecord representing the transaction.</returns>
    VisibilityRecord Map(KoreTransaction transaction);

    /// <summary>
    /// Maps multiple KoreTransactions to VisibilityRecords.
    /// </summary>
    /// <param name="transactions">The KoreNet transactions to map.</param>
    /// <returns>A collection of VisibilityRecords.</returns>
    IEnumerable<VisibilityRecord> MapMany(IEnumerable<KoreTransaction> transactions);
}
