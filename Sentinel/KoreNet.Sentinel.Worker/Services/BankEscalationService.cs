using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Options;
using System.Security.Cryptography;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Bank-specific escalation channel.
/// Publishes structured escalation messages to a dedicated Service Bus topic,
/// partitioned by bank code/SWIFT BIC so downstream bank adapters and ops
/// dashboards can subscribe per-bank.
/// </summary>
public class BankEscalationService : IBankEscalationService, IAsyncDisposable
{
    private readonly BankEscalationOptions _options;
    private readonly ILogger<BankEscalationService> _logger;
    private ServiceBusClient? _client;
    private ServiceBusSender? _sender;

    public string ChannelName => "Bank";
    public bool IsConfigured => !string.IsNullOrEmpty(_options.ConnectionString);

    public BankEscalationService(
        IOptions<BankEscalationOptions> options,
        ILogger<BankEscalationService> logger)
    {
        _options = options.Value;
        _logger = logger;

        if (IsConfigured)
        {
            _client = new ServiceBusClient(_options.ConnectionString);
            _sender = _client.CreateSender(_options.TopicName);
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
                _logger.LogWarning("Bank escalation not configured, skipping");
                result.Success = false;
                result.Error = "Bank ServiceBus not configured";
                return result;
            }

            if (string.IsNullOrEmpty(payload.Bank))
            {
                _logger.LogWarning("Bank escalation skipped for KoreId {KoreId}: Bank code is empty", payload.KoreId);
                result.Success = false;
                result.Error = "Bank code is required for bank escalation (SessionId cannot be empty)";
                return result;
            }

            var message = BuildBankMessage(payload);
            await _sender.SendMessageAsync(message);

            result.Success = true;
            result.ReferenceId = message.MessageId;

            _logger.LogInformation(
                "Bank escalation sent for KoreId {KoreId}, bank {Bank}, level {Level}, messageId: {MessageId}",
                payload.KoreId, payload.Bank, payload.EscalationLevel, message.MessageId);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error sending bank escalation for KoreId {KoreId}, bank {Bank}",
                payload.KoreId, payload.Bank);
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

    private ServiceBusMessage BuildBankMessage(EscalationPayload payload)
    {
        var bankEvent = new BankEscalationEvent
        {
            EventType = "BankEscalationRaised",
            EventId = new Guid(RandomNumberGenerator.GetBytes(16)),
            Timestamp = payload.EscalationTimestamp,
            KoreId = payload.KoreId,
            TransferId = payload.TransferId,
            EscalationLevel = payload.EscalationLevel,
            EscalationId = payload.EscalationId,
            Bank = payload.Bank,
            Rail = payload.Rail,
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
            Reason = "BankVisibilityEscalation",
            RequiredAction = GetBankAction(payload.EscalationLevel),
            Severity = GetBankSeverity(payload.EscalationLevel)
        };

        var messageBody = JsonSerializer.Serialize(bankEvent);
        var message = new ServiceBusMessage(messageBody)
        {
            MessageId = $"BANK-ESC-{payload.EscalationId}",
            Subject = $"BankEscalation.{payload.Bank}.Level{payload.EscalationLevel}",
            ContentType = "application/json",
            CorrelationId = payload.KoreId.ToString(),
            SessionId = payload.Bank // Partition by bank for ordered processing
        };

        message.ApplicationProperties["EventType"] = "BankEscalationRaised";
        message.ApplicationProperties["Bank"] = payload.Bank;
        message.ApplicationProperties["Rail"] = payload.Rail;
        message.ApplicationProperties["EscalationLevel"] = payload.EscalationLevel;
        message.ApplicationProperties["Currency"] = payload.Currency;
        message.ApplicationProperties["Severity"] = bankEvent.Severity;

        return message;
    }

    private static string GetBankAction(int level) => level switch
    {
        1 => "MONITOR",
        2 => "INVESTIGATE",
        3 => "ESCALATE_TO_BANK_LIAISON",
        4 => "FORCE_WITHDRAWAL_PREP",
        _ => "MONITOR"
    };

    private static string GetBankSeverity(int level) => level switch
    {
        1 => "LOW",
        2 => "MEDIUM",
        3 => "HIGH",
        4 => "CRITICAL",
        _ => "LOW"
    };

    public async ValueTask DisposeAsync()
    {
        if (_sender != null)
            await _sender.DisposeAsync();
        if (_client != null)
            await _client.DisposeAsync();
    }
}

/// <summary>
/// Bank escalation event published to Service Bus.
/// </summary>
public class BankEscalationEvent
{
    public string EventType { get; set; } = "BankEscalationRaised";
    public Guid EventId { get; set; }
    public DateTime Timestamp { get; set; }
    public Guid KoreId { get; set; }
    public string? TransferId { get; set; }
    public int EscalationLevel { get; set; }
    public string EscalationId { get; set; } = string.Empty;
    public string Bank { get; set; } = string.Empty;
    public string Rail { get; set; } = string.Empty;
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
    public string RequiredAction { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
}

/// <summary>
/// Configuration for bank-specific escalation via Service Bus.
/// </summary>
public class BankEscalationOptions
{
    /// <summary>
    /// Azure Service Bus connection string.
    /// </summary>
    public string? ConnectionString { get; set; }

    /// <summary>
    /// Topic name for bank escalation messages.
    /// Each bank subscribes via a filtered subscription on the Bank property.
    /// </summary>
    public string TopicName { get; set; } = "bank-escalations";
}
