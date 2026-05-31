using KoreNet.API.Security;
using KoreNet.API.Services.Fnb;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// FNB rails portal at https://fnb.korenet.cloud ù integration metadata and Omega Ultra orchestration.
/// </summary>
[ApiController]
[Route("api/v1/fnb/portal")]
public class FnbRailsPortalController : ControllerBase
{
    private readonly IConfiguration _configuration;
    private readonly IFnbPortalOmegaUltraOrchestrator _portalOmegaUltra;
    private readonly IFnbPortalCredentialsService _portalCredentials;

    public FnbRailsPortalController(
        IConfiguration configuration,
        IFnbPortalOmegaUltraOrchestrator portalOmegaUltra,
        IFnbPortalCredentialsService portalCredentials)
    {
        _configuration = configuration;
        _portalOmegaUltra = portalOmegaUltra;
        _portalCredentials = portalCredentials;
    }

    [HttpGet("integration")]
    [AllowAnonymous]
    public IActionResult GetIntegrationPack() => Ok(BuildIntegrationPack());

    /// <summary>
    /// Credential upload status (no secret values).
    /// </summary>
    [HttpGet("credentials/status")]
    [AllowAnonymous]
    public async Task<IActionResult> CredentialsStatus(CancellationToken ct)
    {
        var status = await _portalCredentials.GetStatusAsync(ct);
        return Ok(new
        {
            success = true,
            status,
            uploadEndpoint = "/api/v1/fnb/portal/credentials",
            confirmationPhrase = FnbPortalCredentialsService.ConfirmationPhraseRequired,
            portalUi = "https://fnb.korenet.cloud/fnb-credentials",
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    /// <summary>
    /// Store FNB OAuth client credentials in Key Vault (gated by upload token or superadmin).
    /// </summary>
    [HttpPost("credentials")]
    [FnbPortalCredentialAuthorize]
    public async Task<IActionResult> StoreCredentials(
        [FromBody] FnbPortalCredentialsStoreRequest? request,
        CancellationToken ct)
    {
        request ??= new FnbPortalCredentialsStoreRequest();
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
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() =>
        Ok(new
        {
            status = "ok",
            portal = "https://fnb.korenet.cloud",
            service = "FnbRailsPortal",
            omegaUltra = "/api/v1/fnb/portal/omega-ultra/ecosystem",
        });

    /// <summary>
    /// FNB portal ? Omega Ultra: ENHANCE, INTEGRATE, CROSS_INTEGRATE, ORCHESTRATE (+ optional bank rail).
    /// </summary>
    [HttpPost("omega-ultra/ecosystem")]
    [HttpPost("omega-ultra/orchestrate")]
    [Authorize]
    public async Task<IActionResult> OrchestratePortalOmegaUltra(
        [FromBody] FnbPortalOmegaUltraRequest? request,
        CancellationToken ct = default)
    {
        request ??= new FnbPortalOmegaUltraRequest();
        var result = await _portalOmegaUltra.RunPortalEcosystemAsync(request, HttpContext, ct);
        if (!result.Success)
        {
            return StatusCode(502, new
            {
                success = false,
                status = "FNB_PORTAL_OMEGA_ULTRA_INCOMPLETE",
                result.CorrelationId,
                result.Portal,
                result.ApexGrade,
                result.Phases,
                result.Failures,
                result.Summary,
                omegaUltraEcosystem = result.OmegaUltraEcosystem,
            });
        }

        return Ok(new
        {
            success = true,
            status = "FNB_PORTAL_OMEGA_ULTRA_COMPLETE",
            result.CorrelationId,
            result.Portal,
            result.ApexGrade,
            result.Phases,
            result.Summary,
            omegaUltraEcosystem = result.OmegaUltraEcosystem,
            integrationPack = BuildIntegrationPack(),
            timestamp = DateTime.UtcNow.ToString("O"),
        });
    }

    [HttpGet("omega-ultra/status")]
    [AllowAnonymous]
    public IActionResult OmegaUltraStatus() =>
        Ok(new
        {
            portal = "https://fnb.korenet.cloud",
            tier = "FNB_PORTAL_OMEGA_ULTRA",
            phases = new[]
            {
                "FNB_PORTAL_ENHANCE",
                "FNB_PORTAL_INTEGRATE",
                "FNB_PORTAL_CROSS_INTEGRATE",
                "FNB_PORTAL_ORCHESTRATE",
                "FNB_BANK_RAIL_ISO20022",
            },
            omniFinalPhases = new[]
            {
                "ENHANCE", "ORCHESTRATE", "INTEGRATE", "CROSS_INTEGRATE", "VALIDATE", "MONITOR",
            },
            bankBridgeOmegaUltra = "https://api.korenet.cloud/api/v1/sovereign/bankbridge/omega-ultra/ecosystem",
            orchestrateEndpoint = "https://api.korenet.cloud/api/v1/fnb/portal/omega-ultra/ecosystem",
        });

    private object BuildIntegrationPack()
    {
        var portalBase = "https://fnb.korenet.cloud";
        var apiBase = "https://api.korenet.cloud";
        var edgeBase = _configuration["FnbApi:EdgeBaseUrl"]
            ?? _configuration["FnbApi__EdgeBaseUrl"]
            ?? "https://fnb.edge.korenet.cloud";
        var fnbApiBase = _configuration["FnbApi:BaseUrl"]
            ?? _configuration["FnbApi__BaseUrl"]
            ?? "https://api.fnb.co.za";

        return new
        {
            portal = portalBase,
            purpose = "FNB sovereign payment rails ù operator portal, Omega Ultra orchestration, and bank integration reference",
            bank = new
            {
                bic = "FIRNZAJJ",
                name = "First National Bank",
                jurisdiction = "ZA",
            },
            korenet = new
            {
                operatorPortal = portalBase,
                apiBase,
                openBanking = "https://openbanking.korenet.cloud",
                regionalEdge = edgeBase,
            },
            omegaUltra = new
            {
                tier = "SOVEREIGN_OMEGA_ULTRA",
                portalOrchestrate = $"{apiBase}/api/v1/fnb/portal/omega-ultra/ecosystem",
                bankBridgeEcosystem = $"{apiBase}/api/v1/sovereign/bankbridge/omega-ultra/ecosystem",
                dashboard = $"{apiBase}/api/omega-ultra/dashboard",
                status = $"{apiBase}/api/v1/fnb/portal/omega-ultra/status",
                phases = new
                {
                    portal = new[] { "FNB_PORTAL_ENHANCE", "FNB_PORTAL_INTEGRATE", "FNB_PORTAL_CROSS_INTEGRATE", "FNB_PORTAL_ORCHESTRATE" },
                    omniFinal = new[] { "ENHANCE", "ORCHESTRATE", "INTEGRATE", "CROSS_INTEGRATE", "VALIDATE", "MONITOR" },
                    sovereignStack = new[] { "SOVEREIGN_STACK_ORCHESTRATE_ALL", "UNIFY_ORCHESTRATE_INTEGRATE_ALL", "BANKBRIDGE_FULL_RETRIEVE" },
                },
                defaultTreasury = new
                {
                    senderAccount = "62792142095",
                    beneficiaryAccount = "63143136273",
                    currency = "ZAR",
                    amount = 10000m,
                },
            },
            oauth = new
            {
                note = "FNB issues client_id and client_secret via FNB Integration Channel. KoreNet stores them in Key Vault only.",
                fnbTokenUrl = $"{fnbApiBase.TrimEnd('/')}/auth/oauth2/token",
                grantType = "client_credentials",
                scope = _configuration["FnbApi:Iso20022Scope"]
                    ?? _configuration["FnbApi__Iso20022Scope"]
                    ?? "cross_border_payment iso20022",
                kvSecretNames = new[] { "FNB-CLIENT-ID", "FNB-CLIENT-SECRET", "FNB-API-BASE-URL" },
                k8sFallbackKeys = new[] { "bank-fnb-client-id", "bank-fnb-client-secret" },
                fnbRegistrationLinks = new[]
                {
                    "https://www.fnb.co.za/integration-channel/index.html",
                    "https://www.fnb.co.za/api/index.html",
                },
            },
            iso20022 = new
            {
                initiate = $"{apiBase}/api/v1/fnb/iso20022/initiate",
                dispatch = $"{apiBase}/api/v1/fnb/iso20022/4one7/dispatch",
                ackLookup = $"{apiBase}/api/v1/fnb/iso20022/acks/{{uetr}}",
                pain001Path = _configuration["FnbApi:Iso20022InitiatePath"]
                    ?? _configuration["FnbApi__Iso20022InitiatePath"]
                    ?? "/v1/payments/cross-border/iso20022/pain001",
            },
            webhooks = new
            {
                pain002 = $"{apiBase}/api/v1/fnb/iso20022/inbound/pain002",
                pacs002 = $"{apiBase}/api/v1/fnb/iso20022/inbound/pacs002",
                header = "X-FNB-Webhook-Secret",
            },
            domesticRails = new
            {
                pacs008 = $"{apiBase}/api/v1/pasa/pacs008",
                rtcSubmit = $"{apiBase}/api/v1/rtc/submit",
                paymentsInitiate = $"{apiBase}/api/v1/payments/initiate",
            },
            sovereignStack = new
            {
                overrideStatus = $"{apiBase}/api/v1/orchestrator/global/sovereign-override/status",
                envFlags = new[]
                {
                    "FOURONE7_REQUIRE_SOVEREIGN_STACK=1",
                    "FnbApi__UseSovereignStack=true",
                    "KORENET_SOVEREIGN_STACK_OVERRIDE=1",
                },
            },
            credentials = new
            {
                status = $"{apiBase}/api/v1/fnb/portal/credentials/status",
                upload = $"{apiBase}/api/v1/fnb/portal/credentials",
                portalUi = $"{portalBase}/fnb-credentials",
                confirmationPhrase = FnbPortalCredentialsService.ConfirmationPhraseRequired,
            },
            ui = new
            {
                portalHome = portalBase,
                integrationPage = $"{portalBase}/integration",
                credentialsPage = $"{portalBase}/fnb-credentials",
                omegaUltraPage = $"{portalBase}/omega-ultra",
                railsPage = $"{portalBase}/rails",
            },
            correlationId = HttpContext.TraceIdentifier,
            timestamp = DateTime.UtcNow.ToString("O"),
        };
    }
}
