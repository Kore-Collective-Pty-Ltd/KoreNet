using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// No-operation implementation of IKrptKoreChainAnchor.
/// Used as the default when no KoreChain gateway is configured,
/// or for local development without external dependencies.
/// </summary>
public sealed class NoOpKoreChainAnchor : IKrptKoreChainAnchor
{
    /// <summary>
    /// Does nothing - silently ignores the anchor request.
    /// </summary>
    public Task AnchorAsync(KrptTrigger trigger, string? ledgerRefId = null, CancellationToken ct = default)
    {
        return Task.CompletedTask;
    }
}
