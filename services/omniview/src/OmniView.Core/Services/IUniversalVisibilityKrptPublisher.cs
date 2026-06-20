using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Result of publishing a transaction visibility KRPT event.
/// </summary>
public sealed class KrptPublishResult
{
    /// <summary>
    /// Whether the KRPT event was published successfully.
    /// </summary>
    public bool Published { get; set; }

    /// <summary>
    /// KoreLedger anchor reference ID if anchored.
    /// </summary>
    public string? LedgerRefId { get; set; }

    /// <summary>
    /// Whether KoreChain anchor was successful.
    /// </summary>
    public bool ChainAnchored { get; set; }

    /// <summary>
    /// Error message if any step failed.
    /// </summary>
    public string? Error { get; set; }
}

/// <summary>
/// Interface for publishing transaction visibility events to the KRPT pipeline.
/// Handles publishing to Service Bus, Sentinel, KoreLedger, and KoreChain.
/// </summary>
public interface IUniversalVisibilityKrptPublisher
{
    /// <summary>
    /// Publishes a transaction visibility event to the KRPT pipeline.
    /// </summary>
    /// <param name="transaction">The KoreNet transaction.</param>
    /// <param name="visibilityRecord">The corresponding visibility record.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>Result of the publish operation.</returns>
    Task<KrptPublishResult> PublishTransactionVisibilityAsync(
        KoreTransaction transaction,
        VisibilityRecord visibilityRecord,
        CancellationToken ct = default);
}
