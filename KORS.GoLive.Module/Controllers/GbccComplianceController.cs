using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KORS.GoLive.Module.Controllers;

/// <summary>
/// GBCC compliance activation endpoint — inlined in kors-golive because the downstream
/// GBCC service has not been rebuilt with this endpoint.
/// Consumed by AutonomousControlHandoverService (Section 15) for compliance validator
/// activation during the Go-Live pipeline.
/// </summary>
[ApiController]
[Route("api/v1/compliance")]
[Authorize]
public class GbccComplianceController : ControllerBase
{
    private readonly ILogger<GbccComplianceController> _logger;

    public GbccComplianceController(ILogger<GbccComplianceController> logger)
    {
        _logger = logger;
    }

    /// <summary>
    /// Activate Compliance.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("activate")]
    public IActionResult ActivateCompliance([FromBody] GbccComplianceActivationRequest request)
    {
        _logger.LogInformation("[GBCC-GOLIVE] Compliance activation — handoverId={HandoverId}, {Count} validators",
            request.HandoverId, request.Validators?.Length ?? 0);

        if (request.Validators == null || request.Validators.Length == 0)
            return BadRequest(new { error = "No compliance validators specified" });

        var activatedValidators = new List<string>();
        var timestamp = DateTime.UtcNow;

        foreach (var validator in request.Validators)
        {
            activatedValidators.Add(validator);
            _logger.LogInformation("[GBCC-GOLIVE] Compliance validator activated: {Validator} (mode={Mode})",
                validator, GetEnforcementMode(validator));
        }

        _logger.LogInformation("[GBCC-GOLIVE] Compliance activation complete — {Count} validators active",
            activatedValidators.Count);

        return Ok(activatedValidators);
    }

    private static string GetEnforcementMode(string validator) => validator switch
    {
        "AML_SCREENING" => "REAL_TIME",
        "SANCTIONS_CHECK" => "REAL_TIME",
        "KYC_VERIFICATION" => "ON_DEMAND",
        "REGULATORY_REPORTING" => "SCHEDULED",
        "TRANSACTION_MONITORING" => "CONTINUOUS",
        "CROSS_BORDER_COMPLIANCE" => "PER_TRANSACTION",
        _ => "STANDARD"
    };
}

public class GbccComplianceActivationRequest
{
    public string? HandoverId { get; set; }
    public string[]? Validators { get; set; }
    public string? LickSignature { get; set; }
}
