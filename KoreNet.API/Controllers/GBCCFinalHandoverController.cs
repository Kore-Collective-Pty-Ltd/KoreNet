using global::Common.Fabric.GBCC;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// GBCC Final Handover Controller — Executes Tier-A certification, KRPT posture declaration,
/// prior tier state locking, and final handover completion broadcast.
/// This is the last governance gate before GBCC assumes full autonomous control.
/// </summary>
[ApiController]
[Route("api/v1/gbcc/handover")]
[Authorize]
public class GBCCFinalHandoverController : ControllerBase
{
    private readonly IGBCCFinalHandoverService _finalHandover;
    private readonly ILogger<GBCCFinalHandoverController> _logger;

    public GBCCFinalHandoverController(
        IGBCCFinalHandoverService finalHandover,
        ILogger<GBCCFinalHandoverController> logger)
    {
        _finalHandover = finalHandover;
        _logger = logger;
    }
    /// <summary>Execute the full GBCC final handover pipeline.</summary>
    [HttpPost("execute")]
    public async Task<IActionResult> ExecuteFinalHandover([FromBody] GBCCFinalHandoverRequest request, CancellationToken ct)
    {
        if (request == null)
            return BadRequest(new { error = "handover request is required" });
        _logger.LogInformation("[GBCC-HANDOVER] Final handover execution — requestedBy={RequestedBy}", request.RequestedBy);
        try
        {
            var result = await _finalHandover.ExecuteFinalHandoverAsync(request, ct);
            return result.Success ? Ok(result) : StatusCode(503, result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-HANDOVER] Final handover failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Get the current GBCC handover state (in-progress or last completed).</summary>
    [HttpGet("state")]
    public async Task<IActionResult> GetCurrentState(CancellationToken ct)
    {
        var state = await _finalHandover.GetCurrentHandoverStateAsync(ct);
        return state == null
            ? NotFound(new { error = "No handover state found", status = "NOT_INITIATED" })
            : Ok(state);
    }
    /// <summary>Generate a LICK-signed handover acceptance marker for audit.</summary>
    [HttpPost("acceptance-marker")]
    public async Task<IActionResult> GenerateAcceptanceMarker([FromBody] GBCCAcceptanceMarkerRequest request, CancellationToken ct)
    {
        var requestedBy = request?.RequestedBy ?? User.Identity?.Name ?? "system";
        _logger.LogInformation("[GBCC-HANDOVER] Generate acceptance marker — requestedBy={RequestedBy}", requestedBy);
        try
        {
            var marker = await _finalHandover.GenerateHandoverAcceptanceMarkerAsync(requestedBy, ct);
            return Ok(marker);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-HANDOVER] Acceptance marker generation failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Declare GBCC Sentinel KRPT operational posture.</summary>
    [HttpPost("sentinel/posture")]
    public async Task<IActionResult> DeclareSentinelPosture(CancellationToken ct)
    {
        _logger.LogInformation("[GBCC-HANDOVER] Declare Sentinel KRPT posture");
        try
        {
            var posture = await _finalHandover.DeclareSentinelPostureAsync(ct);
            return Ok(posture);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-HANDOVER] Sentinel posture declaration failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Issue a GBCC Tier-A Operational Certificate.</summary>
    [HttpPost("certificate/tier-a")]
    public async Task<IActionResult> IssueTierACertificate([FromBody] GBCCIssueCertRequest request, CancellationToken ct)
    {
        var issuedBy = request?.IssuedBy ?? User.Identity?.Name ?? "system";
        _logger.LogInformation("[GBCC-HANDOVER] Issue Tier-A certificate — issuedBy={IssuedBy}", issuedBy);
        try
        {
            var certificate = await _finalHandover.IssueTierACertificateAsync(issuedBy, ct);
            return Ok(certificate);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-HANDOVER] Tier-A certificate issuance failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Broadcast GBCC handover completion notice to all connected systems.</summary>
    [HttpPost("broadcast/completion")]
    public async Task<IActionResult> BroadcastCompletion([FromBody] GBCCBroadcastRequest request, CancellationToken ct)
    {
        var issuedBy = request?.IssuedBy ?? User.Identity?.Name ?? "system";
        _logger.LogInformation("[GBCC-HANDOVER] Broadcast completion notice — issuedBy={IssuedBy}", issuedBy);
        try
        {
            var notice = await _finalHandover.BroadcastCompletionNoticeAsync(issuedBy, ct);
            return Ok(notice);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-HANDOVER] Completion broadcast failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
    /// <summary>Lock all prior GBCC tier states — irreversible once final handover is complete.</summary>
    [HttpPost("tiers/lock")]
    public async Task<IActionResult> LockPriorTierStates([FromBody] GBCCLockTiersRequest request, CancellationToken ct)
    {
        var lockedBy = request?.LockedBy ?? User.Identity?.Name ?? "system";
        _logger.LogWarning("[GBCC-HANDOVER] LOCK PRIOR TIER STATES — lockedBy={LockedBy}", lockedBy);
        try
        {
            var states = await _finalHandover.LockPriorTierStatesAsync(lockedBy, ct);
            return Ok(new { lockedTiers = states, lockedBy, lockedAt = DateTime.UtcNow });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GBCC-HANDOVER] Tier state locking failed");
            return StatusCode(500, new { error = ex.Message });
        }
    }
}

public class GBCCAcceptanceMarkerRequest
{
    public string? RequestedBy { get; set; }
}

public class GBCCIssueCertRequest
{
    public string? IssuedBy { get; set; }
}

public class GBCCBroadcastRequest
{
    public string? IssuedBy { get; set; }
}

public class GBCCLockTiersRequest
{
    public string? LockedBy { get; set; }
    public bool? Confirmed { get; set; }
}
