using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OmniView.Core.Services;
using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// Configuration options for KRPT Service Bus integration.
/// </summary>
public class KrptServiceBusOptions
{
    /// <summary>
    /// Azure Service Bus connection string. Read from KRPT_SERVICEBUS_CONNECTION env var.
    /// </summary>
    public string? ConnectionString { get; set; }

    /// <summary>
    /// Azure Service Bus topic name for KRPT visibility repair messages.
    /// Read from KRPT_SERVICEBUS_TOPIC env var. Defaults to "krpt-visibility-repair".
    /// </summary>
    public string TopicName { get; set; } = "krpt-visibility-repair";

    /// <summary>
    /// Whether Service Bus publishing is enabled. Disabled by default until connection string is configured.
    /// </summary>
    public bool Enabled => !string.IsNullOrWhiteSpace(ConnectionString);
}

public sealed class KrptPublisher : IKrptPublisher
{
    private readonly IVisibilityService _visibilityService;
    private readonly IVisibilityRepairEngine _repairEngine;
    private readonly KrptServiceBusOptions _serviceBusOptions;
    private readonly IKrptSentinelForwarder _sentinelForwarder;
    private readonly ILogger<KrptPublisher>? _logger;

    public KrptPublisher(
        IVisibilityService visibilityService,
        IVisibilityRepairEngine repairEngine,
        IKrptSentinelForwarder? sentinelForwarder = null,
        IConfiguration? configuration = null,
        ILogger<KrptPublisher>? logger = null)
    {
        _visibilityService = visibilityService;
        _repairEngine = repairEngine;
        _sentinelForwarder = sentinelForwarder ?? new NullKrptSentinelForwarder();
        _logger = logger;

        // Load Service Bus options from environment variables
        _serviceBusOptions = new KrptServiceBusOptions
        {
            ConnectionString = Environment.GetEnvironmentVariable("KRPT_SERVICEBUS_CONNECTION")
                ?? configuration?.GetValue<string>("KRPT:ServiceBusConnection"),
            TopicName = Environment.GetEnvironmentVariable("KRPT_SERVICEBUS_TOPIC")
                ?? configuration?.GetValue<string>("KRPT:ServiceBusTopic")
                ?? "krpt-visibility-repair"
        };

        if (_serviceBusOptions.Enabled)
        {
            _logger?.LogInformation("KRPT Service Bus integration enabled for topic: {TopicName}", _serviceBusOptions.TopicName);
        }
        else
        {
            _logger?.LogInformation("KRPT Service Bus integration disabled (no connection string configured)");
        }
    }

    public async Task<IReadOnlyList<KrptTrigger>> RaiseVisibilityRepairAsync(CancellationToken ct = default)
    {
        var gaps = await _visibilityService.FindGapsAsync(ct);
        var plan = await _repairEngine.BuildRepairPlanAsync(ct);

        var payload = JsonSerializer.Serialize(new
        {
            gaps,
            repairPlan = plan
        });

        var severity = gaps.Count == 0 ? "info" :
            plan.Any(a => a.Severity == "critical") ? "critical" :
            plan.Any(a => a.Severity == "warn") ? "warn" : "info";

        var trigger = new KrptTrigger
        {
            Name = "krpt.visibility.repair.v2",
            Severity = severity,
            PayloadJson = payload
        };

        // Publish to Service Bus if enabled
        if (_serviceBusOptions.Enabled)
        {
            await PublishToServiceBusAsync(trigger, ct);
        }

        // Forward to Sentinel if configured
        await _sentinelForwarder.ForwardAsync(trigger, ct);

        return new List<KrptTrigger> { trigger }.AsReadOnly();
    }

    /// <summary>
    /// Publishes a KRPT trigger to Azure Service Bus.
    /// This is a stub implementation - actual Service Bus client integration
    /// should be added when Azure.Messaging.ServiceBus package is included.
    /// </summary>
    private Task PublishToServiceBusAsync(KrptTrigger trigger, CancellationToken ct)
    {
        // STUB: Azure Service Bus integration
        // To enable, add Azure.Messaging.ServiceBus NuGet package and implement:
        //
        // await using var client = new ServiceBusClient(_serviceBusOptions.ConnectionString);
        // await using var sender = client.CreateSender(_serviceBusOptions.TopicName);
        // var message = new ServiceBusMessage(trigger.PayloadJson)
        // {
        //     Subject = trigger.Name,
        //     ApplicationProperties = { ["severity"] = trigger.Severity }
        // };
        // await sender.SendMessageAsync(message, ct);

        _logger?.LogInformation(
            "KRPT trigger {TriggerName} with severity {Severity} would be published to topic {TopicName}",
            trigger.Name, trigger.Severity, _serviceBusOptions.TopicName);

        return Task.CompletedTask;
    }
}
