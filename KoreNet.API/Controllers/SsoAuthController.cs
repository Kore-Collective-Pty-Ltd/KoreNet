using Common.Fabric.Configuration;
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
        private readonly IAuthServiceHealthProbe _healthProbe;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<SsoAuthController> _logger;
        private readonly IConfiguration _configuration;

        public SsoAuthController(
            IAzureAdSsoService ssoService,
            ISsoAuditLogService auditLogService,
            IAuthServiceHealthProbe healthProbe,
            ILogger<SsoAuthController> logger,
            IConfiguration configuration,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _ssoService = ssoService;
            _auditLogService = auditLogService;
            _healthProbe = healthProbe;
            _logger = logger;
            _configuration = configuration;
        }
        /// <summary>
        /// Login.
        /// </summary>
        [HttpGet("login")]
        [AllowAnonymous]
        public IActionResult Login([FromQuery] string? returnUrl = null)
        {
            try
            {
                var tenantId = EntraSecretResolver.ResolveTenantId(_configuration);
                if (string.IsNullOrEmpty(tenantId))
                {
                    _logger.LogError("SSO login rejected: Entra tenant id not configured");
                    return StatusCode(503, new
                    {
                        success = false,
                        error = "sso_not_configured",
                        message = "M365 login tenant id not configured (MicrosoftGraph-TenantId / GRAPH_TENANT_ID)."
                    });
                }

                var clientId = EntraSecretResolver.ResolveClientId(_configuration);
                if (string.IsNullOrEmpty(clientId))
                {
                    _logger.LogError("SSO login rejected: Entra client id not configured");
                    return StatusCode(503, new
                    {
                        success = false,
                        error = "sso_not_configured",
                        message = "M365 login client id not configured (MicrosoftGraph-ClientId / GRAPH_CLIENT_ID)."
                    });
                }

                var redirectUri = _configuration["AzureAd:RedirectUri"]
                    ?? $"{Request.Scheme}://{Request.Host}/api/ssoauth/callback";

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
                    redirectUri
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initiate SSO login");
                return StatusCode(500, new { success = false, error = "login_init_failed", message = "Unable to initiate SSO login." });
            }
        }
        /// <summary>
        /// Callback.
        /// </summary>
        [HttpGet("callback")]
        [AllowAnonymous]
        public async Task<IActionResult> Callback([FromQuery] string code, [FromQuery] string? state = null)
        {
            if (string.IsNullOrEmpty(code))
            {
                _logger.LogWarning("Azure AD callback received without authorization code");
                return BadRequest(new { success = false, error = "authorization_code_required", message = "Authorization code is required" });
            }

            try
            {
                var redirectUri = _configuration["AzureAd:RedirectUri"]
                    ?? $"{Request.Scheme}://{Request.Host}/api/ssoauth/callback";
                var result = await _ssoService.AuthenticateWithAzureAdAsync(code, redirectUri);

                if (!result.Success)
                {
                    _logger.LogError("Azure AD authentication failed: {Error}", result.ErrorMessage);
                    await SafeAuditAsync("unknown", "login_failed", false, result.ErrorMessage);

                    return Unauthorized(new { success = false, error = result.ErrorMessage ?? "authentication_failed" });
                }

                await SafeAuditAsync(
                    result.AzureUser?.Email ?? "unknown",
                    "login_success",
                    true);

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
                    catch (Exception stateEx)
                    {
                        _logger.LogWarning(stateEx, "Failed to parse SSO state parameter; using default return URL");
                    }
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
                    returnUrl
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Unexpected error during Azure AD callback processing");
                await SafeAuditAsync("unknown", "login_error", false, ex.Message);
                return StatusCode(500, new { success = false, error = "callback_processing_failed", message = "An unexpected error occurred during authentication" });
            }
        }
        /// <summary>
        /// Validate Token.
        /// </summary>
        [HttpPost("validate-token")]
        [AllowAnonymous]
        public async Task<IActionResult> ValidateToken([FromBody] ValidateTokenRequest request)
        {
            if (string.IsNullOrEmpty(request.AzureToken))
            {
                return BadRequest(new { success = false, error = "azure_token_required", message = "Azure token is required" });
            }

            try
            {
                var result = await _ssoService.ValidateAzureAdTokenAsync(request.AzureToken);

                if (!result.Success)
                {
                    _logger.LogWarning("Azure AD token validation failed: {Error}", result.ErrorMessage);
                    return Unauthorized(new { success = false, error = result.ErrorMessage ?? "token_validation_failed" });
                }

                await SafeAuditAsync(
                    result.AzureUser?.Email ?? "unknown",
                    "token_validation",
                    true);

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
            catch (Exception ex)
            {
                _logger.LogError(ex, "Unexpected error during Azure AD token validation");
                return StatusCode(500, new { success = false, error = "token_validation_error", message = "Token validation failed unexpectedly" });
            }
        }
        /// <summary>
        /// Get Profile.
        /// </summary>
        [HttpGet("profile")]
        [Authorize]
        public async Task<IActionResult> GetProfile()
        {
            try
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

                await SafeAuditAsync(email, "profile_access", true);

                return Ok(new
                {
                    email,
                    name,
                    objectId,
                    authenticationMethod = authMethod,
                    roles,
                    permissions
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve SSO profile");
                return StatusCode(500, new { success = false, error = "profile_retrieval_failed" });
            }
        }
        /// <summary>
        /// Logout.
        /// </summary>
        [HttpPost("logout")]
        [Authorize]
        public async Task<IActionResult> Logout()
        {
            try
            {
                var email = User.FindFirst(ClaimTypes.Email)?.Value ??
                           User.FindFirst("email")?.Value ?? "unknown";

                await SafeAuditAsync(email, "logout", true);

                _logger.LogInformation("User logged out: {Email}", email);

                var tenantId = EntraSecretResolver.ResolveTenantId(_configuration);
                if (string.IsNullOrEmpty(tenantId))
                {
                    return Ok(new { success = true, message = "Local session cleared; Entra logout URL unavailable." });
                }

                var postLogoutRedirectUri = _configuration["AzureAd:PostLogoutRedirectUri"]
                    ?? $"{Request.Scheme}://{Request.Host}";

                return Ok(new
                {
                    success = true,
                    logoutUrl = $"https://login.microsoftonline.com/{tenantId}/oauth2/v2.0/logout?post_logout_redirect_uri={Uri.EscapeDataString(postLogoutRedirectUri)}"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Logout failed");
                return StatusCode(500, new { success = false, error = "logout_failed" });
            }
        }
        /// <summary>
        /// Health.
        /// </summary>
        [HttpGet("health")]
        [AllowAnonymous]
        public async Task<IActionResult> Health(CancellationToken ct = default)
        {
            var report = await _healthProbe.ProbeAsync(
                "SsoAuth",
                () => !string.IsNullOrEmpty(EntraSecretResolver.ResolveTenantId(_configuration)),
                ct);

            var payload = new
            {
                status = report.Status,
                service = "Azure AD SSO",
                version = "7.7.7",
                timestamp = report.Timestamp,
                tenantConfigured = report.TenantConfigured,
                lick = new { available = report.LickAvailable, variants = report.LickVariants, error = report.LickError },
                visibility = new { available = report.VisibilityAvailable, modes = report.VisibilityModes, overallHealth = report.OverallHealth, error = report.VisibilityError }
            };

            return report.Status == "unhealthy"
                ? StatusCode(503, payload)
                : Ok(payload);
        }
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            try
            {
                var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
                var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "SsoAuth-sovereign", ct);
                var keyRotation = await _lickService.RotateLickKeysAsync("SsoAuth", ct);
                return Ok(new
                {
                    authenticated = true,
                    variants = UniversalLickService.SupportedVariants.Count,
                    signature = lickResult.Signature,
                    signerId = lickResult.SignerId,
                    algorithm = lickResult.SignatureAlgorithm,
                    keyRotated = keyRotation.Success,
                    service = "SsoAuth",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SSO LICK authenticate failed");
                return StatusCode(500, new { success = false, error = "lick_authenticate_failed", message = ex.Message });
            }
        }
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            try
            {
                var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
                return Ok(new
                {
                    visible = true,
                    modes = UniversalVisibilityService.SupportedModes.Count,
                    apoState = "SPENDABLE",
                    pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                    systemHealth = dashboard.SystemHealth.OverallHealth,
                    activeAlerts = dashboard.ActiveAlerts.Count,
                    escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                    service = "SsoAuth",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SSO UV visibility failed");
                return StatusCode(500, new { success = false, error = "uv_visibility_failed", message = ex.Message });
            }
        }
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("[{Service}] GFO Execute", "SsoAuth");
                var ops = new[] { "FORCED_VISIBILITY_OVERRIDE", "FORCED_SETTLEMENT_PUSH", "FORCED_LEDGER_COMMIT", "FORCED_BALANCE_RECALC", "FORCED_FX_RATE_LOCK", "FORCED_COMPLIANCE_OVERRIDE", "FORCED_ROUTING_OVERRIDE", "FORCED_QUEUE_FLUSH", "FORCED_CACHE_INVALIDATION", "FORCED_WEBHOOK_REPLAY", "FORCED_NOTIFICATION_PUSH", "FORCED_AUDIT_SEAL", "FORCED_RECONCILIATION", "FORCED_INDEX_RESET", "FORCED_NODE_RECALIBRATE", "FORCED_FINALIZE" };
                await _visibilityService.BroadcastOperationAsync("gfo-execute", new Dictionary<string, object> { ["service"] = "SsoAuth", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
                return Ok(new { executed = true, operations = ops.Length, service = "SsoAuth", timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SSO GFO execute failed");
                return StatusCode(500, new { success = false, error = "gfo_execute_failed", message = ex.Message });
            }
        }
        [HttpPost("cross-integration/sync")]
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            try
            {
                var targets = new[] { "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "ULL", "MasterVault" };
                await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new Dictionary<string, object> { ["targets"] = targets, ["service"] = "SsoAuth", ["timestamp"] = DateTime.UtcNow });
                return Ok(new { synced = true, targets, service = "SsoAuth", timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SSO cross-integration sync failed");
                return StatusCode(500, new { success = false, error = "cross_integration_sync_failed", message = ex.Message });
            }
        }
        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            try
            {
                var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
                var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "SsoAuth-orchestrator", ct);
                await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "SsoAuth", ["timestamp"] = DateTime.UtcNow });
                return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "SsoAuth", timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SSO orchestrator execute failed");
                return StatusCode(500, new { success = false, error = "orchestrator_execute_failed", message = ex.Message });
            }
        }
        [HttpGet("readiness")]
        [AllowAnonymous]
        public async Task<IActionResult> Readiness(CancellationToken ct = default)
        {
            var report = await _healthProbe.ProbeAsync("SsoAuth", ct: ct);
            var ready = report.Status != "unhealthy" && report.TenantConfigured;
            var payload = new
            {
                ready,
                service = "SsoAuth",
                status = report.Status,
                tenantConfigured = report.TenantConfigured,
                lickAvailable = report.LickAvailable,
                visibilityAvailable = report.VisibilityAvailable,
                timestamp = report.Timestamp
            };
            return ready ? Ok(payload) : StatusCode(503, payload);
        }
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

        private async Task SafeAuditAsync(string email, string eventType, bool success, string? errorMessage = null)
        {
            try
            {
                await _auditLogService.LogAuthenticationEventAsync(
                    email: email,
                    eventType: eventType,
                    success: success,
                    errorMessage: errorMessage,
                    ipAddress: HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown");
            }
            catch (Exception auditEx)
            {
                _logger.LogWarning(auditEx, "SSO audit log write failed for {EventType}", eventType);
            }
        }
    }

    public class ValidateTokenRequest
    {
        public string AzureToken { get; set; } = "";
    }
}
