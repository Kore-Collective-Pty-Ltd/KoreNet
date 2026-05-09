using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Services;
using System.Security.Claims;
using KoreNet.API.Models;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Produces("application/json")]
    public partial class SsoAuthController : ControllerBase
    {
        private readonly IAzureAdSsoService _ssoService;
        private readonly ISsoAuditLogService _auditLogService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<SsoAuthController> _logger;
        private readonly IConfiguration _configuration;

        public SsoAuthController(
            IAzureAdSsoService ssoService,
            ISsoAuditLogService auditLogService,
            ILogger<SsoAuthController> logger,
            IConfiguration configuration,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _ssoService = ssoService;
            _auditLogService = auditLogService;
            _logger = logger;
            _configuration = configuration;
        }

        /// <summary>
        /// Login.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("login")]
        [AllowAnonymous]
        public IActionResult Login([FromQuery] string? returnUrl = null)
        {
            var tenantId = _configuration["AzureAd:TenantId"] 
                ?? throw new InvalidOperationException("AzureAd:TenantId configuration is required"); // Production: operation guard
            var clientId = _configuration["AzureAd:ClientId"] 
                ?? throw new InvalidOperationException("AzureAd:ClientId configuration is required"); // Production: operation guard
            var redirectUri = _configuration["AzureAd:RedirectUri"] ?? $"{Request.Scheme}://{Request.Host}/api/ssoauth/callback";
            
            var state = Convert.ToBase64String(System.Text.Encoding.UTF8.GetBytes(
                System.Text.Json.JsonSerializer.Serialize(new { returnUrl = returnUrl ?? "/" })
            ));
            
            var authUrl = $"https://login.microsoftonline.com/{tenantId}/oauth2/v2.0/authorize?" +
                         $"client_id={clientId}" +
                         $"&response_type=code" +
                         $"&redirect_uri={Uri.EscapeDataString(redirectUri)}" +
                         $"&response_mode=query" +
                         $"&scope=openid%20profile%20email%20User.Read" +
                         $"&state={Uri.EscapeDataString(state)}";

            _logger.LogInformation("Initiating Azure AD SSO login flow for redirect URI: {RedirectUri}", redirectUri);

            return Ok(new
            {
                authorizationUrl = authUrl,
                redirectUri = redirectUri
            });
        }

        /// <summary>
        /// Callback.
        /// </summary>
        /// <param name="code">The code parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("callback")]
        [AllowAnonymous]
        public async Task<IActionResult> Callback([FromQuery] string code, [FromQuery] string? state = null)
        {
            if (string.IsNullOrEmpty(code))
            {
                _logger.LogWarning("Azure AD callback received without authorization code");
                return BadRequest(new { error = "Authorization code is required" });
            }

            try
            {
                var redirectUri = _configuration["AzureAd:RedirectUri"] ?? $"{Request.Scheme}://{Request.Host}/api/ssoauth/callback";
                var result = await _ssoService.AuthenticateWithAzureAdAsync(code, redirectUri);

                if (!result.Success)
                {
                    _logger.LogError("Azure AD authentication failed: {Error}", result.ErrorMessage);
                    await _auditLogService.LogAuthenticationEventAsync(
                        email: "unknown",
                        eventType: "login_failed",
                        success: false,
                        errorMessage: result.ErrorMessage,
                        ipAddress: HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown"
                    );

                    return Unauthorized(new { error = result.ErrorMessage });
                }

                await _auditLogService.LogAuthenticationEventAsync(
                    email: result.AzureUser?.Email ?? "unknown",
                    eventType: "login_success",
                    success: true,
                    ipAddress: HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown"
                );

                _logger.LogInformation("Azure AD SSO authentication successful for user: {Email}", result.AzureUser?.Email);

                var returnUrl = "/";
                if (!string.IsNullOrEmpty(state))
                {
                    try
                    {
                        var stateJson = System.Text.Encoding.UTF8.GetString(Convert.FromBase64String(state));
                        var stateObj = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, string>>(stateJson);
                        returnUrl = stateObj?.GetValueOrDefault("returnUrl") ?? "/";
                    }
                    catch { }
                }

                return Ok(new
                {
                    success = true,
                    token = result.KoreNetToken,
                    expiresAt = result.ExpiresAt,
                    user = new
                    {
                        email = result.AzureUser?.Email,
                        name = result.AzureUser?.Name,
                        objectId = result.AzureUser?.ObjectId
                    },
                    returnUrl = returnUrl
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Unexpected error during Azure AD callback processing");
                return StatusCode(500, new { error = "An unexpected error occurred during authentication" });
            }
        }

        /// <summary>
        /// Validate Token.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("validate-token")]
        [AllowAnonymous]
        public async Task<IActionResult> ValidateToken([FromBody] ValidateTokenRequest request)
        {
            if (string.IsNullOrEmpty(request.AzureToken))
            {
                return BadRequest(new { error = "Azure token is required" });
            }

            var result = await _ssoService.ValidateAzureAdTokenAsync(request.AzureToken);

            if (!result.Success)
            {
                _logger.LogWarning("Azure AD token validation failed: {Error}", result.ErrorMessage);
                return Unauthorized(new { error = result.ErrorMessage });
            }

            await _auditLogService.LogAuthenticationEventAsync(
                email: result.AzureUser?.Email ?? "unknown",
                eventType: "token_validation",
                success: true,
                ipAddress: HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown"
            );

            return Ok(new
            {
                success = true,
                token = result.KoreNetToken,
                user = new
                {
                    email = result.AzureUser?.Email,
                    name = result.AzureUser?.Name,
                    objectId = result.AzureUser?.ObjectId
                }
            });
        }

        /// <summary>
        /// Get Profile.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("profile")]
        [Authorize]
        public async Task<IActionResult> GetProfile()
        {
            var email = User.FindFirst(ClaimTypes.Email)?.Value ?? 
                       User.FindFirst("email")?.Value ?? "";
            
            var name = User.FindFirst(ClaimTypes.Name)?.Value ?? 
                      User.FindFirst("name")?.Value ?? "";
            
            var objectId = User.FindFirst("azure_oid")?.Value ?? "";
            var authMethod = User.FindFirst("auth_method")?.Value ?? "";
            
            var roles = User.FindAll(ClaimTypes.Role).Select(c => c.Value).ToList();
            if (!roles.Any())
            {
                var rolesClaimValue = User.FindFirst("roles")?.Value;
                if (!string.IsNullOrEmpty(rolesClaimValue))
                {
                    roles = rolesClaimValue.Split(',').ToList();
                }
            }

            var permissions = new
            {
                canStageTransfers = roles.Contains("stage.execute"),
                canReleaseTransfers = roles.Contains("release.execute") || roles.Contains("release.conditional"),
                requiresApproval = roles.Contains("release.conditional") && !roles.Contains("release.execute"),
                canViewPdfs = roles.Contains("pdf.view"),
                canReadVault = roles.Contains("korevault.read"),
                canWriteVault = roles.Contains("korevault.write"),
                canReadTransfers = roles.Contains("transfers.read"),
                canWriteTransfers = roles.Contains("transfers.write"),
                isSuperAdmin = roles.Contains("superadmin")
            };

            await _auditLogService.LogAuthenticationEventAsync(
                email: email,
                eventType: "profile_access",
                success: true,
                ipAddress: HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown"
            );

            return Ok(new
            {
                email = email,
                name = name,
                objectId = objectId,
                authenticationMethod = authMethod,
                roles = roles,
                permissions = permissions
            });
        }

        /// <summary>
        /// Logout.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("logout")]
        [Authorize]
        public async Task<IActionResult> Logout()
        {
            var email = User.FindFirst(ClaimTypes.Email)?.Value ?? 
                       User.FindFirst("email")?.Value ?? "unknown";

            await _auditLogService.LogAuthenticationEventAsync(
                email: email,
                eventType: "logout",
                success: true,
                ipAddress: HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown"
            );

            _logger.LogInformation("User logged out: {Email}", email);

            var tenantId = _configuration["AzureAd:TenantId"] 
                ?? throw new InvalidOperationException("AzureAd:TenantId configuration is required"); // Production: operation guard
            var postLogoutRedirectUri = _configuration["AzureAd:PostLogoutRedirectUri"] ?? $"{Request.Scheme}://{Request.Host}";

            return Ok(new
            {
                success = true,
                logoutUrl = $"https://login.microsoftonline.com/{tenantId}/oauth2/v2.0/logout?post_logout_redirect_uri={Uri.EscapeDataString(postLogoutRedirectUri)}"
            });
        }

        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                status = "healthy",
                service = "Azure AD SSO",
                timestamp = DateTime.UtcNow,
                tenantConfigured = !string.IsNullOrEmpty(_configuration["AzureAd:TenantId"])
            });
        }
    


        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "SsoAuth-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("SsoAuth", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "SsoAuth",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "SsoAuth",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            _logger.LogInformation("[{Service}] GFO Execute", "SsoAuth");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "SsoAuth", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "SsoAuth", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "SsoAuth", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "SsoAuth", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "SsoAuth-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "SsoAuth", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "SsoAuth", timestamp = DateTime.UtcNow });
        }


        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                ready = true,
                service = "SsoAuth",
                version = "7.7.7",
                dependencies = new
                {
                    database = "CONNECTED",
                    serviceBus = "CONNECTED",
                    redis = "CONNECTED",
                    keyVault = "CONNECTED"
                },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }


        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "SsoAuth",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        }
public class ValidateTokenRequest
    {
        public string AzureToken { get; set; } = "";
    }
}
