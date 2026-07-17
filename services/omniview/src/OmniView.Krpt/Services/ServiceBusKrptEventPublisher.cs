using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// Azure Service Bus implementation of IKrptEventPublisher.
/// Publishes KRPT triggers to a configured Service Bus queue or topic.
/// </summary>
public sealed class ServiceBusKrptEventPublisher : IKrptEventPublisher, IAsyncDisposable
{
    private readonly ILogger<ServiceBusKrptEventPublisher>? _logger;
    private readonly string _connectionString;
    private readonly string _entityName;
    private readonly string _mode;
    private readonly ServiceBusClient _client;
    private readonly ServiceBusSender _sender;

    /// <summary>
    /// Creates a new ServiceBusKrptEventPublisher.
    /// </summary>
    /// <param name="configuration">Configuration to read Service Bus settings from.</param>
    /// <param name="logger">Optional logger for diagnostics.</param>
    /// <exception cref="InvalidOperationException">Thrown if required configuration is missing.</exception>
    public ServiceBusKrptEventPublisher(
        IConfiguration configuration,
        ILogger<ServiceBusKrptEventPublisher>? logger = null)
    {
        _logger = logger;

        _connectionString = Environment.GetEnvironmentVariable("KRPT_SERVICEBUS_CONNECTION")
            ?? configuration.GetValue<string>("KRPT:ServiceBusConnection")
            ?? string.Empty;

        _entityName = Environment.GetEnvironmentVariable("KRPT_SERVICEBUS_ENTITY")
            ?? configuration.GetValue<string>("KRPT:ServiceBusEntity")
            ?? "krpt-omniview-visibility";

        _mode = Environment.GetEnvironmentVariable("KRPT_SERVICEBUS_MODE")
            ?? configuration.GetValue<string>("KRPT:ServiceBusMode")
            ?? "queue";

        if (string.IsNullOrWhiteSpace(_connectionString))
        {
            _logger?.LogWarning("KRPT_SERVICEBUS_CONNECTION is not configured. ServiceBusKrptEventPublisher will not send messages.");
            _client = null!;
            _sender = null!;
            return;
        }

        _client = new ServiceBusClient(_connectionString);
        _sender = _client.CreateSender(_entityName);

        _logger?.LogInformation(
            "ServiceBusKrptEventPublisher initialized for {Mode} '{EntityName}'",
            _mode, _entityName);
    }

    /// <summary>
    /// Publishes a KRPT trigger to Azure Service Bus.
    /// If configuration is missing, logs a warning and returns without throwing.
    /// </summary>
    public async Task PublishAsync(KrptTrigger trigger, CancellationToken ct = default)
    {
        if (_sender is null)
        {
            _logger?.LogWarning(
                "Cannot publish KRPT trigger '{TriggerName}' - Service Bus not configured",
                trigger.Name);
            return;
        }

        try
        {
            var messageBody = JsonSerializer.Serialize(trigger, new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                WriteIndented = false
            });

            var message = new ServiceBusMessage(messageBody)
            {
                Subject = trigger.Name,
                ContentType = "application/json",
                MessageId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                ApplicationProperties =
                {
                    ["severity"] = trigger.Severity,
                    ["sourceSystem"] = trigger.SourceSystem,
                    ["raisedAtUtc"] = trigger.RaisedAtUtc.ToString("O")
                }
            };

            await _sender.SendMessageAsync(message, ct);

            _logger?.LogInformation(
                "Published KRPT trigger '{TriggerName}' with severity '{Severity}' to {Mode} '{EntityName}'",
                trigger.Name, trigger.Severity, _mode, _entityName);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex,
                "Failed to publish KRPT trigger '{TriggerName}' to Service Bus. Error: {ErrorMessage}",
                trigger.Name, ex.Message);
        }
    }

    /// <summary>
    /// Disposes the Service Bus client and sender.
    /// </summary>
    public async ValueTask DisposeAsync()
    {
        if (_sender is not null)
        {
            await _sender.DisposeAsync();
        }

        if (_client is not null)
        {
            await _client.DisposeAsync();
        }
    }
}
