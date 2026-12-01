using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// §51 lifecycle event outbox — read/query API. Emission is transactional
/// (AuditFabric → audit.lifecycle_events for canonical actions, or
/// LifecycleEventService.PublishAsync); draining is the Service Bus adapter's
/// job via LifecycleEventService.ClaimBatchAsync — no fake-send HTTP surface.
/// </summary>
[ApiController]
[Route("api/events")]
public class LifecycleEventController : ControllerBase
{
    private readonly LifecycleEventService _svc;

    public LifecycleEventController(LifecycleEventService svc) => _svc = svc;

    /// <summary>GET /events — filtered outbox listing (onboardingId, eventType, status, take).</summary>
    [HttpGet]
    public async Task<IActionResult> List(
        [FromQuery] string? onboardingId,
        [FromQuery] string? eventType,
        [FromQuery] string? status,
        [FromQuery] int take = 100,
        CancellationToken ct = default)
        => Ok(await _svc.QueryAsync(onboardingId, eventType, status, take, ct));

    /// <summary>GET /events/{id} — single outbox row by identity id.</summary>
    [HttpGet("{id:long}")]
    public async Task<IActionResult> Get(long id, CancellationToken ct)
    {
        var evt = await _svc.GetAsync(id, ct);
        return evt is null ? NotFound() : Ok(evt);
    }

    /// <summary>GET /events/pending/count — publisher backlog gauge.</summary>
    [HttpGet("pending/count")]
    public async Task<IActionResult> PendingCount(CancellationToken ct)
        => Ok(new { pending = await _svc.PendingCountAsync(ct) });

    /// <summary>GET /events/types — canonical §51 lifecycle event catalogue.</summary>
    [HttpGet("types")]
    public async Task<IActionResult> Types(CancellationToken ct)
        => Ok(await _svc.TypesAsync());
}
