using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// Interface for anchoring KRPT events to KoreLedger.
/// Implementations submit KRPT triggers to the KoreLedger service
/// for permanent ledger anchoring and audit trail.
/// </summary>
public interface IKrptLedgerAnchor
{
    /// <summary>
    /// Anchors a KRPT trigger to KoreLedger by submitting it to the ledger service.
    /// </summary>
    /// <param name="trigger">The KRPT trigger to anchor.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>The ledger reference ID if successful, null otherwise.</returns>
    Task<string?> AnchorAsync(KrptTrigger trigger, CancellationToken ct = default);
}
