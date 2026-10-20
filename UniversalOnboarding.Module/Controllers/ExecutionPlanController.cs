using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Execution-plan API (§42–§43): generate DR/blue-green/rehearsal runbooks,
/// approve, and advance steps with evidence — the governed handoff record for
/// the Sovereign Control Plane. Actor via X-Kore-Actor.
/// </summary>
[ApiController]
[Route("api/execution-plans")]
public class ExecutionPlanController : ControllerBase
{
    private readonly ExecutionPlanService _svc;
    private readonly ILogger<ExecutionPlanController> _logger;

    public ExecutionPlanController(
        ExecutionPlanService svc, ILogger<ExecutionPlanController> logger)
    {
        _svc = svc;
        _logger = logger;
    }

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    public record GenerateBody(Guid DsmId, string Mode);
    public record AdvanceBody(int Seq, string Outcome, string? EvidenceRef);

    /// <summary>POST /api/execution-plans — generate a plan for a DSM.</summary>
    [HttpPost]
    public async Task<IActionResult> Generate([FromBody] GenerateBody body, CancellationToken ct)
    {
        try { return Ok(await _svc.GenerateAsync(body.DsmId, body.Mode, Actor, ct)); }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
    }

    /// <summary>GET /api/execution-plans/{planId} — plan + steps.</summary>
    [HttpGet("{planId:guid}")]
    public async Task<IActionResult> Get(Guid planId, CancellationToken ct)
    {
        try
        {
            return Ok(new { plan = await _svc.RequireAsync(planId, ct), steps = await _svc.StepsAsync(planId, ct) });
        }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
    }

    /// <summary>GET /api/execution-plans/onboarding/{onboardingId} — plans for an onboarding.</summary>
    [HttpGet("onboarding/{onboardingId}")]
    public async Task<IActionResult> List(string onboardingId, CancellationToken ct)
        => Ok(await _svc.ListAsync(onboardingId, ct));

    /// <summary>POST /api/execution-plans/{planId}/approve — approve before run.</summary>
    [HttpPost("{planId:guid}/approve")]
    public async Task<IActionResult> Approve(Guid planId, CancellationToken ct)
    {
        try { return Ok(await _svc.ApproveAsync(planId, Actor, ct)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
        catch (InvalidOperationException ex) { return UnprocessableEntity(new { error = ex.Message }); }
    }

    /// <summary>POST /api/execution-plans/{planId}/advance — record a step outcome.</summary>
    [HttpPost("{planId:guid}/advance")]
    public async Task<IActionResult> Advance(Guid planId, [FromBody] AdvanceBody body, CancellationToken ct)
    {
        try
        {
            return Ok(await _svc.AdvanceAsync(planId, body.Seq, body.Outcome, body.EvidenceRef, Actor, ct));
        }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning("Plan advance failed: {Message}", ex.Message);
            return UnprocessableEntity(new { error = ex.Message });
        }
    }
}
