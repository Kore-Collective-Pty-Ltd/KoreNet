using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Relationship Graph API (§20/§62) — authoritative typed edges between
/// onboarded parties plus the KoreNation→…→User hierarchy view.
/// Actor identity flows via X-Kore-Actor header (fleet JWT terminates at ingress).
/// </summary>
[ApiController]
[Route("api/graph")]
public class RelationshipGraphController : ControllerBase
{
    private readonly RelationshipGraphService _svc;
    private readonly ILogger<RelationshipGraphController> _logger;

    public RelationshipGraphController(
        RelationshipGraphService svc, ILogger<RelationshipGraphController> logger)
    {
        _svc = svc; _logger = logger;
    }

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    public record AddEdgeBody(string From, string To, string Type, JsonObject? Attributes);

    /// <summary>
    /// POST /api/graph/edges — add a typed §20 edge between two onboarded
    /// parties. Idempotent on the active (from, to, type) triple.
    /// </summary>
    [HttpPost("edges")]
    public async Task<IActionResult> AddEdge([FromBody] AddEdgeBody body, CancellationToken ct)
    {
        try
        {
            var edge = await _svc.AddEdgeAsync(body.From, body.To, body.Type, body.Attributes, Actor, ct);
            return Created($"/api/graph/edges/{edge.EdgeId}", edge);
        }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
    }

    /// <summary>DELETE /api/graph/edges/{id} — soft-delete (valid_to); the row is never removed.</summary>
    [HttpDelete("edges/{id:guid}")]
    public async Task<IActionResult> RemoveEdge(Guid id, CancellationToken ct)
    {
        try
        {
            return Ok(await _svc.RemoveEdgeAsync(id, Actor, ct));
        }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
    }

    /// <summary>GET /api/graph/edges/{onboardingId} — inbound + outbound edges for a party.</summary>
    [HttpGet("edges/{onboardingId}")]
    public async Task<IActionResult> EdgesFor(string onboardingId,
        [FromQuery] bool includeExpired = false, CancellationToken ct = default)
        => Ok(await _svc.EdgesForAsync(onboardingId, includeExpired, ct));

    /// <summary>GET /api/graph/view/{rootId}?depth= — bounded adjacency subgraph (§62).</summary>
    [HttpGet("view/{rootId}")]
    public async Task<IActionResult> GraphView(string rootId,
        [FromQuery] int depth = 3, CancellationToken ct = default)
    {
        try
        {
            return Ok(await _svc.GraphViewAsync(rootId, depth, ct));
        }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
    }

    /// <summary>GET /api/graph/hierarchy — KoreNation→Kingdom→Country→…→User tree (§62).</summary>
    [HttpGet("hierarchy")]
    public async Task<IActionResult> Hierarchy(CancellationToken ct)
        => Ok(await _svc.HierarchyViewAsync(ct));
}
