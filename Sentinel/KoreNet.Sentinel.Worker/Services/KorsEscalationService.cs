using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Options;
using System.Security.Cryptography;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// KORS (KoreNet Orchestration & Readiness System) escalation channel.
/// Publishes escalation events to a dedicated Service Bus topic consumed by
/// the KORS Go-Live pipeline for ops visibility and corridor health monitoring.
/// 
/// Escalations at Tier 1-2 are informational (ops monitoring).
/// Escalations at Tier 3+ trigger corridor health re-evaluation and may
/// cause KORS to pause or block affected corridors.
/// </summary>
public class KorsEscalationService : IKorsEscalationService, IAsyncDisposable
{
    private readonly KorsEscalationOptions _options;
    private readonly ILogger<KorsEscalationService> _logger;
    private ServiceBusClient? _client;
    private ServiceBusSender? _sender;

    public string ChannelName => "KORS";
    public bool IsConfigured => !string.IsNullOrEmpty(_options.ConnectionString);

    public KorsEscalationService(
        IOptions<KorsEscalationOptions> options,
        ILogger<KorsEscalationService> logger)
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
                _logger.LogWarning("KORS escalation not configured, skipping");
                result.Success = false;
                result.Error = "KORS ServiceBus not configured";
                return result;
            }

            var message = BuildKorsMessage(payload);
            await _sender.SendMessageAsync(message);

            result.Success = true;
            result.ReferenceId = message.MessageId;

            _logger.LogInformation(
                "KORS escalation sent for KoreId {KoreId}, bank {Bank}, level {Level}, corridor impact: {CorridorImpact}",
                payload.KoreId, payload.Bank, payload.EscalationLevel,
                payload.EscalationLevel >= 3 ? "EVALUATE" : "MONITOR");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error sending KORS escalation for KoreId {KoreId}", payload.KoreId);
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

    private ServiceBusMessage BuildKorsMessage(EscalationPayload payload)
    {
        var corridorAction = GetCorridorAction(payload.EscalationLevel);

        var korsEvent = new KorsEscalationEvent
        {
            EventType = "SentinelEscalation",
            EventId = new Guid(RandomNumberGenerator.GetBytes(16)),
            Timestamp = payload.EscalationTimestamp,
            KoreId = payload.KoreId,
            TransferId = payload.TransferId,
            EscalationLevel = payload.EscalationLevel,
            EscalationId = payload.EscalationId,
            Bank = payload.Bank,
            Rail = payload.Rail,
            Amount = payload.Amount,
            Currency = payload.Currency,
            CorridorAction = corridorAction,
            OpsCategory = GetOpsCategory(payload.EscalationLevel),
            RequiresCorridorReview = payload.EscalationLevel >= 3,
            TimeSinceCreditConfirmedMinutes = (int)payload.TimeSinceCreditConfirmed.TotalMinutes,
            BeneficiaryName = payload.BeneficiaryName,
            Uetr = payload.Uetr,
            ValueDate = payload.ValueDate
        };

        var messageBody = JsonSerializer.Serialize(korsEvent);
        var message = new ServiceBusMessage(messageBody)
        {
            MessageId = $"KORS-ESC-{payload.EscalationId}",
            Subject = $"SentinelEscalation.{corridorAction}",
            ContentType = "application/json",
            CorrelationId = payload.KoreId.ToString()
        };

        message.ApplicationProperties["EventType"] = "SentinelEscalation";
        message.ApplicationProperties["Bank"] = payload.Bank;
        message.ApplicationProperties["Rail"] = payload.Rail;
        message.ApplicationProperties["EscalationLevel"] = payload.EscalationLevel;
        message.ApplicationProperties["CorridorAction"] = corridorAction;
        message.ApplicationProperties["OpsCategory"] = korsEvent.OpsCategory;

        return message;
    }

    private static string GetCorridorAction(int level) => level switch
    {
        1 => "MONITOR",
        2 => "OPS_REVIEW",
        3 => "CORRIDOR_EVALUATE",
        4 => "CORRIDOR_BLOCK_CANDIDATE",
        _ => "MONITOR"
    };

    private static string GetOpsCategory(int level) => level switch
    {
        1 => "OPS_INFO",
        2 => "OPS_WARNING",
        3 => "OPS_ESCALATION",
        4 => "OPS_CRITICAL",
        _ => "OPS_INFO"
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
/// KORS escalation event published to Service Bus.
/// </summary>
public class KorsEscalationEvent
{
    public string EventType { get; set; } = "SentinelEscalation";
    public Guid EventId { get; set; }
    public DateTime Timestamp { get; set; }
    public Guid KoreId { get; set; }
    public string? TransferId { get; set; }
    public int EscalationLevel { get; set; }
    public string EscalationId { get; set; } = string.Empty;
    public string Bank { get; set; } = string.Empty;
    public string Rail { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string CorridorAction { get; set; } = string.Empty;
    public string OpsCategory { get; set; } = string.Empty;
    public bool RequiresCorridorReview { get; set; }
    public int TimeSinceCreditConfirmedMinutes { get; set; }
    public string? BeneficiaryName { get; set; }
    public string? Uetr { get; set; }
    public DateOnly ValueDate { get; set; }
}

/// <summary>
/// Configuration for KORS escalation via Service Bus.
/// </summary>
public class KorsEscalationOptions
{
    /// <summary>
    /// Azure Service Bus connection string.
    /// </summary>
    public string? ConnectionString { get; set; }

    /// <summary>
    /// Topic name for KORS escalation messages.
    /// KORS Go-Live pipeline subscribes to this topic for ops visibility.
    /// </summary>
    public string TopicName { get; set; } = "kors-sentinel-escalations";
}
