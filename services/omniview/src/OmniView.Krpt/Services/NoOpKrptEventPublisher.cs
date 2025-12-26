using System;
using System.Text;
using System.Text.Json;
using Azure.Identity;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Logging;
using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// Production Azure Service Bus implementation of IKrptEventPublisher.
/// Publishes KRPT events to Azure Service Bus for distributed processing.
/// </summary>
public sealed class ServiceBusKrptEventPublisher : IKrptEventPublisher, IAsyncDisposable
{
    private readonly ILogger<ServiceBusKrptEventPublisher>? _logger;
    private readonly ServiceBusClient? _client;
    private readonly ServiceBusSender? _sender;
    private readonly bool _isConfigured;

    // Azure Service Bus configuration
    private const string ServiceBusNamespace = "korenet-servicebus.servicebus.windows.net";
    private const string QueueName = "krpt-events";

    public ServiceBusKrptEventPublisher(ILogger<ServiceBusKrptEventPublisher>? logger = null)
    {
        _logger = logger;

        try
        {
            // Try connection string first (from environment)
            var connectionString = Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");

            if (!string.IsNullOrEmpty(connectionString))
            {
                _client = new ServiceBusClient(connectionString);
                _logger?.LogInformation("ServiceBusKrptEventPublisher initialized with connection string");
            }
            else
            {
                // Fall back to managed identity
                _client = new ServiceBusClient(ServiceBusNamespace, new DefaultAzureCredential());
                _logger?.LogInformation("ServiceBusKrptEventPublisher initialized with managed identity for {Namespace}", ServiceBusNamespace);
            }

            _sender = _client.CreateSender(QueueName);
            _isConfigured = true;
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Failed to initialize Service Bus client for KRPT events - publisher will be unavailable");
            _isConfigured = false;
        }
    }

    /// <summary>
    /// Publishes a KRPT trigger to Azure Service Bus.
    /// </summary>
    public async Task PublishAsync(KrptTrigger trigger, CancellationToken ct = default)
    {
        if (!_isConfigured || _sender == null)
        {
            _logger?.LogWarning("Service Bus is not configured - KRPT event not published for trigger {TriggerName}", trigger.Name);
            return;
        }

        try
        {
            var json = JsonSerializer.Serialize(trigger, new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase
            });

            var message = new ServiceBusMessage(Encoding.UTF8.GetBytes(json))
            {
                MessageId = $"{trigger.Name}-{trigger.RaisedAtUtc:yyyyMMddHHmmss}-{Guid.NewGuid():N}",
                Subject = trigger.Name,
                ContentType = "application/json",
                ApplicationProperties =
                {
                    ["severity"] = trigger.Severity,
                    ["sourceSystem"] = trigger.SourceSystem,
                    ["raisedAtUtc"] = trigger.RaisedAtUtc.ToString("O")
                }
            };

            await _sender.SendMessageAsync(message, ct);
            _logger?.LogInformation("Published KRPT event {TriggerName} with severity {Severity} to Service Bus", 
                trigger.Name, trigger.Severity);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to publish KRPT event {TriggerName} to Service Bus", trigger.Name);
            throw;
        }
    }

    public async ValueTask DisposeAsync()
    {
        if (_sender != null)
            await _sender.DisposeAsync();
        if (_client != null)
            await _client.DisposeAsync();
    }
}
