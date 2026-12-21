using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.SAPaymentVisibility.Module.Configuration;
using KoreNet.SAPaymentVisibility.Module.Models;
using KoreNet.SAPaymentVisibility.Module.Telemetry;

namespace KoreNet.SAPaymentVisibility.Module.Services;

public interface ISAVisibilityEventPublisher
{
    Task PublishStateChangeAsync(SAPaymentVisibilityEntry entry, SAPaymentState fromState, SAPaymentState toState, string trigger, CancellationToken ct = default);
    Task PublishAlertAsync(string koreId, string alertType, string message, string severity, CancellationToken ct = default);
}

public sealed class SAVisibilityEventPublisher : ISAVisibilityEventPublisher, IAsyncDisposable
{
    private readonly ServiceBusSender? _sender;
    private readonly ServiceBusClient? _client;
    private readonly SAVisibilityTelemetry _telemetry;
    private readonly ILogger<SAVisibilityEventPublisher> _logger;

    public SAVisibilityEventPublisher(
        IOptions<SAPaymentVisibilityConfig> config,
        SAVisibilityTelemetry telemetry,
        ILogger<SAVisibilityEventPublisher> logger)
    {
        _telemetry = telemetry;
        _logger = logger;

        var connectionString = config.Value.ServiceBusConnectionString;
        if (!string.IsNullOrEmpty(connectionString))
        {
            _client = new ServiceBusClient(connectionString);
            _sender = _client.CreateSender(config.Value.ServiceBusTopicName);
        }
    }

    public async Task PublishStateChangeAsync(
        SAPaymentVisibilityEntry entry,
        SAPaymentState fromState,
        SAPaymentState toState,
        string trigger,
        CancellationToken ct = default)
    {
        var eventPayload = new
        {
            event_type = "SA_PAYMENT_STATE_CHANGE",
            kore_id = entry.KoreId,
            uetr = entry.Uetr,
            correlation_id = entry.CorrelationId,
            from_state = fromState.ToString(),
            to_state = toState.ToString(),
            trigger,
            rail = entry.Rail.ToString(),
            amount = entry.Amount,
            currency = entry.Currency,
            beneficiary_bank_swift = entry.BeneficiaryBankSwift,
            beneficiary_account = entry.BeneficiaryAccount,
            value_date = entry.ValueDate.ToString("yyyy-MM-dd"),
            timestamp = DateTime.UtcNow
        };

        await PublishMessageAsync(eventPayload, "SA_PAYMENT_STATE_CHANGE", entry.KoreId, ct);
        _telemetry.RecordEventPublished("STATE_CHANGE");
    }

    public async Task PublishAlertAsync(
        string koreId,
        string alertType,
        string message,
        string severity,
        CancellationToken ct = default)
    {
        var eventPayload = new
        {
            event_type = "SA_PAYMENT_ALERT",
            kore_id = koreId,
            alert_type = alertType,
            message,
            severity,
            timestamp = DateTime.UtcNow
        };

        await PublishMessageAsync(eventPayload, "SA_PAYMENT_ALERT", koreId, ct);
        _telemetry.RecordEventPublished("ALERT");
    }

    private async Task PublishMessageAsync(object payload, string messageType, string koreId, CancellationToken ct)
    {
        if (_sender == null)
        {
            _logger.LogDebug("Service Bus not configured, skipping event publish for {MessageType}", messageType);
            return;
        }

        var json = JsonSerializer.Serialize(payload);
        var message = new ServiceBusMessage(json)
        {
            ContentType = "application/json",
            Subject = messageType,
            CorrelationId = koreId,
            MessageId = $"{koreId}-{messageType}-{DateTime.UtcNow.Ticks}"
        };

        message.ApplicationProperties["event_type"] = messageType;
        message.ApplicationProperties["kore_id"] = koreId;
        message.ApplicationProperties["source"] = "sa-payment-visibility";

        EventEnvelopeStamping.Apply(message, payload, "service:sa-payment-visibility-module"); // PUB-05
        try
        {
            await _sender.SendMessageAsync(message, ct);
            _logger.LogDebug("Published {MessageType} event for KoreId {KoreId}", messageType, koreId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to publish {MessageType} event for KoreId {KoreId}", messageType, koreId);
            _telemetry.RecordEventPublishFailure(messageType);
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
