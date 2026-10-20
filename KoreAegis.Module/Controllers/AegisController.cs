using KoreAegis.Module.Models;
using KoreAegis.Module.Services;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Mvc;

namespace KoreAegis.Module.Controllers;

[ApiController]
[Route("aegis")]
[Produces("application/json")]
public sealed class AegisController : ControllerBase
{
    private readonly IAegisService _aegis;
    private readonly ILogger<AegisController> _logger;

    public AegisController(IAegisService aegis, ILogger<AegisController> logger)
    {
        _aegis = aegis;
        _logger = logger;
    }

    /// <summary>POST /aegis/stress/event — Receive a liquidity stress event, compute deterministic triage plan.</summary>
    [RequireWebhookSignature]
    [HttpPost("stress/event")]
    [ProducesResponseType(typeof(TriagePlan), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ReceiveStressEvent([FromBody] StressEvent stressEvent, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var plan = await _aegis.ReceiveStressEventAsync(stressEvent, ct);
        return Ok(plan);
    }

    /// <summary>POST /aegis/triage/plan — Emit the pending triage plan to the control plane.</summary>
    [RequireWebhookSignature]
    [HttpPost("triage/plan")]
    [ProducesResponseType(typeof(TriagePlan), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> EmitTriagePlan([FromQuery] string correlationId, CancellationToken ct)
    {
        try
        {
            var plan = await _aegis.EmitTriagePlanAsync(correlationId, ct);
            return Ok(plan);
        }
        catch (InvalidOperationException ex)
        {
            return NotFound(new { error = "PLAN_NOT_FOUND", message = ex.Message });
        }
    }

    /// <summary>POST /aegis/approve — Approve a triage plan by verifying the plan hash.</summary>
    [RequireWebhookSignature]
    [HttpPost("approve")]
    [ProducesResponseType(204)]
    [ProducesResponseType(400)]
    [ProducesResponseType(403)]
    public async Task<IActionResult> Approve([FromBody] AegisApproveRequest request, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        try
        {
            await _aegis.ApproveAsync(request, ct);
            return NoContent();
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning(ex, "Aegis approval rejected.");
            return StatusCode(403, new { error = "APPROVAL_REJECTED", message = ex.Message });
        }
    }

    /// <summary>GET /health — Liveness probe.</summary>
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "KoreAegis" });
}
