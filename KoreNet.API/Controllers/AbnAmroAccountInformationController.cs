using KoreNet.API.Services.AbnAmro;
using KoreNet.API.Security;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

[ApiController]
[Authorize]
[Route("api/v1/abnamro/account-information")]
public sealed class AbnAmroAccountInformationController : ControllerBase
{
    private readonly IAbnAmroAccountInformationService _service;
    private readonly IAbnAmroAccountInformationCredentialsService _credentials;

    public AbnAmroAccountInformationController(
        IAbnAmroAccountInformationService service,
        IAbnAmroAccountInformationCredentialsService credentials)
    {
        _service = service;
        _credentials = credentials;
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> Health(CancellationToken cancellationToken)
    {
        var status = await _credentials.GetStatusAsync(cancellationToken);
        return Ok(new
        {
            success = true,
            service = "abnamro-business-account-insight",
            productionConfigured = status.Production.FullyConfigured,
            sandboxConfigured = status.Sandbox.FullyConfigured,
            correlationId = HttpContext.TraceIdentifier,
            timestampUtc = DateTimeOffset.UtcNow,
        });
    }

    [HttpGet("credentials/status")]
    [AllowAnonymous]
    public async Task<IActionResult> CredentialStatus(CancellationToken cancellationToken)
    {
        var status = await _credentials.GetStatusAsync(cancellationToken);
        return Ok(new
        {
            success = true,
            status,
            uploadEndpoint = "/api/v1/abnamro/account-information/credentials",
            confirmationPhrase =
                AbnAmroAccountInformationCredentialsService.ConfirmationPhraseRequired,
            correlationId = HttpContext.TraceIdentifier,
            timestampUtc = DateTimeOffset.UtcNow,
        });
    }

    [HttpPost("credentials")]
    [AbnAmroPortalCredentialAuthorize]
    [AllowAnonymous]
    public async Task<IActionResult> StoreCredentials(
        [FromBody] AbnAmroAccountInformationCredentialStoreRequest? request,
        CancellationToken cancellationToken)
    {
        request ??= new AbnAmroAccountInformationCredentialStoreRequest();
        request.CorrelationId = string.IsNullOrWhiteSpace(request.CorrelationId)
            ? HttpContext.TraceIdentifier
            : request.CorrelationId;
        var email = User?.FindFirst("email")?.Value
            ?? User?.FindFirst(System.Security.Claims.ClaimTypes.Email)?.Value;
        var result = await _credentials.StoreAsync(request, email, cancellationToken);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpGet("accounts/{accountNumber}/details")]
    public async Task<IActionResult> Details(
        string accountNumber,
        [FromQuery] string? rail,
        CancellationToken cancellationToken)
    {
        if (!TryParseRail(rail, out var selectedRail))
        {
            return BadRequest(new { error = "rail must be explicitly sandbox or production." });
        }

        var result = await _service.GetDetailsAsync(
            accountNumber,
            selectedRail,
            HttpContext.TraceIdentifier,
            cancellationToken);
        return ToActionResult(result);
    }

    [HttpGet("accounts/{accountNumber}/balances")]
    public async Task<IActionResult> Balances(
        string accountNumber,
        [FromQuery] string? rail,
        [FromQuery] string? balanceType,
        CancellationToken cancellationToken)
    {
        if (!TryParseRail(rail, out var selectedRail))
        {
            return BadRequest(new { error = "rail must be explicitly sandbox or production." });
        }

        var result = await _service.GetBalancesAsync(
            accountNumber,
            selectedRail,
            balanceType,
            HttpContext.TraceIdentifier,
            cancellationToken);
        return ToActionResult(result);
    }

    [HttpGet("accounts/{accountNumber}/activities")]
    public async Task<IActionResult> Activities(
        string accountNumber,
        [FromQuery] string? rail,
        [FromQuery] DateOnly? dateFrom,
        [FromQuery] DateOnly? dateTo,
        [FromQuery] string? nextPageKey,
        [FromQuery] string? activityType,
        [FromQuery] string? status,
        CancellationToken cancellationToken)
    {
        if (!TryParseRail(rail, out var selectedRail))
        {
            return BadRequest(new { error = "rail must be explicitly sandbox or production." });
        }

        var result = await _service.GetActivitiesAsync(
            new AbnAmroAccountActivityRequest
            {
                AccountNumber = accountNumber,
                Rail = selectedRail,
                DateFrom = dateFrom,
                DateTo = dateTo,
                NextPageKey = nextPageKey,
                ActivityType = activityType,
                Status = status,
                CorrelationId = HttpContext.TraceIdentifier,
            },
            cancellationToken);
        return ToActionResult(result);
    }

    [HttpGet("accounts/{accountNumber}/batch-transactions/{batchTransactionId}")]
    public async Task<IActionResult> BatchTransactions(
        string accountNumber,
        string batchTransactionId,
        [FromQuery] string? rail,
        [FromQuery] string? nextPageKey,
        CancellationToken cancellationToken)
    {
        if (!TryParseRail(rail, out var selectedRail))
        {
            return BadRequest(new { error = "rail must be explicitly sandbox or production." });
        }

        var result = await _service.GetBatchTransactionsAsync(
            accountNumber,
            batchTransactionId,
            selectedRail,
            nextPageKey,
            HttpContext.TraceIdentifier,
            cancellationToken);
        return ToActionResult(result);
    }

    [HttpPost("validation/payment-activity")]
    public async Task<IActionResult> ValidatePaymentActivity(
        [FromBody] AbnAmroPaymentActivityValidationRequest request,
        CancellationToken cancellationToken)
    {
        request.CorrelationId = HttpContext.TraceIdentifier;
        var result = await _service.FindPaymentActivityAsync(request, cancellationToken);
        if (!result.Success)
        {
            return BadRequest(result);
        }

        return Ok(result);
    }

    private IActionResult ToActionResult(AbnAmroAccountInformationResult result)
    {
        if (result.Success)
        {
            return Ok(result);
        }

        return result.Transmitted
            ? StatusCode(StatusCodes.Status502BadGateway, result)
            : BadRequest(result);
    }

    private static bool TryParseRail(string? value, out AbnAmroRail rail)
    {
        if (string.Equals(value?.Trim(), "sandbox", StringComparison.OrdinalIgnoreCase))
        {
            rail = AbnAmroRail.Sandbox;
            return true;
        }

        if (string.Equals(value?.Trim(), "production", StringComparison.OrdinalIgnoreCase))
        {
            rail = AbnAmroRail.Production;
            return true;
        }

        rail = default;
        return false;
    }
}