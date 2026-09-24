using System.Text.Json;
using Microsoft.Extensions.Logging;
using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// Log-only implementation of IKrptEventPublisher.
/// Logs the KRPT trigger payload at INFO level without sending to any external system.
/// Useful for testing and validating JSON shape and frequency without hitting Service Bus.
/// 
/// Activated when KRPT_SERVICEBUS_CONNECTION is missing but KRPT_SERVICEBUS_ENTITY is set to "LOG_ONLY".
/// </summary>
public sealed class LogOnlyKrptEventPublisher : IKrptEventPublisher
{
    private readonly ILogger<LogOnlyKrptEventPublisher>? _logger;

    public LogOnlyKrptEventPublisher(ILogger<LogOnlyKrptEventPublisher>? logger = null)
    {
        _logger = logger;
        _logger?.LogInformation("LogOnlyKrptEventPublisher initialized - triggers will be logged but not sent to Service Bus");
    }

    /// <summary>
    /// Logs the KRPT trigger at INFO level.
    /// </summary>
    public Task PublishAsync(KrptTrigger trigger, CancellationToken ct = default)
    {
        var payload = JsonSerializer.Serialize(trigger, new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            WriteIndented = true
        });

        _logger?.LogInformation(
            "[LOG_ONLY] KRPT Trigger '{TriggerName}' with severity '{Severity}' raised at {RaisedAt}. Payload:\n{Payload}",
            trigger.Name,
            trigger.Severity,
            trigger.RaisedAtUtc,
            payload);

        return Task.CompletedTask;
    }
}
