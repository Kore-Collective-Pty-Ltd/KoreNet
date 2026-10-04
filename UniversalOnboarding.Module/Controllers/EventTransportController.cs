using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Event transport status API (§51): provider posture, outbox backlog and the
/// per-event delivery journal (audit-grade egress proof). Actor via
/// X-Kore-Actor.
/// </summary>
[ApiController]
[Route("api/event-transport")]
public class EventTransportController : ControllerBase
{
    private readonly EventTransportFactory _factory;
    private readonly LifecycleEventService _events;
    private readonly EventDeliveryQueryService _deliveries;

    public EventTransportController(
        EventTransportFactory factory, LifecycleEventService events,
        EventDeliveryQueryService deliveries)
    {
        _factory = factory;
        _events = events;
        _deliveries = deliveries;
    }

    /// <summary>GET /api/event-transport/status — provider, backlog and delivery stats.</summary>
    [HttpGet("status")]
    public async Task<IActionResult> Status(CancellationToken ct)
        => Ok(new
        {
            provider = _factory.Provider ?? "none — outbox accumulates pending",
            pending = await _events.PendingCountAsync(ct),
            failed = await _events.FailedCountAsync(ct),
            deliveries = await _deliveries.SummaryAsync(ct)
        });

    /// <summary>GET /api/event-transport/deliveries/{eventId} — attempt journal for one event.</summary>
    [HttpGet("deliveries/{eventId:long}")]
    public async Task<IActionResult> Deliveries(long eventId, CancellationToken ct)
        => Ok(await _deliveries.ForEventAsync(eventId, ct));

    /// <summary>GET /api/event-transport/deliveries — recent deliveries, newest first.</summary>
    [HttpGet("deliveries")]
    public async Task<IActionResult> Recent(CancellationToken ct, [FromQuery] int take = 100)
        => Ok(await _deliveries.RecentAsync(take, ct));
}
