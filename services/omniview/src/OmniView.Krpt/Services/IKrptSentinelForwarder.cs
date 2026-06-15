using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// Interface for forwarding KRPT triggers to Sentinel for ingestion and display.
/// </summary>
public interface IKrptSentinelForwarder
{
    /// <summary>
    /// Forwards a KRPT trigger to the Sentinel HTTP endpoint.
    /// </summary>
    /// <param name="trigger">The KRPT trigger to forward.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>True if forwarding succeeded, false otherwise.</returns>
    Task<bool> ForwardAsync(KrptTrigger trigger, CancellationToken ct = default);
}
