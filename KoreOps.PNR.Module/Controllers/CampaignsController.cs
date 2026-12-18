using KoreOps.PNR.Module.Models;
using KoreOps.PNR.Module.Security;
using KoreOps.PNR.Module.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Controllers;

/// <summary>
/// QU.E.S.T. campaign theatre - canonical live-fire arming at POST /api/v1/campaigns/arm.
/// Delegates to the KoreOps PNR GO-LIVE control plane (pnr.go_live.armed).
/// </summary>
[ApiController]
[Route("api/v1/campaigns")]
[PnrSentinelAuth]
public sealed class CampaignsController : ControllerBase
{
  private readonly IPnrGoLiveArmingService _arming;
  private readonly IPnrExecutionGateService _gates;
  private readonly ILogger<CampaignsController> _logger;

  public CampaignsController(
    IPnrGoLiveArmingService arming,
    IPnrExecutionGateService gates,
    ILogger<CampaignsController> logger)
  {
    _arming = arming;
    _gates = gates;
    _logger = logger;
  }

  /// <summary>
  /// Arm live-fire corridors - sovereign CEO act; emits pnr.go_live.armed and unlocks PNR execution gates.
  /// </summary>
  [HttpPost("arm")]
  [ProducesResponseType(typeof(CampaignArmResponse), StatusCodes.Status200OK)]
  [ProducesResponseType(typeof(CampaignArmResponse), StatusCodes.Status400BadRequest)]
  [ProducesResponseType(typeof(CampaignArmResponse), StatusCodes.Status403Forbidden)]
  [ProducesResponseType(typeof(CampaignArmResponse), StatusCodes.Status503ServiceUnavailable)]
  public async Task<IActionResult> Arm([FromBody] CampaignArmRequest request, CancellationToken ct)
  {
    var (pnrRequest, validationError) = CampaignArmRequestMapper.ToPnrRequest(request);
    if (pnrRequest is null)
    {
      return BadRequest(new CampaignArmResponse
      {
        Success = false,
        Error = validationError,
        Halted = false,
        State = PnrGoLiveState.NotArmed
      });
    }

    _logger.LogWarning(
      "QU.E.S.T. campaign arm requested by {User} for signer {Signer}",
      User.Identity?.Name ?? "unknown",
      pnrRequest.SignedByName);

    var result = await _arming.ArmAsync(pnrRequest, ct);
    var response = CampaignArmRequestMapper.ToCampaignResponse(result, request);

    if (!result.Success)
      return StatusCode(result.Halted ? 503 : 403, response);

    return Ok(response);
  }

  [HttpPost("revoke")]
  public async Task<IActionResult> Revoke([FromBody] CampaignRevokeRequest request, CancellationToken ct)
  {
    if (string.IsNullOrWhiteSpace(request.RevokedBy) || string.IsNullOrWhiteSpace(request.Reason))
      return BadRequest(new { error = "revokedBy and reason are required" });

    var result = await _arming.RevokeAsync(request.RevokedBy.Trim(), request.Reason.Trim(), ct);
    return result.Success ? Ok(result) : BadRequest(result);
  }

  [HttpGet("status")]
  [ProducesResponseType(typeof(PnrGoLiveStatus), StatusCodes.Status200OK)]
  public async Task<IActionResult> Status(CancellationToken ct) => Ok(await _gates.GetStatusAsync(ct));

  /// <summary>
  /// Evaluate domain execution gate (alias of POST /api/v1/pnr/go-live/gates/evaluate).
  /// </summary>
  [HttpPost("gates/evaluate")]
  [ProducesResponseType(typeof(PnrExecutionGateResult), StatusCodes.Status200OK)]
  public IActionResult EvaluateGate([FromBody] PnrGateEvaluateRequest request)
  {
    if (!Enum.TryParse<PnrDomain>(request.Domain, true, out var domain))
      return BadRequest(new { error = "Invalid domain" });
    return Ok(_gates.Evaluate(domain, request.HasExplicitApproval, request.HasVerification));
  }
}
