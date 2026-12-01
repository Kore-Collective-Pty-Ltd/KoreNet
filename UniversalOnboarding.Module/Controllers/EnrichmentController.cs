using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Module Enrichment Queue API (§13). Queue inspection, catalogue scans, and
/// item lifecycle (enriching → resolve | waive). The orphan report is the
/// fail-closed signal that no capability resolves to zero production modules.
/// Actor identity flows via X-Kore-Actor header.
/// </summary>
[ApiController]
[Route("api/modules")]
public class EnrichmentController : ControllerBase
{
    private readonly EnrichmentQueueService _svc;

    public EnrichmentController(EnrichmentQueueService svc) => _svc = svc;

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>GET /modules/enrichment-queue?state= — queue items, optionally filtered by state.</summary>
    [HttpGet("enrichment-queue")]
    public async Task<IActionResult> Queue([FromQuery] string? state, CancellationToken ct)
        => Ok(await _svc.QueueAsync(state, ct));

    /// <summary>POST /modules/enrichment-queue/scan — evaluate all modules; upsert/resolve queue items.</summary>
    [HttpPost("enrichment-queue/scan")]
    public async Task<IActionResult> Scan(CancellationToken ct)
        => Ok(await _svc.ScanAsync(Actor, ct));

    /// <summary>POST /modules/enrichment-queue/{id}/enriching — QUEUED → ENRICHING.</summary>
    [HttpPost("enrichment-queue/{id:guid}/enriching")]
    public async Task<IActionResult> Enriching(Guid id, CancellationToken ct)
        => Ok(await _svc.EnrichingAsync(id, Actor, ct));

    /// <summary>POST /modules/enrichment-queue/{id}/resolve — mark item RESOLVED with notes.</summary>
    [HttpPost("enrichment-queue/{id:guid}/resolve")]
    public async Task<IActionResult> Resolve(Guid id, [FromBody] ResolveBody body, CancellationToken ct)
        => Ok(await _svc.ResolveAsync(id, body.Notes, Actor, ct));

    /// <summary>POST /modules/enrichment-queue/{id}/waive — mark item WAIVED with notes.</summary>
    [HttpPost("enrichment-queue/{id:guid}/waive")]
    public async Task<IActionResult> Waive(Guid id, [FromBody] ResolveBody body, CancellationToken ct)
        => Ok(await _svc.WaiveAsync(id, body.Notes, Actor, ct));

    /// <summary>GET /modules/orphans — capabilities resolving to zero production-active modules.</summary>
    [HttpGet("orphans")]
    public async Task<IActionResult> Orphans(CancellationToken ct)
        => Ok(await _svc.OrphansAsync(Actor, ct));

    public record ResolveBody(string? Notes);
}
