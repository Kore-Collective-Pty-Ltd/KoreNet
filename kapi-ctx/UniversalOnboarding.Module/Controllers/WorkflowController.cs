using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services.Workflow;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Workflow run API (§34–§36): start runs, deliver FSM signals, inspect
/// status/checkpoints, replay. Actor via X-Kore-Actor.
/// </summary>
[ApiController]
[Route("api/workflows")]
public class WorkflowController : ControllerBase
{
    private readonly WorkflowService _svc;
    private readonly ILogger<WorkflowController> _logger;

    public WorkflowController(WorkflowService svc, ILogger<WorkflowController> logger)
    {
        _svc = svc;
        _logger = logger;
    }

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    public record StartBody(string OnboardingId);
    public record SignalBody(string Signal);

    /// <summary>POST /api/workflows/runs — start a run for an onboarding.</summary>
    [HttpPost("runs")]
    public async Task<IActionResult> Start([FromBody] StartBody body, CancellationToken ct)
    {
        try { return Ok(await _svc.StartAsync(body.OnboardingId, Actor, ct)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
        catch (InvalidOperationException ex) { return UnprocessableEntity(new { error = ex.Message }); }
    }

    /// <summary>GET /api/workflows/runs/{runId} — run status.</summary>
    [HttpGet("runs/{runId:guid}")]
    public async Task<IActionResult> Status(Guid runId, CancellationToken ct)
    {
        try { return Ok(await _svc.StatusAsync(runId, ct)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
    }

    /// <summary>POST /api/workflows/runs/{runId}/signal — deliver transition:&lt;STATE&gt;.</summary>
    [HttpPost("runs/{runId:guid}/signal")]
    public async Task<IActionResult> Signal(Guid runId, [FromBody] SignalBody body, CancellationToken ct)
    {
        try { return Ok(await _svc.SignalAsync(runId, body.Signal, Actor, ct)); }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning("Workflow signal failed: {Message}", ex.Message);
            return UnprocessableEntity(new { error = ex.Message });
        }
    }

    /// <summary>GET /api/workflows/runs/{runId}/checkpoints — durable step log.</summary>
    [HttpGet("runs/{runId:guid}/checkpoints")]
    public async Task<IActionResult> Checkpoints(Guid runId, CancellationToken ct)
    {
        try { return Ok(await _svc.CheckpointsAsync(runId, ct)); }
        catch (InvalidOperationException ex) { return UnprocessableEntity(new { error = ex.Message }); }
    }

    /// <summary>POST /api/workflows/runs/{runId}/replay — rebuild run from checkpoints.</summary>
    [HttpPost("runs/{runId:guid}/replay")]
    public async Task<IActionResult> Replay(Guid runId, CancellationToken ct)
    {
        try { return Ok(await _svc.ReplayAsync(runId, ct)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
        catch (InvalidOperationException ex) { return UnprocessableEntity(new { error = ex.Message }); }
    }

    /// <summary>GET /api/workflows/onboarding/{onboardingId} — runs for an onboarding.</summary>
    [HttpGet("onboarding/{onboardingId}")]
    public async Task<IActionResult> ForOnboarding(string onboardingId, CancellationToken ct)
        => Ok(await _svc.ListAsync(onboardingId, ct));
}
