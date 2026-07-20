using System.Collections.Concurrent;
using Common.Fabric.Messaging;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreSwiftNet.Module.Services;

/// <summary>
/// SHADOW-MODE confirmation-escalation worker. On an interval it pulls payments whose
/// settlement ACK is outstanding, and for each one past an SLA tier it issues a
/// non-value-bearing SWIFT status-request nudge through the fail-closed gateway
/// (<see cref="ISwiftNetGatewayService.SendStatusRequestAsync"/>). Because live outbound
/// is gated (SWIFT_LIVE_OUTBOUND), the nudge resolves to NOT_SENT — the worker produces a
/// complete, audited "which payments lack an ACK and for how long" escalation stream
/// without ever transmitting on the network or moving money. When live outbound is later
/// armed by a sovereign authority, the same nudges flip to real transmission with no code
/// change.
/// </summary>
public sealed class SwiftConfirmationEscalationWorker : BackgroundService
{
    private readonly ILogger<SwiftConfirmationEscalationWorker> _logger;
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly SwiftConfirmationEscalationOptions _options;

    // Process-lifetime dedup so each (uetr, tier) escalates at most once per pod.
    // A durable dedup store is a follow-up once the canonical settlement store is decided.
    private readonly ConcurrentDictionary<string, byte> _escalated = new();

    public SwiftConfirmationEscalationWorker(
        ILogger<SwiftConfirmationEscalationWorker> logger,
        IServiceScopeFactory scopeFactory,
        IOptions<SwiftConfirmationEscalationOptions> options)
    {
        _logger = logger;
        _scopeFactory = scopeFactory;
        _options = options.Value;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!_options.Enabled)
        {
            _logger.LogInformation(
                "SWIFT confirmation-escalation worker disabled (SwiftConfirmationEscalation:Enabled=false). source=koreswiftnet");
            return;
        }

        // Tiers evaluated highest-age-first so the most severe breached tier wins.
        var tiers = _options.Tiers.OrderByDescending(t => t.AfterHours).ToList();
        _logger.LogInformation(
            "SWIFT confirmation-escalation worker started (SHADOW MODE). interval={IntervalSeconds}s maxPerCycle={Max} tiers={Tiers} source=koreswiftnet",
            _options.PollInterval.TotalSeconds, _options.MaxPerCycle,
            string.Join(",", tiers.Select(t => $"{t.Label}@{t.AfterHours}h")));

        using var timer = new PeriodicTimer(_options.PollInterval);
        do
        {
            try
            {
                await RunCycleAsync(tiers, stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                // Never let a cycle failure kill the worker; route to settlement errors.
                _logger.LogError(ex,
                    "{Severity} confirmation-escalation cycle failed errorTopic={ErrorTopic} source=koreswiftnet — worker continues",
                    "HIGH", "korenet-settlement-errors");
            }
        }
        while (await timer.WaitForNextTickAsync(stoppingToken));
    }

    private async Task RunCycleAsync(IReadOnlyList<EscalationTier> tiers, CancellationToken ct)
    {
        using var scope = _scopeFactory.CreateScope();
        var source = scope.ServiceProvider.GetRequiredService<IUnconfirmedConfirmationSource>();
        var gateway = scope.ServiceProvider.GetRequiredService<ISwiftNetGatewayService>();
        var bus = scope.ServiceProvider.GetService<IMessageBus>();

        var items = await source.GetUnconfirmedAsync(_options.MaxPerCycle, ct);
        if (items.Count == 0)
        {
            return;
        }

        var now = DateTime.UtcNow;
        var escalations = 0;
        foreach (var item in items)
        {
            ct.ThrowIfCancellationRequested();
            if (string.IsNullOrWhiteSpace(item.Uetr))
            {
                continue;
            }

            var ageHours = (now - item.CreatedAtUtc).TotalHours;
            var tier = tiers.FirstOrDefault(t => ageHours >= t.AfterHours);
            if (tier is null)
            {
                continue; // not yet past the lowest tier
            }

            var dedupeKey = $"{item.Uetr}|{tier.Label}";
            if (!_escalated.TryAdd(dedupeKey, 0))
            {
                continue; // already escalated this (uetr, tier) in this process
            }

            await EscalateAsync(gateway, bus, item, tier, ageHours, tiers, ct);
            if (++escalations >= _options.MaxPerCycle)
            {
                break;
            }
        }

        if (escalations > 0)
        {
            _logger.LogInformation(
                "confirmation-escalation cycle complete escalated={Count} scanned={Scanned} source=koreswiftnet",
                escalations, items.Count);
        }
    }

    private async Task EscalateAsync(
        ISwiftNetGatewayService gateway,
        IMessageBus? bus,
        UnconfirmedPayment item,
        EscalationTier tier,
        double ageHours,
        IReadOnlyList<EscalationTier> tiers,
        CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString();
        var request = new SwiftNetStatusRequest
        {
            Uetr = item.Uetr,
            SenderBic = item.SenderBic,
            ReceiverBic = item.ReceiverBic,
            MessageType = _options.MessageType,
            Purpose = $"CONFIRMATION_ESCALATION_{tier.Label}",
            CorrelationId = correlationId,
            LickSignature = item.LickSignature,
        };

        SwiftNetResponse response;
        try
        {
            response = await gateway.SendStatusRequestAsync(request);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "{Severity} confirmation-escalation nudge threw uetr={Uetr} tier={Tier} correlationId={CorrelationId} errorTopic={ErrorTopic} source=koreswiftnet",
                "HIGH", item.Uetr, tier.Label, correlationId, "korenet-settlement-errors");
            return;
        }

        _logger.LogInformation(
            "confirmation-escalation nudge uetr={Uetr} tier={Tier} ageHours={AgeHours:F1} status={Status} correlationId={CorrelationId} source=koreswiftnet",
            item.Uetr, tier.Label, ageHours, response.Status, correlationId);

        // Best-effort escalation audit event — never converts an EventBus outage into a
        // worker failure (logged, never silenced).
        if (bus is not null)
        {
            try
            {
                await bus.PublishAsync("swiftnet.confirmation.escalated", new
                {
                    item.Uetr,
                    Tier = tier.Label,
                    AgeHours = Math.Round(ageHours, 1),
                    NudgeStatus = response.Status,
                    response.KoreId,
                    CorrelationId = correlationId,
                    Timestamp = DateTime.UtcNow,
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "{Severity} escalation audit publish failed uetr={Uetr} tier={Tier} correlationId={CorrelationId} errorTopic={ErrorTopic} source=koreswiftnet",
                    "HIGH", item.Uetr, tier.Label, correlationId, "korenet-infrastructure-errors");
            }
        }

        // Highest tier = SLA breach: raise a structured settlement error for attention.
        var mostSevere = tiers.Count > 0 ? tiers[0] : null;
        if (mostSevere is not null && tier.Label == mostSevere.Label)
        {
            _logger.LogError(
                "{Severity} SLA-BREACH unconfirmed payment past final tier uetr={Uetr} tier={Tier} ageHours={AgeHours:F1} nudgeStatus={Status} correlationId={CorrelationId} errorTopic={ErrorTopic} source=koreswiftnet",
                "HIGH", item.Uetr, tier.Label, ageHours, response.Status, correlationId, "korenet-settlement-errors");
        }
    }
}
