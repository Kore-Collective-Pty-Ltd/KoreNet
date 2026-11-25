using KoreNet.API.Security;
using KoreNet.API.Services.AbnAmro;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// ABN AMRO ISO 20022 rails. Credential capture is fail-closed: an unconfigured rail
/// refuses to dispatch, and capture alone does not enable payments.
/// </summary>
[ApiController]
[Route("api/v1/abnamro/iso20022")]
[Authorize]
public class AbnAmroIso20022Controller : ControllerBase
{
    private readonly IAbnAmroApiService _apiService;
    private readonly IAbnAmroPortalCredentialsService _portalCredentials;

    public AbnAmroIso20022Controller(
        IAbnAmroApiService apiService,
        IAbnAmroPortalCredentialsService portalCredentials)
    {
        _apiService = apiService;
        _portalCredentials = portalCredentials;
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> Health(CancellationToken ct)
    {
        var status = await _portalCredentials.GetStatusAsync(ct);
        return Ok(new
        {
            success = true,
            service = "abnamro-iso20022",
            productionConfigured = status.FullyConfigured,
            sandboxConfigured = status.SandboxFullyConfigured,
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    [HttpGet("integration")]
    [AllowAnonymous]
    public IActionResult GetIntegrationPack() => Ok(new
    {
        success = true,
        bank = "ABN AMRO Bank N.V.",
        entities = new[]
        {
            new { code = "AAB", name = "ABN AMRO BANK N.V. (UK BRANCH)", bic = "FTSBGB2L", country = "GB" },
            new { code = "AAC1", name = "ABN AMRO CLEARING BANK N.V.", bic = "ABNCSGSG", country = "SG" },
            new { code = "AAC2", name = "ABN AMRO CLEARING BANK N.V., SINGAPORE BRANCH", bic = "FGCISGS1", country = "SG" },
        },
        channel = "Business Account Payment",
        messages = new[] { "pain.001.001.03", "pain.001.001.09" },
        api = new
        {
            health = "/api/v1/abnamro/iso20022/health",
            credentialsStatus = "/api/v1/abnamro/iso20022/credentials/status",
            credentialsUpload = "/api/v1/abnamro/iso20022/credentials",
            initiate = "/api/v1/abnamro/iso20022/initiate",
            paymentStatus = "/api/v1/abnamro/iso20022/payments/{paymentId}/status",
        },
        accountInformation = new
        {
            product = "Business Account Insight",
            basePath = "/api/v1/abnamro/account-information",
            health = "/api/v1/abnamro/account-information/health",
            credentialsStatus = "/api/v1/abnamro/account-information/credentials/status",
            credentialsUpload = "/api/v1/abnamro/account-information/credentials",
            details = "/api/v1/abnamro/account-information/accounts/{accountNumber}/details?rail={sandbox|production}",
            balances = "/api/v1/abnamro/account-information/accounts/{accountNumber}/balances?rail={sandbox|production}",
            activities = "/api/v1/abnamro/account-information/accounts/{accountNumber}/activities?rail={sandbox|production}",
            batchTransactions = "/api/v1/abnamro/account-information/accounts/{accountNumber}/batch-transactions/{batchTransactionId}?rail={sandbox|production}",
            paymentValidation = "/api/v1/abnamro/account-information/validation/payment-activity",
            directScopes = AbnAmroAccountInformationCredentialResolver.DirectScope,
            bankConnectionScopes =
                AbnAmroAccountInformationCredentialResolver.BankConnectionScope,
            bankResponseFormat = "application/json",
            nativeStatementFiles = false,
        },
        rails = new[] { "production", "sandbox" },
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
            uploadEndpoint = "/api/v1/abnamro/iso20022/credentials",
            confirmationPhrase = AbnAmroPortalCredentialsService.ConfirmationPhraseRequired,
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    [HttpPost("credentials")]
    [AbnAmroPortalCredentialAuthorize]
    public async Task<IActionResult> StoreCredentials(
        [FromBody] AbnAmroPortalCredentialsStoreRequest? request,
        CancellationToken ct)
    {
        request ??= new AbnAmroPortalCredentialsStoreRequest();
        if (string.IsNullOrWhiteSpace(request.CorrelationId))
        {
            request.CorrelationId = HttpContext.TraceIdentifier;
        }

        var email = User?.FindFirst("email")?.Value
            ?? User?.FindFirst(System.Security.Claims.ClaimTypes.Email)?.Value;

        var result = await _portalCredentials.StoreAsync(request, email, ct);
        if (!result.Success)
        {
            return BadRequest(new { success = false, result.CorrelationId, result.Rail, result.Message });
        }

        return Ok(new
        {
            success = true,
            result.CorrelationId,
            result.Rail,
            result.KeyVaultName,
            result.StoredSecretNames,
            result.Message,
            status = result.Status,
        });
    }

    [HttpPost("initiate")]
    [Authorize]
    public async Task<IActionResult> Initiate(
        [FromBody] AbnAmroIso20022InitiationRequest request,
        CancellationToken ct)
    {
        var result = await _apiService.InitiateAsync(request, ct);
        if (!result.Success)
        {
            return StatusCode(result.Transmitted ? StatusCodes.Status502BadGateway : StatusCodes.Status400BadRequest, result);
        }

        return Ok(result);
    }

    [HttpGet("payments/{paymentId}/status")]
    [Authorize]
    public async Task<IActionResult> PaymentStatus(
        string paymentId,
        [FromQuery] string? rail,
        CancellationToken ct)
    {
        var selectedRail = AbnAmroApiCredentialResolver.ParseRail(rail);
        var result = await _apiService.GetStatusAsync(paymentId, selectedRail, ct);
        return result.Success ? Ok(result) : StatusCode(StatusCodes.Status502BadGateway, result);
    }
}
