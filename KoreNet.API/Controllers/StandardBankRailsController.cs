using KoreNet.API.Services.StandardBank;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Standard Bank per-rail arm/disarm control surface. Lets the portal arm and
/// disarm each rail (production, sandbox, h2h) independently. Disarming is always
/// allowed; arming production/H2H requires the exact confirmation phrase and
/// captured credentials (fail-closed).
/// </summary>
[ApiController]
[Route("api/v1/standardbank/rails")]
public class StandardBankRailsController : ControllerBase
{
    private readonly IStandardBankRailArmingService _arming;

    public StandardBankRailsController(IStandardBankRailArmingService arming) => _arming = arming;

    [HttpGet]
    [Authorize]
    public async Task<IActionResult> GetRails(CancellationToken ct)
    {
        var status = await _arming.GetStatusAsync(ct);
        return Ok(new
        {
            success = true,
            status,
            armEndpoint = "/api/v1/standardbank/rails/{rail}/arm",
            disarmEndpoint = "/api/v1/standardbank/rails/{rail}/disarm",
            armConfirmationPhraseFormat = "CONFIRM ARM STANDARD BANK <RAIL> RAIL",
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    [HttpPost("{rail}/arm")]
    [Authorize]
    public async Task<IActionResult> Arm(string rail, [FromBody] StandardBankRailArmRequest? request, CancellationToken ct)
    {
        request ??= new StandardBankRailArmRequest();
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
    public async Task<IActionResult> Disarm(string rail, [FromBody] StandardBankRailArmRequest? request, CancellationToken ct)
    {
        request ??= new StandardBankRailArmRequest();
        var email = User?.FindFirst("email")?.Value
            ?? User?.FindFirst(System.Security.Claims.ClaimTypes.Email)?.Value;
        var result = await _arming.SetArmedAsync(rail, armed: false, request.ConfirmationPhrase, email,
            request.CorrelationId ?? HttpContext.TraceIdentifier, ct);
        return result.Success
            ? Ok(new { success = true, result.CorrelationId, result.Rail, result.Armed, result.Message, result.Status })
            : BadRequest(new { success = false, result.CorrelationId, result.Rail, result.Message });
    }
}

public sealed class StandardBankRailArmRequest
{
    public string? ConfirmationPhrase { get; set; }
    public string? CorrelationId { get; set; }
}
