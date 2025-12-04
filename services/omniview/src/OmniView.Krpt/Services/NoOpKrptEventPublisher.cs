using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// No-operation implementation of IKrptEventPublisher.
/// Used as the default when no Service Bus configuration is provided,
/// or for local development without external dependencies.
/// </summary>
public sealed class NoOpKrptEventPublisher : IKrptEventPublisher
{
    /// <summary>
    /// Does nothing - silently ignores the trigger.
    /// </summary>
    public Task PublishAsync(KrptTrigger trigger, CancellationToken ct = default)
    {
        return Task.CompletedTask;
    }
}
