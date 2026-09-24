using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// Interface for anchoring KRPT events to KoreChain.
/// Implementations hash the KRPT payload and submit it to the KoreChain gateway
/// for on-chain anchoring as an operational event.
/// </summary>
public interface IKrptKoreChainAnchor
{
    /// <summary>
    /// Anchors a KRPT trigger to KoreChain by hashing the payload and submitting
    /// to the KoreChain gateway.
    /// </summary>
    /// <param name="trigger">The KRPT trigger to anchor.</param>
    /// <param name="ledgerRefId">Optional reference ID from KoreLedger anchor.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>Task representing the async operation.</returns>
    Task AnchorAsync(KrptTrigger trigger, string? ledgerRefId = null, CancellationToken ct = default);
}
