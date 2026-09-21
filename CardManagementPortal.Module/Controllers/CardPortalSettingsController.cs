using System.Net.Http.Headers;
using System.Text.Json;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace CardManagementPortal.Module.Controllers;

[ApiController]
[Authorize]
[Route("api/bff")]
public sealed class CardPortalSettingsController : ControllerBase
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ILogger<CardPortalSettingsController> _logger;

    public CardPortalSettingsController(
        IHttpClientFactory httpClientFactory,
        ILogger<CardPortalSettingsController> logger)
    {
        _httpClientFactory = httpClientFactory;
        _logger = logger;
    }

    [HttpGet("cards/{cardId}/settings")]
    public IActionResult GetCardSettings(string cardId) =>
        AdapterRequired("KoreCardAPI", "card-settings", cardId);

    [HttpGet("banks/{accountId}/settings")]
    public IActionResult GetBankAccountSettings(string accountId) =>
        AdapterRequired("KoreNetAPI", "bank-account-settings", accountId);

    [HttpGet("crypto/{walletId}/settings")]
    public IActionResult GetCryptoWalletSettings(string walletId) =>
        AdapterRequired("KoreVaultAPI", "crypto-wallet-settings", walletId);

    [HttpGet("payments/settings")]
    public IActionResult GetPaymentSettings() =>
        AdapterRequired("PaymentsAPI", "payment-settings");

    [HttpGet("orchestration/settings")]
    public IActionResult GetOrchestrationSettings() =>
        AdapterRequired("KoreOrchestratorAPI", "orchestration-settings");

    [HttpPost("cardportal-orchestration/execute")]
    public IActionResult ExecuteLegacyOrchestration() => StatusCode(
        StatusCodes.Status410Gone,
        new
        {
            error = "LEGACY_ROUTE_RETIRED",
            replacement = "/api/bff/orchestration/execute"
        });

    [HttpGet("passport/omniversal")]
    public async Task<IActionResult> GetOmniversalPassport(CancellationToken cancellationToken)
    {
        var userEmail = GetEmailFromClaims();
        if (string.IsNullOrWhiteSpace(userEmail))
        {
            return Unauthorized(new { error = "USER_IDENTITY_REQUIRED" });
        }

        try
        {
            var escapedEmail = Uri.EscapeDataString(userEmail);
            var identityClient = CreateAuthenticatedClient("KoreIDAPI");
            var sovereignClient = CreateAuthenticatedClient("KoreNationAPI");
            using var identityResponse = await identityClient.GetAsync(
                $"/api/identity/{escapedEmail}", cancellationToken);
            using var sovereignResponse = await sovereignClient.GetAsync(
                $"/api/sovereign/status/{escapedEmail}", cancellationToken);

            if (!identityResponse.IsSuccessStatusCode || !sovereignResponse.IsSuccessStatusCode)
            {
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new
                {
                    error = "PASSPORT_SOURCES_UNAVAILABLE",
                    identityStatus = (int)identityResponse.StatusCode,
                    sovereignStatus = (int)sovereignResponse.StatusCode
                });
            }

            var identityContent = await identityResponse.Content.ReadAsStringAsync(cancellationToken);
            var sovereignContent = await sovereignResponse.Content.ReadAsStringAsync(cancellationToken);
            using var identityDocument = JsonDocument.Parse(identityContent);
            using var sovereignDocument = JsonDocument.Parse(sovereignContent);

            return Ok(new
            {
                holderKoreId = userEmail,
                identity = identityDocument.RootElement.Clone(),
                sovereign = sovereignDocument.RootElement.Clone(),
                sources = new[] { "KoreIDAPI", "KoreNationAPI" }
            });
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
        {
            _logger.LogError(ex, "Passport source retrieval failed for authenticated caller");
            return StatusCode(
                StatusCodes.Status503ServiceUnavailable,
                new { error = "PASSPORT_SOURCES_UNAVAILABLE" });
        }
    }

    private ObjectResult AdapterRequired(string source, string capability, string? resourceId = null) =>
        StatusCode(
            StatusCodes.Status503ServiceUnavailable,
            new
            {
                error = "INTEGRATION_ADAPTER_REQUIRED",
                source,
                capability,
                resourceId
            });

    private HttpClient CreateAuthenticatedClient(string clientName)
    {
        var client = _httpClientFactory.CreateClient(clientName);
        var authHeader = HttpContext.Request.Headers.Authorization.ToString();
        if (AuthenticationHeaderValue.TryParse(authHeader, out var headerValue))
        {
            client.DefaultRequestHeaders.Authorization = headerValue;
        }

        return client;
    }

    private string? GetEmailFromClaims()
    {
        var claimTypes = new[]
        {
            "email",
            System.Security.Claims.ClaimTypes.Email,
            "preferred_username",
            "upn"
        };

        return claimTypes
            .Select(type => User.Claims.FirstOrDefault(claim => claim.Type == type)?.Value)
            .FirstOrDefault(value => !string.IsNullOrWhiteSpace(value) && value.Contains('@'));
    }
}
