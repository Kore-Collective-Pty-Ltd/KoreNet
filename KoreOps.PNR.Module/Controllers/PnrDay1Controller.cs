using KoreOps.PNR.Module.Models;
using KoreOps.PNR.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Controllers;

/// <summary>
/// Day-1 close-out attestation (pnr.day1.attested) per PNR operational runbook v4.
/// </summary>
[ApiController]
[Route("api/v1/pnr/day1")]
[Authorize]
public class PnrDay1Controller : ControllerBase
{
    private readonly IPnrDay1AttestationService _attestation;
    private readonly ILogger<PnrDay1Controller> _logger;

    public PnrDay1Controller(IPnrDay1AttestationService attestation, ILogger<PnrDay1Controller> logger)
    {
        _attestation = attestation;
        _logger = logger;
    }

    [HttpPost("attest")]
    [Authorize(Policy = "SentinelAdmin")]
    public async Task<IActionResult> Attest([FromBody] PnrDay1AttestationRequest request, CancellationToken ct)
    {
        _logger.LogInformation("PNR Day-1 attestation requested by {User}", User.Identity?.Name ?? "unknown");
        var result = await _attestation.AttestAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }
}
