using KoreNet.API.Security;
using KoreNet.API.Services.StandardBank;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Standard Bank H2H rails at https://standardbank.edge.korenet.cloud - Omega Ultra orchestration.
/// </summary>
[ApiController]
[Route("api/v1/standardbank/h2h")]
[Authorize]
public class StandardBankH2HController : ControllerBase
{
    private readonly IConfiguration _configuration;
    private readonly IStandardBankH2HOmegaUltraOrchestrator _omegaUltra;
    private readonly IStandardBankPortalCredentialsService _portalCredentials;

    public StandardBankH2HController(
        IConfiguration configuration,
        IStandardBankH2HOmegaUltraOrchestrator omegaUltra,
        IStandardBankPortalCredentialsService portalCredentials)
    {
        _configuration = configuration;
        _omegaUltra = omegaUltra;
        _portalCredentials = portalCredentials;
    }
    [HttpGet("integration")]
    [AllowAnonymous]
    public IActionResult GetIntegrationPack() => Ok(new
    {
        success = true,
        bank = "Standard Bank of South Africa",
        bic = "SBZAZAJJ",
        branch = "051001",
        channel = "HOST_TO_HOST",
        portal = "https://standardbank.korenet.cloud",
        api = new
        {
            initiate = "/api/v1/standardbank/iso20022/initiate",
            dispatch4one7 = "/api/v1/standardbank/iso20022/4one7/dispatch",
            liquidityBatch = "/api/v1/standardbank/iso20022/h2h/liquidity-batch",
            omegaUltra = "/api/v1/standardbank/h2h/omega-ultra/ecosystem",
        },
        env = new
        {
            liveFlag = "STANDARD_BANK_ISO20022_LIVE",
            dispatchChannel = "STANDARD_BANK_H2H",
        },
        timestamp = DateTime.UtcNow.ToString("O"),
    });

    [HttpGet("credentials/status")]
    [AllowAnonymous]
    public async Task<IActionResult> CredentialsStatus(CancellationToken ct)
    {
        var status = await _portalCredentials.GetStatusAsync(ct);
        return Ok(new
        {
            success = true,
            status,
            uploadEndpoint = "/api/v1/standardbank/h2h/credentials",
            confirmationPhrase = StandardBankPortalCredentialsService.ConfirmationPhraseRequired,
            portalUi = "https://standardbank.korenet.cloud/h2h-credentials",
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    [HttpPost("credentials")]
    [StandardBankPortalCredentialAuthorize]
    public async Task<IActionResult> StoreCredentials(
        [FromBody] StandardBankPortalCredentialsStoreRequest? request,
        CancellationToken ct)
    {
        request ??= new StandardBankPortalCredentialsStoreRequest();
        if (string.IsNullOrWhiteSpace(request.CorrelationId))
        {
            request.CorrelationId = HttpContext.TraceIdentifier;
        }

        var email = User?.FindFirst("email")?.Value
            ?? User?.FindFirst(System.Security.Claims.ClaimTypes.Email)?.Value;

        var result = await _portalCredentials.StoreAsync(request, email, ct);
        if (!result.Success)
        {
            return BadRequest(new { success = false, result.CorrelationId, result.Message });
        }

        return Ok(new
        {
            success = true,
            result.CorrelationId,
            result.KeyVaultName,
            result.StoredSecretNames,
            result.Message,
            status = result.Status,
        });
    }

    [HttpPost("omega-ultra/ecosystem")]
    [Authorize]
    public async Task<IActionResult> OrchestrateEcosystem(
        [FromBody] StandardBankH2HOmegaUltraRequest? request,
        CancellationToken ct = default)
    {
        request ??= new StandardBankH2HOmegaUltraRequest();
        var result = await _omegaUltra.RunH2HEcosystemAsync(request, HttpContext, ct);
        if (!result.Success)
        {
            return StatusCode(422, new
            {
                success = false,
                correlationId = result.CorrelationId,
                failures = result.Failures,
                phases = result.Phases,
            });
        }

        return Ok(new
        {
            success = true,
            apexGrade = result.ApexGrade,
            correlationId = result.CorrelationId,
            phases = result.Phases,
            summary = result.Summary,
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() => Ok(new
    {
        success = true,
        service = "StandardBankH2H",
        tier = "STANDARD_BANK_H2H_OMEGA_ULTRA",
        edge = _configuration["StandardBankApi:EdgeBaseUrl"] ?? "https://standardbank.edge.korenet.cloud",
    });
}
