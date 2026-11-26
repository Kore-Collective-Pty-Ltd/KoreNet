using Microsoft.AspNetCore.Mvc;
using LIFE.Orchestrator.Models;
using LIFE.Orchestrator.Services;

namespace LIFE.Orchestrator.Controllers;

[ApiController]
[Route("life")]
[Produces("application/json")]
public sealed class LifeController : ControllerBase
{
    private readonly ILaneRouter _router;
    private readonly ILaneOrchestrator _orchestrator;
    private readonly ILogger<LifeController> _logger;

    public LifeController(ILaneRouter router, ILaneOrchestrator orchestrator, ILogger<LifeController> logger)
    {
        _router = router;
        _orchestrator = orchestrator;
        _logger = logger;
    }

    /// <summary>POST /life/route — Submit a sovereign L.I.F.E request into the routing pipeline.</summary>
    [HttpPost("route")]
    [ProducesResponseType(typeof(LaneRoutingResult), 202)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> Route([FromBody] LifeRequest request, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _router.RouteAsync(request, ct);
        return Accepted(result);
    }

    /// <summary>GET /life/result/{requestId} — Retrieve the routing result for a request.</summary>
    [HttpGet("result/{requestId}")]
    [ProducesResponseType(typeof(LaneRoutingResult), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetResult(string requestId, CancellationToken ct)
    {
        try { return Ok(await _orchestrator.GetResultAsync(requestId, ct)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = "REQUEST_NOT_FOUND", message = ex.Message }); }
    }

    /// <summary>GET /life/lane/{lane}/status — Current throughput stats for a lane.</summary>
    [HttpGet("lane/{lane}/status")]
    [ProducesResponseType(typeof(LaneStatus), 200)]
    public async Task<IActionResult> GetLaneStatus(string lane, CancellationToken ct) =>
        Ok(await _orchestrator.GetLaneStatusAsync(lane, ct));

    /// <summary>GET /life/fleet — Aggregate L.I.F.E fleet summary across all lanes.</summary>
    [HttpGet("fleet")]
    [ProducesResponseType(typeof(LifeFleetSummary), 200)]
    public async Task<IActionResult> GetFleet(CancellationToken ct) =>
        Ok(await _orchestrator.GetFleetSummaryAsync(ct));

    /// <summary>GET /health</summary>
    [HttpGet("/health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "LIFE.Orchestrator" });
}
