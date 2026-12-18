using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// Interface for publishing KRPT events to external messaging systems.
/// Implementations can publish to Azure Service Bus, log only, or no-op.
/// </summary>
public interface IKrptEventPublisher
{
    /// <summary>
    /// Publishes a KRPT trigger to the configured messaging system.
    /// </summary>
    /// <param name="trigger">The KRPT trigger to publish.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>Task representing the async operation.</returns>
    Task PublishAsync(KrptTrigger trigger, CancellationToken ct = default);
}
