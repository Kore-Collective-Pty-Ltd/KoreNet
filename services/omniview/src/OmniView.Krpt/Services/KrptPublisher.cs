using System.Text.Json;
using Microsoft.Extensions.Logging;
using OmniView.Core.Services;
using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// KRPT Publisher service that raises visibility repair triggers and publishes them
/// to external messaging systems via the pluggable IKrptEventPublisher abstraction,
/// notifies Sentinel via HTTP, and anchors them to KoreChain via IKrptKoreChainAnchor.
/// </summary>
public sealed class KrptPublisher : IKrptPublisher
{
    private readonly IVisibilityService _visibilityService;
    private readonly IVisibilityRepairEngine _repairEngine;
    private readonly IKrptSentinelNotifier _sentinelNotifier;
    private readonly IKrptEventPublisher _eventPublisher;
    private readonly IKrptKoreChainAnchor _koreChainAnchor;
    private readonly IKrptSentinelForwarder _sentinelForwarder;
    private readonly ILogger<KrptPublisher>? _logger;

    public KrptPublisher(
        IVisibilityService visibilityService,
        IVisibilityRepairEngine repairEngine,
        IKrptSentinelNotifier sentinelNotifier,
        IKrptEventPublisher eventPublisher,
        IKrptKoreChainAnchor koreChainAnchor,
        IKrptSentinelForwarder sentinelForwarder,
        ILogger<KrptPublisher>? logger = null)
    {
        _visibilityService = visibilityService;
        _repairEngine = repairEngine;
        _sentinelNotifier = sentinelNotifier;
        _eventPublisher = eventPublisher;
        _koreChainAnchor = koreChainAnchor;
        _sentinelForwarder = sentinelForwarder;
        _logger = logger;

        _logger?.LogInformation(
            "KrptPublisher initialized with {PublisherType}, {NotifierType}, and {AnchorType}",
            eventPublisher.GetType().Name,
            sentinelNotifier.GetType().Name,
            koreChainAnchor.GetType().Name);
    }

    public async Task<IReadOnlyList<KrptTrigger>> RaiseVisibilityRepairAsync(CancellationToken ct = default)
    {
        var gaps = await _visibilityService.FindGapsAsync(ct);
        var plan = await _repairEngine.BuildRepairPlanAsync(ct);

        var payload = JsonSerializer.Serialize(new
        {
            gaps,
            repairPlan = plan
        });

        var severity = gaps.Count == 0 ? "info" :
            plan.Any(a => a.Severity == "critical") ? "critical" :
            plan.Any(a => a.Severity == "warn") ? "warn" : "info";

        var trigger = new KrptTrigger
        {
            Name = "krpt.visibility.repair.v2",
            Severity = severity,
            PayloadJson = payload
        };

        // Publish to Service Bus (best-effort)
        try
        {
            await _eventPublisher.PublishAsync(trigger, ct);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex,
                "Failed to publish KRPT trigger '{TriggerName}'. Publishing is best-effort and will not fail the API call.",
                trigger.Name);
        }

        // Notify Sentinel via HTTP (best-effort, failures are logged but not thrown)
        try
        {
            await _sentinelNotifier.NotifyAsync(trigger, ct);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to notify Sentinel KRPT API for trigger {TriggerName}", trigger.Name);
        }

        // Anchor to KoreChain (best-effort)
        try
        {
            await _koreChainAnchor.AnchorAsync(trigger, null, ct);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to anchor KRPT trigger '{TriggerName}' to KoreChain", trigger.Name);
        }

        return new List<KrptTrigger> { trigger }.AsReadOnly();
    }
}
