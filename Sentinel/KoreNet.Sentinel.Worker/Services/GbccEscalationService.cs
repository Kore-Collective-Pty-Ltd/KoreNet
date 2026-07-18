using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Options;
using System.Security.Cryptography;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// GBCC (Global Bank Compliance & Control) escalation channel.
/// Publishes escalation events to a dedicated Service Bus topic consumed by
/// the GBCC Per-Bank Automation Service for automated compliance decisions.
/// 
/// GBCC uses the bank code and escalation level to determine per-bank
/// automation actions: force-withdrawal prep, route downgrade, regulator
/// pack generation, etc., based on the bank's risk class and SLA profile.
/// 
/// Messages are partitioned by bank code so GBCC can process per-bank
/// escalation timelines independently.
/// </summary>
public class GbccEscalationService : IGbccEscalationService, IAsyncDisposable
{
    private readonly GbccEscalationOptions _options;
    private readonly ILogger<GbccEscalationService> _logger;
    private ServiceBusClient? _client;
    private ServiceBusSender? _sender;

    public string ChannelName => "GBCC";
    public bool IsConfigured => !string.IsNullOrEmpty(_options.ConnectionString);

    public GbccEscalationService(
        IOptions<GbccEscalationOptions> options,
        ILogger<GbccEscalationService> logger)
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
                _logger.LogWarning("GBCC escalation not configured, skipping");
                result.Success = false;
                result.Error = "GBCC ServiceBus not configured";
                return result;
            }

            if (string.IsNullOrEmpty(payload.Bank))
            {
                _logger.LogWarning("GBCC escalation skipped for KoreId {KoreId}: Bank code is empty", payload.KoreId);
                result.Success = false;
                result.Error = "Bank code is required for GBCC escalation (SessionId cannot be empty)";
                return result;
            }

            var message = BuildGbccMessage(payload);
            await _sender.SendMessageAsync(message);

            result.Success = true;
            result.ReferenceId = message.MessageId;

            _logger.LogInformation(
                "GBCC escalation sent for KoreId {KoreId}, bank {Bank}, level {Level}, automation: {AutomationAction}",
                payload.KoreId, payload.Bank, payload.EscalationLevel,
                GetAutomationAction(payload.Bank, payload.EscalationLevel));
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error sending GBCC escalation for KoreId {KoreId}, bank {Bank}",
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

    private ServiceBusMessage BuildGbccMessage(EscalationPayload payload)
    {
        var automationAction = GetAutomationAction(payload.Bank, payload.EscalationLevel);

        var gbccEvent = new GbccEscalationEvent
        {
            EventType = "GbccEscalationRaised",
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
            AutomationAction = automationAction,
            ComplianceCategory = GetComplianceCategory(payload.EscalationLevel),
            RequiresGbccDecision = payload.EscalationLevel >= 2,
            SlaBoundary = payload.EscalationLevel >= 3 ? "BREACHED" : "WARNING"
        };

        var messageBody = JsonSerializer.Serialize(gbccEvent);
        var message = new ServiceBusMessage(messageBody)
        {
            MessageId = $"GBCC-ESC-{payload.EscalationId}",
            Subject = $"GbccEscalation.{payload.Bank}.{automationAction}",
            ContentType = "application/json",
            CorrelationId = payload.KoreId.ToString(),
            SessionId = payload.Bank // Partition by bank for per-bank timeline processing
        };

        message.ApplicationProperties["EventType"] = "GbccEscalationRaised";
        message.ApplicationProperties["Bank"] = payload.Bank;
        message.ApplicationProperties["Rail"] = payload.Rail;
        message.ApplicationProperties["EscalationLevel"] = payload.EscalationLevel;
        message.ApplicationProperties["AutomationAction"] = automationAction;
        message.ApplicationProperties["ComplianceCategory"] = gbccEvent.ComplianceCategory;
        message.ApplicationProperties["Currency"] = payload.Currency;

        return message;
    }

    /// <summary>
    /// Determines GBCC automation action based on bank and escalation level.
    /// Maps to GBCC Per-Bank Automation Service AutomationActionType enum.
    /// </summary>
    private static string GetAutomationAction(string bank, int level)
    {
        // High-risk banks (FNB, CAPITEC) get aggressive automation
        var isHighRisk = bank.Equals("FNB", StringComparison.OrdinalIgnoreCase) ||
                         bank.Equals("CAPITEC", StringComparison.OrdinalIgnoreCase);

        return (level, isHighRisk) switch
        {
            (1, false) => "OPS_MONITOR",
            (1, true) => "SENTINEL_MONITOR",
            (2, false) => "TREASURY_RECONCILIATION",
            (2, true) => "FORCE_WITHDRAWAL_PREP",
            (3, false) => "COMPLIANCE_ESCALATION",
            (3, true) => "EXECUTE_WITHDRAWAL_LIVE",
            (4, _) => "GENERATE_REGULATOR_PACK",
            _ => "OPS_MONITOR"
        };
    }

    private static string GetComplianceCategory(int level) => level switch
    {
        1 => "MONITORING",
        2 => "SLA_WARNING",
        3 => "SLA_BREACH",
        4 => "REGULATORY_THRESHOLD",
        _ => "MONITORING"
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
/// GBCC escalation event published to Service Bus.
/// </summary>
public class GbccEscalationEvent
{
    public string EventType { get; set; } = "GbccEscalationRaised";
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
    public string AutomationAction { get; set; } = string.Empty;
    public string ComplianceCategory { get; set; } = string.Empty;
    public bool RequiresGbccDecision { get; set; }
    public string SlaBoundary { get; set; } = string.Empty;
}

/// <summary>
/// Configuration for GBCC escalation via Service Bus.
/// </summary>
public class GbccEscalationOptions
{
    /// <summary>
    /// Azure Service Bus connection string.
    /// </summary>
    public string? ConnectionString { get; set; }

    /// <summary>
    /// Topic name for GBCC escalation messages.
    /// GBCC Per-Bank Automation subscribes to this for automated compliance decisions.
    /// </summary>
    public string TopicName { get; set; } = "gbcc-sentinel-escalations";
}
