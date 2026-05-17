using KoreOps.PNR.Module.Models;
using KoreOps.PNR.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Controllers;

/// <summary>
/// KoreOps Unified PNR — sovereign GO-LIVE arming (CEO non-delegable).
/// </summary>
[ApiController]
[Route("api/v1/pnr/go-live")]
[Authorize]
public class PnrGoLiveController : ControllerBase
{
    private readonly IPnrGoLiveArmingService _arming;
    private readonly IPnrExecutionGateService _gates;
    private readonly ILogger<PnrGoLiveController> _logger;

    public PnrGoLiveController(
        IPnrGoLiveArmingService arming,
        IPnrExecutionGateService gates,
        ILogger<PnrGoLiveController> logger)
    {
        _arming = arming;
        _gates = gates;
        _logger = logger;
    }

    /// <summary>
    /// Execute sovereign GO-LIVE arming — emits pnr.go_live.armed and unlocks execution corridors.
    /// </summary>
    [HttpPost("arm")]
    [Authorize(Policy = "SentinelAdmin")]
    public async Task<IActionResult> Arm([FromBody] PnrGoLiveArmingRequest request, CancellationToken ct)
    {
        _logger.LogWarning("PNR GO-LIVE arm requested by {User}", User.Identity?.Name ?? "unknown");
        var result = await _arming.ArmAsync(request, ct);
        if (!result.Success)
            return StatusCode(result.Halted ? 503 : 403, result);
        return Ok(result);
    }

    [HttpPost("revoke")]
    [Authorize(Policy = "SentinelAdmin")]
    public async Task<IActionResult> Revoke([FromBody] PnrGoLiveRevokeRequest request, CancellationToken ct)
    {
        var result = await _arming.RevokeAsync(request.RevokedBy, request.Reason, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpGet("status")]
    public IActionResult Status() => Ok(_gates.GetStatus());

    [HttpPost("gates/evaluate")]
    public IActionResult EvaluateGate([FromBody] PnrGateEvaluateRequest request)
    {
        if (!Enum.TryParse<PnrDomain>(request.Domain, true, out var domain))
            return BadRequest(new { error = "Invalid domain" });
        return Ok(_gates.Evaluate(domain, request.HasExplicitApproval, request.HasVerification));
    }
}

public sealed class PnrGoLiveRevokeRequest
{
    public required string RevokedBy { get; init; }
    public required string Reason { get; init; }
}

public sealed class PnrGateEvaluateRequest
{
    public required string Domain { get; init; }
    public bool HasExplicitApproval { get; init; }
    public bool HasVerification { get; init; }
}
