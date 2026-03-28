using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using KoreNet.Activation.Events;
using Common.Fabric.Audit;
using Common.Fabric.Security;

namespace KoreNet.Activation.Services;

/// <summary>
/// PRODUCTION ENFORCEMENT: Event publisher for activation events.
/// Azure Service Bus is the sole event transport on KoreNet.
/// No RabbitMQ (not deployed in-cluster). No Redis pub/sub for eventing (Azure-managed Redis is cache-only).
/// 
/// Version: 7777.7.7 - Bank-Grade Event Publishing
/// </summary>
public class ActivationEventPublisher : IActivationEventPublisher, IDisposable
{
    private readonly ILogger<ActivationEventPublisher> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ILickSigner _lickSigner;
    private readonly IConfiguration _configuration;

    private readonly string _serviceBusConnectionString;
    private readonly string _serviceBusTopicName = "korenet-activation-events";

    private ServiceBusClient? _serviceBusClient;
    private ServiceBusSender? _serviceBusSender;

    private bool _serviceBusAvailable;

    public ActivationEventPublisher(
        ILogger<ActivationEventPublisher> logger,
        IAuditTrail auditTrail,
        ILickSigner lickSigner,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _lickSigner = lickSigner;
        _configuration = configuration;

        // PRODUCTION ENFORCEMENT: Azure Service Bus is the sole event transport
        _serviceBusConnectionString = configuration["ServiceBus:ConnectionString"] 
            ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING") 
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: ServiceBus connection string must be configured for ActivationEventPublisher.");

        InitializeServiceBus();

        _logger.LogInformation(
            "ActivationEventPublisher initialized - ServiceBus: {ServiceBus} (sole event transport)",
            _serviceBusAvailable);
    }

    private void InitializeServiceBus()
    {
        try
        {
            if (!string.IsNullOrEmpty(_serviceBusConnectionString))
            {
                _serviceBusClient = new ServiceBusClient(_serviceBusConnectionString);
                _serviceBusSender = _serviceBusClient.CreateSender(_serviceBusTopicName);
                _serviceBusAvailable = true;
                _logger.LogInformation("Azure Service Bus connection established for activation events");
            }
            else
            {
                _serviceBusAvailable = false;
                _logger.LogWarning("Azure Service Bus connection string not configured");
            }
        }
        catch (Exception ex)
        {
            _serviceBusAvailable = false;
            _logger.LogWarning(ex, "Azure Service Bus connection failed");
        }
    }

    public async Task<EventPublishResult> PublishAsync<T>(T eventData, CancellationToken ct = default) where T : ActivationEventBase
    {
        var result = new EventPublishResult
        {
            EventId = eventData.EventId,
            PublishedAtUtc = DateTime.UtcNow
        };

        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var payload = JsonSerializer.Serialize(eventData);
        eventData.LickSignature = _lickSigner.Sign(payload, timestamp);

        await _auditTrail.LogAsync("Activation.EventPublish.Attempt", new
        {
            eventData.EventId,
            eventData.EventType,
            eventData.EpochId,
            timestamp
        });

        if (_serviceBusAvailable && await TryPublishToServiceBusAsync(eventData, payload, ct))
        {
            result.Success = true;
            result.SuccessfulChannel = "AzureServiceBus";
            result.Channel = "AzureServiceBus";
            await LogSuccessfulPublish(eventData, "AzureServiceBus");
            return result;
        }

        result.FailedChannels.Add("AzureServiceBus");
        result.Success = false;
        result.ErrorMessage = "Azure Service Bus event publishing failed";

        await _auditTrail.LogAsync("Activation.EventPublish.Failed", new
        {
            eventData.EventId,
            eventData.EventType,
            failedChannels = result.FailedChannels
        });

        _logger.LogError("Failed to publish activation event {EventId} to Azure Service Bus", eventData.EventId);
        return result;
    }

    private async Task<bool> TryPublishToServiceBusAsync<T>(T eventData, string payload, CancellationToken ct) where T : ActivationEventBase
    {
        try
        {
            if (_serviceBusSender == null)
            {
                InitializeServiceBus();
                if (!_serviceBusAvailable) return false;
            }

            var message = new ServiceBusMessage(payload)
            {
                MessageId = eventData.EventId,
                Subject = eventData.EventType,
                ContentType = "application/json",
                CorrelationId = eventData.CorrelationId ?? string.Empty,
                ApplicationProperties =
                {
                    ["EventType"] = eventData.EventType,
                    ["Source"] = eventData.Source,
                    ["Version"] = eventData.Version,
                    ["EmittedAtUtc"] = eventData.EmittedAtUtc.ToString("O")
                }
            };

            await _serviceBusSender!.SendMessageAsync(message, ct);

            _logger.LogDebug("Published activation event {EventId} to Azure Service Bus topic {Topic}",
                eventData.EventId, _serviceBusTopicName);

            return true;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to publish activation event {EventId} to Azure Service Bus", eventData.EventId);
            // Null the sender so InitializeServiceBus() is called on next attempt,
            // allowing recovery from transient errors. Do NOT set _serviceBusAvailable = false
            // as that permanently disables publishing with no recovery path.
            _serviceBusSender = null;
            return false;
        }
    }

    private async Task LogSuccessfulPublish<T>(T eventData, string channel) where T : ActivationEventBase
    {
        await _auditTrail.LogAsync("Activation.EventPublish.Success", new
        {
            eventData.EventId,
            eventData.EventType,
            channel,
            timestamp = DateTime.UtcNow
        });
    }

    public async Task<EventPublishResult> PublishActivationStartedAsync(ActivationStartedEvent eventData, CancellationToken ct = default)
    {
        return await PublishAsync(eventData, ct);
    }

    public async Task<EventPublishResult> PublishActivationCompletedAsync(ActivationCompletedEvent eventData, CancellationToken ct = default)
    {
        return await PublishAsync(eventData, ct);
    }

    public async Task<EventPublishResult> PublishActivationStateChangedAsync(ActivationStateChangedEvent eventData, CancellationToken ct = default)
    {
        return await PublishAsync(eventData, ct);
    }

    public async Task<EventPublishResult> PublishActivationFailedAsync(ActivationFailedEvent eventData, CancellationToken ct = default)
    {
        return await PublishAsync(eventData, ct);
    }

    public void Dispose()
    {
        _serviceBusSender?.DisposeAsync().AsTask().GetAwaiter().GetResult();
        _serviceBusClient?.DisposeAsync().AsTask().GetAwaiter().GetResult();
    }
}
