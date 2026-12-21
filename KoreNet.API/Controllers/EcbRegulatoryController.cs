using KoreNet.API.Security;
using KoreNet.API.Services.Ecb;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/v1/ecb/regulatory")]
[Authorize]
public sealed class EcbRegulatoryController : ControllerBase
{
    private readonly IEcbRegulatoryService _service;

    public EcbRegulatoryController(IEcbRegulatoryService service)
    {
        _service = service;
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> Health(CancellationToken cancellationToken)
    {
        var status = await _service.GetCredentialStatusAsync(cancellationToken);
        return Ok(new
        {
            success = true,
            service = "ecb-regulatory-oversight",
            regulator = "European Central Bank",
            jurisdiction = "European Union / euro area",
            rails = new[] { "TARGET2/T2", "SEPA", "SWIFT", "wholesale-digital-euro-evidence" },
            status.ProductionConfigured,
            status.SandboxConfigured,
            status.RelationshipStatus,
            status.FoundingPartnerClaimActive,
            executionAuthority = false,
            timestampUtc = DateTime.UtcNow,
        });
    }

    [HttpGet("integration")]
    [AllowAnonymous]
    public IActionResult Integration() => Ok(new
    {
        success = true,
        organization = "European Central Bank",
        role = "REGULATOR",
        requestedDiscussion = "POTENTIAL_COLLABORATION_SUBJECT_TO_ECB_PROCESS_AND_EXECUTED_WRITTEN_AGREEMENT",
        relationshipStatus = "PROPOSED_COLLABORATION_COUNTERPARTY",
        foundingPartnerClaimActive = false,
        capabilities = new[]
        {
            "regulatory-evidence-submission",
            "submission-status",
            "TARGET2/T2-corridor-oversight",
            "SEPA-corridor-oversight",
            "wholesale-digital-euro-evidence",
        },
        prohibitions = new[]
        {
            "no-payment-execution",
            "no-settlement-approval",
            "no-ledger-mutation",
            "no-partnership-claim-without-executed-agreement",
            "no-authority-to-speak-for-bind-or-represent-the-ecb",
        },
        api = new
        {
            health = "/api/v1/ecb/regulatory/health",
            credentialsStatus = "/api/v1/ecb/regulatory/credentials/status",
            credentialsUpload = "/api/v1/ecb/regulatory/credentials",
            submitEvidence = "/api/v1/ecb/regulatory/submissions",
            submissionStatus = "/api/v1/ecb/regulatory/submissions/{submissionId}",
        },
        timestampUtc = DateTime.UtcNow,
    });

    [HttpGet("credentials/status")]
    [AllowAnonymous]
    public async Task<IActionResult> CredentialStatus(CancellationToken cancellationToken) =>
        Ok(new
        {
            success = true,
            status = await _service.GetCredentialStatusAsync(cancellationToken),
            confirmationPhrase = EcbRegulatoryService.ConfirmationPhrase,
        });

    [HttpPost("credentials")]
    [EcbRegulatoryCredentialAuthorize]
    public async Task<IActionResult> StoreCredentials(
        [FromBody] EcbCredentialStoreRequest request,
        CancellationToken cancellationToken)
    {
        request.CorrelationId ??= HttpContext.TraceIdentifier;
        var email = User?.FindFirst("email")?.Value
            ?? User?.FindFirst(System.Security.Claims.ClaimTypes.Email)?.Value;
        var result = await _service.StoreCredentialsAsync(request, email, cancellationToken);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("submissions")]
    [Authorize]
    public async Task<IActionResult> Submit(
        [FromBody] EcbRegulatorySubmissionRequest request,
        CancellationToken cancellationToken)
    {
        request.CorrelationId ??= HttpContext.TraceIdentifier;
        var result = await _service.SubmitAsync(request, cancellationToken);
        if (!result.Success)
        {
            return StatusCode(result.Transmitted ? StatusCodes.Status502BadGateway : StatusCodes.Status400BadRequest, result);
        }
        return Ok(result);
    }

    [HttpGet("submissions/{submissionId}")]
    [Authorize]
    public async Task<IActionResult> SubmissionStatus(
        string submissionId,
        [FromQuery] string? environment,
        CancellationToken cancellationToken)
    {
        var selected = EcbCredentialNames.Parse(environment);
        var result = await _service.GetSubmissionStatusAsync(submissionId, selected, cancellationToken);
        return result.Success ? Ok(result) : StatusCode(StatusCodes.Status502BadGateway, result);
    }
}
