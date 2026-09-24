using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using KoreNet.Common.Constants;
using KoreNet.Shared.Teams.DTOs;

namespace KorePaymentMirror.Module.Events;

/// <summary>
/// Default <see cref="IPaymentMirrorEventPublisher"/> implementation that fans out
/// every lifecycle event to the canonical payment-mirror topic plus the realtime,
/// Teams, and fleet topics. Uses the real Common.Fabric <see cref="IMessageBus"/>
/// (Azure Service Bus) — no in-process stubs.
///
/// Topic routing:
/// <list type="bullet">
///   <item><description><c>korenet-payment-mirror-events</c> — every event (audit/analytics)</description></item>
///   <item><description><c>korenet-realtime-broadcast</c> — every event (SignalR hub subscriber)</description></item>
///   <item><description><c>korenet-teams-events</c> — KoreNetEventDto envelope for Teams worker consumption</description></item>
///   <item><description><c>korenet-teams-notifications</c> — legacy raw event fan-out kept for backward compatibility</description></item>
///   <item><description><c>korenet-fleet-events</c> — every event (KORS / Sentinel / Hummingbird subscribers)</description></item>
/// </list>
/// </summary>
public sealed class PaymentMirrorEventPublisher : IPaymentMirrorEventPublisher
{
    public const string CanonicalTopic = "korenet-payment-mirror-events";
    public const string RealtimeBroadcastTopic = "korenet-realtime-broadcast";
    public const string TeamsEventsTopic = TeamsConstants.ServiceBusTopics.TeamsEvents;
    public const string TeamsNotificationsTopic = "korenet-teams-notifications";
    public const string FleetEventsTopic = "korenet-fleet-events";

    private static readonly string[] FanoutTopics =
    {
        CanonicalTopic,
        RealtimeBroadcastTopic,
        TeamsNotificationsTopic,
        FleetEventsTopic
    };

    private readonly IMessageBus _bus;
    private readonly IAuditTrail _audit;
    private readonly ILogger<PaymentMirrorEventPublisher> _logger;

    public PaymentMirrorEventPublisher(
        IMessageBus bus,
        IAuditTrail audit,
        ILogger<PaymentMirrorEventPublisher> logger)
    {
        _bus = bus;
        _audit = audit;
        _logger = logger;
    }

    public async Task PublishAsync(PaymentMirrorEvent evt, CancellationToken ct = default)
    {
        foreach (var topic in FanoutTopics)
        {
            try
            {
                // Dispatch on the concrete runtime type so subscribers can route on
                // PaymentMirrorMintedEvent etc., not just the abstract PaymentMirrorEvent base.
                await PublishConcreteAsync(topic, (dynamic)evt);
            }
            catch (Exception ex)
            {
                // Best-effort: never block on-chain authoritative state on bus failures.
                // Audit + log so subscribers/operators can detect publication gaps.
                _logger.LogError(ex,
                    "PaymentMirrorEventPublisher: failed to publish {EventType} to {Topic} for uetr={Uetr}",
                    evt.EventType, topic, evt.Uetr);
                try
                {
                    await _audit.LogAsync("KorePaymentMirror.EventPublishFailed", new
                    {
                        eventType = evt.EventType,
                        uetr = evt.Uetr,
                        topic,
                        error = ex.Message
                    });
                }
                catch (Exception auditEx)
                {
                    // Audit failure must NOT propagate — the never-block contract requires
                    // PublishAsync to swallow all infrastructure failures so on-chain authoritative
                    // state writes remain decoupled from messaging/audit availability.
                    _logger.LogError(auditEx,
                        "PaymentMirrorEventPublisher: audit trail also failed for {EventType} on {Topic} uetr={Uetr}",
                        evt.EventType, topic, evt.Uetr);
                }
            }
        }

        try
        {
            await _bus.PublishAsync(TeamsEventsTopic, BuildTeamsEvent(evt));
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "PaymentMirrorEventPublisher: failed to publish Teams event {EventType} to {Topic} for uetr={Uetr}",
                evt.EventType, TeamsEventsTopic, evt.Uetr);
            try
            {
                await _audit.LogAsync("KorePaymentMirror.EventPublishFailed", new
                {
                    eventType = evt.EventType,
                    uetr = evt.Uetr,
                    topic = TeamsEventsTopic,
                    error = ex.Message
                });
            }
            catch (Exception auditEx)
            {
                _logger.LogError(auditEx,
                    "PaymentMirrorEventPublisher: audit trail also failed for Teams event {EventType} on {Topic} uetr={Uetr}",
                    evt.EventType, TeamsEventsTopic, evt.Uetr);
            }
        }
    }

    private Task PublishConcreteAsync<T>(string topic, T evt) where T : PaymentMirrorEvent
        => _bus.PublishAsync(topic, evt);

    private static KoreNetEventDto BuildTeamsEvent(PaymentMirrorEvent evt)
    {
        var dto = new KoreNetEventDto
        {
            EventType = MapTeamsEventType(evt),
            Severity = MapSeverity(evt),
            CorrelationId = ParseGuidOrDefault(evt.CorrelationId),
            KoreId = TryParseGuid(GetCustomerKoreId(evt)),
            Uetr = TryParseGuid(evt.Uetr),
            Trn = evt.Uetr,
            Bank = "KOREPAYMENTMIRROR",
            Amount = GetAmount(evt),
            Currency = GetCurrency(evt),
            Timestamp = evt.OccurredAt,
            HumanSummary = BuildSummary(evt),
            NextAction = BuildNextAction(evt),
            CurrentMilestone = GetMilestone(evt),
            SourceSystem = "KorePaymentMirror.Module",
            BeneficiaryName = GetBeneficiaryName(evt),
            Tags = BuildTags(evt)
        };

        return dto;
    }

    private static string MapTeamsEventType(PaymentMirrorEvent evt) => evt switch
    {
        PaymentMirrorMintedEvent => TeamsConstants.EventTypes.PaymentMirrorMinted,
        PaymentMirrorMintAbortedEvent => TeamsConstants.EventTypes.PaymentMirrorMintAborted,
        PaymentMirrorSettledEvent => TeamsConstants.EventTypes.PaymentMirrorSettled,
        PaymentMirrorRedeemedEvent => TeamsConstants.EventTypes.PaymentMirrorRedeemed,
        PaymentMirrorProceedsCapturedEvent => TeamsConstants.EventTypes.PaymentMirrorProceedsCaptured,
        PaymentMirrorClosedEvent => TeamsConstants.EventTypes.PaymentMirrorClosed,
        PaymentMirrorPausedEvent => TeamsConstants.EventTypes.PaymentMirrorPaused,
        _ => evt.EventType
    };

    private static string MapSeverity(PaymentMirrorEvent evt) => evt switch
    {
        PaymentMirrorMintAbortedEvent => TeamsConstants.Severity.Critical,
        PaymentMirrorPausedEvent => TeamsConstants.Severity.Warn,
        _ => TeamsConstants.Severity.Info
    };

    private static decimal GetAmount(PaymentMirrorEvent evt) => evt switch
    {
        PaymentMirrorMintedEvent minted => minted.Amount,
        PaymentMirrorRedeemedEvent redeemed => redeemed.Amount,
        PaymentMirrorProceedsCapturedEvent proceeds => proceeds.TokenAmount,
        _ => 0m
    };

    private static string GetCurrency(PaymentMirrorEvent evt) => evt switch
    {
        PaymentMirrorMintedEvent minted => minted.Currency,
        PaymentMirrorProceedsCapturedEvent proceeds => proceeds.ProceedsAsset,
        _ => string.Empty
    };

    private static string? GetCustomerKoreId(PaymentMirrorEvent evt) => evt switch
    {
        PaymentMirrorMintedEvent minted => minted.CustomerKoreId,
        PaymentMirrorMintAbortedEvent aborted => aborted.CustomerKoreId,
        _ => null
    };

    private static string? GetBeneficiaryName(PaymentMirrorEvent evt) => evt switch
    {
        PaymentMirrorMintedEvent minted => minted.Recipient,
        PaymentMirrorRedeemedEvent redeemed => redeemed.DestinationBankAccount,
        _ => null
    };

    private static string? GetMilestone(PaymentMirrorEvent evt) => evt switch
    {
        PaymentMirrorMintedEvent => "MINTED",
        PaymentMirrorSettledEvent => "SETTLED",
        PaymentMirrorRedeemedEvent => "REDEEMED",
        PaymentMirrorProceedsCapturedEvent => "PROCEEDS_CAPTURED",
        PaymentMirrorClosedEvent => "CLOSED",
        PaymentMirrorPausedEvent => "PAUSED",
        PaymentMirrorMintAbortedEvent => "MINT_ABORTED",
        _ => null
    };

    private static string BuildSummary(PaymentMirrorEvent evt) => evt switch
    {
        PaymentMirrorMintedEvent minted => $"Payment mirror minted {minted.Amount} {minted.Currency} for UETR {minted.Uetr}.",
        PaymentMirrorMintAbortedEvent aborted => $"Payment mirror mint aborted for UETR {aborted.Uetr}: {aborted.Reason}.",
        PaymentMirrorSettledEvent settled => $"Payment mirror settled for UETR {settled.Uetr}.",
        PaymentMirrorRedeemedEvent redeemed => $"Payment mirror redeemed {redeemed.Amount} for UETR {redeemed.Uetr}.",
        PaymentMirrorProceedsCapturedEvent proceeds => $"Payment mirror captured {proceeds.UsdcAmount} {proceeds.ProceedsAsset} of proceeds for UETR {proceeds.Uetr}.",
        PaymentMirrorClosedEvent closed => $"Payment mirror closed for UETR {closed.Uetr}.",
        PaymentMirrorPausedEvent paused => $"Payment mirror paused for UETR {paused.Uetr}: {paused.Reason}.",
        _ => $"Payment mirror event {evt.EventType} for UETR {evt.Uetr}."
    };

    private static string BuildNextAction(PaymentMirrorEvent evt) => evt switch
    {
        PaymentMirrorMintAbortedEvent => "Review mint failure and decide whether to retry or escalate.",
        PaymentMirrorPausedEvent => "Review pause reason and confirm whether tranche can resume.",
        PaymentMirrorClosedEvent => "No further action required unless reconciliation is incomplete.",
        _ => "Monitor payment mirror lifecycle in Teams and respond if operator action is requested."
    };

    private static Dictionary<string, string> BuildTags(PaymentMirrorEvent evt)
    {
        var tags = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            ["domain"] = TeamsConstants.ChannelCategories.PaymentMirror,
            ["channel"] = TeamsConstants.ChannelCategories.PaymentMirror,
            ["uetr"] = evt.Uetr,
            ["eventType"] = evt.EventType
        };

        if (!string.IsNullOrWhiteSpace(evt.CorrelationId))
        {
            tags["correlationId"] = evt.CorrelationId!;
        }

        switch (evt)
        {
            case PaymentMirrorMintedEvent minted:
                tags["customerKoreId"] = minted.CustomerKoreId;
                tags["railName"] = minted.RailName;
                tags["railRef"] = minted.RailRef;
                break;
            case PaymentMirrorMintAbortedEvent aborted:
                tags["customerKoreId"] = aborted.CustomerKoreId;
                tags["reason"] = aborted.Reason;
                break;
            case PaymentMirrorPausedEvent paused:
                tags["reason"] = paused.Reason;
                break;
        }

        return tags;
    }

    private static Guid ParseGuidOrDefault(string? value)
        => Guid.TryParse(value, out var parsed) ? parsed : Guid.NewGuid();

    private static Guid? TryParseGuid(string? value)
        => Guid.TryParse(value, out var parsed) ? parsed : null;
}
