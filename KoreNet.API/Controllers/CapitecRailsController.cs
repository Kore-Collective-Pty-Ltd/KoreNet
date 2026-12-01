using KoreNet.API.Services.Capitec;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Capitec per-rail arm/disarm control surface. Lets the portal arm and
/// disarm each rail (production, sandbox, h2h) independently. Disarming is always
/// allowed; arming production/H2H requires the exact confirmation phrase and
/// captured credentials (fail-closed).
/// </summary>
[ApiController]
[Route("api/v1/capitec/rails")]
public class CapitecRailsController : ControllerBase
{
    private readonly ICapitecRailArmingService _arming;

    public CapitecRailsController(ICapitecRailArmingService arming) => _arming = arming;

    [HttpGet]
    [Authorize]
    public async Task<IActionResult> GetRails(CancellationToken ct)
    {
        var status = await _arming.GetStatusAsync(ct);
        return Ok(new
        {
            success = true,
            status,
            armEndpoint = "/api/v1/capitec/rails/{rail}/arm",
            disarmEndpoint = "/api/v1/capitec/rails/{rail}/disarm",
            armConfirmationPhraseFormat = "CONFIRM ARM CAPITEC <RAIL> RAIL",
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    [HttpPost("{rail}/arm")]
    [Authorize]
    public async Task<IActionResult> Arm(string rail, [FromBody] CapitecRailArmRequest? request, CancellationToken ct)
    {
        request ??= new CapitecRailArmRequest();
        var email = User?.FindFirst("email")?.Value
            ?? User?.FindFirst(System.Security.Claims.ClaimTypes.Email)?.Value;
        var result = await _arming.SetArmedAsync(rail, armed: true, request.ConfirmationPhrase, email,
            request.CorrelationId ?? HttpContext.TraceIdentifier, ct);
        return result.Success
            ? Ok(new { success = true, result.CorrelationId, result.Rail, result.Armed, result.Message, result.Status })
            : BadRequest(new { success = false, result.CorrelationId, result.Rail, result.Message });
    }

    [HttpPost("{rail}/disarm")]
    [Authorize]
    public async Task<IActionResult> Disarm(string rail, [FromBody] CapitecRailArmRequest? request, CancellationToken ct)
    {
        request ??= new CapitecRailArmRequest();
        var email = User?.FindFirst("email")?.Value
            ?? User?.FindFirst(System.Security.Claims.ClaimTypes.Email)?.Value;
        var result = await _arming.SetArmedAsync(rail, armed: false, request.ConfirmationPhrase, email,
            request.CorrelationId ?? HttpContext.TraceIdentifier, ct);
        return result.Success
            ? Ok(new { success = true, result.CorrelationId, result.Rail, result.Armed, result.Message, result.Status })
            : BadRequest(new { success = false, result.CorrelationId, result.Rail, result.Message });
    }
}

public sealed class CapitecRailArmRequest
{
    public string? ConfirmationPhrase { get; set; }
    public string? CorrelationId { get; set; }
}
