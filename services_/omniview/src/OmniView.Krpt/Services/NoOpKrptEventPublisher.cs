using Microsoft.Extensions.Logging;
using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// No-operation implementation of IKrptEventPublisher.
/// Used when KRPT event publishing is disabled or not configured.
/// </summary>
public sealed class NoOpKrptEventPublisher : IKrptEventPublisher
{
    private readonly ILogger<NoOpKrptEventPublisher>? _logger;

    public NoOpKrptEventPublisher(ILogger<NoOpKrptEventPublisher>? logger = null)
    {
        _logger = logger;
        _logger?.LogInformation("NoOpKrptEventPublisher initialized - KRPT events will not be published");
    }

    /// <summary>
    /// No-op implementation that logs the trigger but does not publish it.
    /// </summary>
    public Task PublishAsync(KrptTrigger trigger, CancellationToken ct = default)
    {
        _logger?.LogDebug("NoOp: Would publish KRPT trigger '{TriggerName}' with severity '{Severity}'",
            trigger.Name, trigger.Severity);
        return Task.CompletedTask;
    }
}
