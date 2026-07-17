using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Options;
using System.Security.Cryptography;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Service Bus message publishing escalation channel implementation.
/// Publishes EscalationRaised messages to the "korenet" namespace.
/// </summary>
public class ServiceBusEscalationService : IServiceBusEscalationService, IAsyncDisposable
{
    private readonly ServiceBusEscalationOptions _options;
    private readonly ILogger<ServiceBusEscalationService> _logger;
    private ServiceBusClient? _client;
    private ServiceBusSender? _sender;

    public string ChannelName => "ServiceBus";
    public bool IsConfigured => !string.IsNullOrEmpty(_options.ConnectionString);

    public ServiceBusEscalationService(
        IOptions<ServiceBusEscalationOptions> options,
        ILogger<ServiceBusEscalationService> logger)
    {
        _options = options.Value;
        _logger = logger;

        if (IsConfigured)
        {
            _client = new ServiceBusClient(_options.ConnectionString);
            _sender = _client.CreateSender(_options.TopicName ?? "visibility-escalations");
        }
    }

    public async Task<ChannelResult> SendEscalationAsync(EscalationPayload payload)
    {
        var stopwatch = System.Diagnostics.Stopwatch.StartNew();
        var result = new ChannelResult { Channel = ChannelName };

        try
        {
            if (!IsConfigured || _sender == null)
            {
                _logger.LogWarning("ServiceBus escalation not configured, skipping");
                result.Success = false;
                result.Error = "ServiceBus not configured";
                return result;
            }

            var message = BuildServiceBusMessage(payload);
            await _sender.SendMessageAsync(message);

            result.Success = true;
            result.ReferenceId = message.MessageId;

            _logger.LogInformation("ServiceBus escalation sent for KoreId {KoreId}, level {Level}, messageId: {MessageId}",
                payload.KoreId, payload.EscalationLevel, message.MessageId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error sending ServiceBus escalation for KoreId {KoreId}", payload.KoreId);
            result.Success = false;
            result.Error = ex.Message;
        }
        finally
        {
            stopwatch.Stop();
            result.DurationMs = (int)stopwatch.ElapsedMilliseconds;
        }

        return result;
    }

    private ServiceBusMessage BuildServiceBusMessage(EscalationPayload payload)
    {
        var escalationEvent = new EscalationRaisedEvent
        {
            EventType = "EscalationRaised",
            EventId = Guid.NewGuid(),
            Timestamp = payload.EscalationTimestamp,
            KoreId = payload.KoreId,
            TransferId = payload.TransferId,
            EscalationLevel = payload.EscalationLevel,
            EscalationId = payload.EscalationId,
            Rail = payload.Rail,
            Bank = payload.Bank,
            BeneficiaryName = payload.BeneficiaryName,
            BeneficiaryAccount = payload.BeneficiaryAccount,
            Amount = payload.Amount,
            Currency = payload.Currency,
            ValueDate = payload.ValueDate,
            Uetr = payload.Uetr,
            EftConfirmationId = payload.EftConfirmationId,
            CreditConfirmationId = payload.CreditConfirmationId,
            FirstCreditConfirmedAt = payload.FirstCreditConfirmedAt,
            TimeSinceCreditConfirmedMinutes = (int)payload.TimeSinceCreditConfirmed.TotalMinutes,
            Reason = "BeneficiaryVisibilityNotConfirmed"
        };

        var messageBody = JsonSerializer.Serialize(escalationEvent);
        var message = new ServiceBusMessage(messageBody)
        {
            MessageId = $"ESC-{payload.EscalationId}",
            Subject = $"EscalationRaised.Level{payload.EscalationLevel}",
            ContentType = "application/json",
            CorrelationId = payload.KoreId.ToString()
        };

        message.ApplicationProperties["EventType"] = "EscalationRaised";
        message.ApplicationProperties["EscalationLevel"] = payload.EscalationLevel;
        message.ApplicationProperties["Rail"] = payload.Rail;
        message.ApplicationProperties["Bank"] = payload.Bank;
        message.ApplicationProperties["Currency"] = payload.Currency;

        return message;
    }

    public async ValueTask DisposeAsync()
    {
        if (_sender != null)
        {
            await _sender.DisposeAsync();
        }
        if (_client != null)
        {
            await _client.DisposeAsync();
        }
    }
}

/// <summary>
/// EscalationRaised event for Service Bus.
/// </summary>
public class EscalationRaisedEvent
{
    public string EventType { get; set; } = "EscalationRaised";
    public Guid EventId { get; set; }
    public DateTime Timestamp { get; set; }
    public Guid KoreId { get; set; }
    public string? TransferId { get; set; }
    public int EscalationLevel { get; set; }
    public string EscalationId { get; set; } = string.Empty;
    public string Rail { get; set; } = string.Empty;
    public string Bank { get; set; } = string.Empty;
    public string? BeneficiaryName { get; set; }
    public string? BeneficiaryAccount { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateOnly ValueDate { get; set; }
    public string? Uetr { get; set; }
    public string? EftConfirmationId { get; set; }
    public string? CreditConfirmationId { get; set; }
    public DateTime FirstCreditConfirmedAt { get; set; }
    public int TimeSinceCreditConfirmedMinutes { get; set; }
    public string Reason { get; set; } = string.Empty;
}

/// <summary>
/// Configuration options for ServiceBus escalation.
/// </summary>
public class ServiceBusEscalationOptions
{
    /// <summary>
    /// Azure Service Bus connection string.
    /// </summary>
    public string? ConnectionString { get; set; }

    /// <summary>
    /// Topic name for escalation messages.
    /// </summary>
    public string? TopicName { get; set; } = "visibility-escalations";
}
