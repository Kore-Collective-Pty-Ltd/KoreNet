using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Models;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>OSM ingestion, drift reconciliation, resource graph (§28–§30, §53).</summary>
[ApiController]
[Route("api")]
public class StateController : ControllerBase
{
    private readonly ObservedStateService _osm;

    public StateController(ObservedStateService osm) => _osm = osm;

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>POST /osm/{onboardingId} — ingest observed state (control plane / discovery).</summary>
    [HttpPost("osm/{onboardingId}")]
    public async Task<IActionResult> Ingest(string onboardingId,
        [FromBody] ObservedStateManifest osm, [FromQuery] string source = "discovery", CancellationToken ct = default)
        => Ok(await _osm.IngestAsync(onboardingId, osm, source, Actor, ct));

    /// <summary>GET /osm/{id} — latest observed state.</summary>
    [HttpGet("osm/{id}")]
    public async Task<IActionResult> Latest(string id, CancellationToken ct)
    {
        var osm = await _osm.LatestOsmAsync(id, ct);
        return osm is null ? NotFound() : Ok(osm);
    }

    /// <summary>POST /drift/{dsmId}/reconcile — DSM ↔ OSM comparison → DriftReport (§29).</summary>
    [HttpPost("drift/{dsmId:guid}/reconcile")]
    public async Task<IActionResult> Reconcile(Guid dsmId, CancellationToken ct)
        => Ok(await _osm.ReconcileAsync(dsmId, Actor, ct));

    /// <summary>GET /drift/{id} — drift report history for an onboarding.</summary>
    [HttpGet("drift/{id}")]
    public async Task<IActionResult> Drift(string id, CancellationToken ct)
        => Ok(await _osm.DriftHistoryAsync(id, ct));

    /// <summary>GET /graph/{id} — resource graph for the current DSM (§30, §62).</summary>
    [HttpGet("graph/{id}")]
    public async Task<IActionResult> Graph(string id, CancellationToken ct)
        => Ok(await _osm.GraphAsync(id, ct));
}
