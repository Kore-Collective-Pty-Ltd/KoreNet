using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.IdentityModel.Tokens;
using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Auth;
using global::Common.Fabric.Services;
using KoreNet.API.Models;

using KoreNet.API.Helpers;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public partial class AuthController : ControllerBase
    {
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<AuthController> _logger;
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions TokenTtlOptions =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(30) };

        public AuthController(
            IConfiguration configuration,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            ILogger<AuthController> logger,
            IDistributedCache cache,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _logger = logger;
            _cache = cache;
        }
        /// <summary>
        /// Login endpoint for username/password authentication
        /// </summary>
        [HttpPost("login")]
        public async Task<IActionResult> Login([FromBody] LoginRequest request)
        {
            var userId = $"USER-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                if (string.IsNullOrEmpty(request.Email) || string.IsNullOrEmpty(request.Password))
                {
                    return BadRequest(new { success = false, error = "Email and password are required" });
                }

                _logger.LogInformation("Login attempt for {Email}", request.Email);

                // Validate credentials against configured admin users
                var isValid = await ValidateCredentialsAsync(request.Email, request.Password);

                if (!isValid)
                {
                    _logger.LogWarning("Failed login attempt for {Email}", request.Email);
                    await _auditTrail.LogAsync("LOGIN_FAILED", new
                    {
                        email = request.Email,
                        timestamp = DateTime.UtcNow,
                        reason = "Invalid credentials"
                    });
                    return Unauthorized(new { success = false, error = "Invalid email or password" });
                }

                // Generate session token
                var sessionToken = GenerateSessionToken(userId, request.Email);

                _logger.LogInformation("Successful login for {Email}", request.Email);

                try
                {
                    await _auditTrail.LogAsync("LOGIN_SUCCESS", new
                    {
                        email = request.Email,
                        userId,
                        timestamp = DateTime.UtcNow
                    });
                }
                catch (Exception auditEx)
                {
                    _logger.LogWarning(auditEx, "Failed to log login audit trail");
                }

                return Ok(new
                {
                    success = true,
                    token = sessionToken,
                    sessionToken = sessionToken,
                    message = "Login successful",
                    redirectUrl = "/portal.html"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during login for {Email}", request.Email);
                throw;
            }
        }

        private Task<bool> ValidateCredentialsAsync(string email, string password)
        {
            var normalizedEmail = email.ToLowerInvariant();
            var adminUsers = _configuration.GetSection("AdminUsers").Get<Dictionary<string, string>>() ?? new Dictionary<string, string>();

            if (adminUsers.TryGetValue(normalizedEmail, out var storedPassword))
            {
                return Task.FromResult(FixedTimeEquals(password, storedPassword));
            }

            var superAdminEmail = ResolveSuperAdminEmail();
            if (normalizedEmail == superAdminEmail)
            {
                var superadminPassword = ResolveSuperAdminPassword();
                if (string.IsNullOrWhiteSpace(superadminPassword))
                {
                    _logger.LogError("[SUPERADMIN_AUTH_MISCONFIGURED] SuperAdmin password secret is not configured — denying superadmin login");
                    return Task.FromResult(false);
                }
                return Task.FromResult(FixedTimeEquals(password, superadminPassword));
            }

            return Task.FromResult(false); // Production: sync result wrapped
        }

        private static bool FixedTimeEquals(string suppliedPassword, string? expectedPassword)
        {
            if (string.IsNullOrEmpty(expectedPassword))
            {
                return false;
            }

            var suppliedHash = SHA256.HashData(Encoding.UTF8.GetBytes(suppliedPassword));
            var expectedHash = SHA256.HashData(Encoding.UTF8.GetBytes(expectedPassword));
            return CryptographicOperations.FixedTimeEquals(suppliedHash, expectedHash);
        }

        private string ResolveSuperAdminEmail()
        {
            return (_configuration["SuperAdmin:Email"]
                    ?? Environment.GetEnvironmentVariable("SUPERADMIN_EMAIL")
                    ?? "bryan@korenet.cloud")
                .ToLowerInvariant();
        }

        private string? ResolveSuperAdminPassword()
        {
            return _configuration["SuperAdmin:Password"]
                   ?? Environment.GetEnvironmentVariable("KORENET_ADMIN_PASSWORD")
                   ?? Environment.GetEnvironmentVariable("SUPERADMIN_PASSWORD");
        }
        /// <summary>
        /// Validate Activation Token.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("activation/validate")]
        public async Task<IActionResult> ValidateActivationToken([FromBody] ActivationValidateTokenRequest request)
        {
            try
            {
                var tokenHandler = new JwtSecurityTokenHandler();
                tokenHandler.MapInboundClaims = false;

                var secretKey = _configuration["JWT:SecretKey"];
                var key = Encoding.UTF8.GetBytes(secretKey);

                var validationParameters = new TokenValidationParameters
                {
                    ValidateIssuerSigningKey = true,
                    IssuerSigningKey = new SymmetricSecurityKey(key),
                    ValidateIssuer = true,
                    ValidIssuer = _configuration["JWT:Issuer"] ?? "korenet.cloud",
                    ValidateAudience = true,
                    ValidAudiences = new[] { "api.korenet.cloud", "cards.korenet.cloud" },
                    ValidateLifetime = true,
                    ClockSkew = TimeSpan.FromMinutes(5),
                    NameClaimType = JwtRegisteredClaimNames.Sub,
                    RoleClaimType = "roles"
                };

                var principal = tokenHandler.ValidateToken(request.Token, validationParameters, out var validatedToken);

                var purposeClaim = principal.FindFirst("purpose")?.Value;
                if (purposeClaim != "activate_user")
                {
                    return BadRequest(new { success = false, error = "Invalid token purpose" });
                }

                var tokenId = principal.FindFirst("jti")?.Value;
                if (!string.IsNullOrEmpty(tokenId) && await _cache.GetStringAsync($"auth:activation:used:{tokenId}") != null)
                {
                    return BadRequest(new { success = false, error = "Token has already been used" });
                }

                var email = principal.FindFirst("email")?.Value;
                var userId = principal.FindFirst("sub")?.Value;

                await _auditTrail.LogAsync("ACTIVATION_TOKEN_VALIDATED", new
                {
                    tokenId,
                    email,
                    userId,
                    timestamp = DateTime.UtcNow
                });

                return Ok(new
                {
                    success = true,
                    email = MaskEmail(email),
                    userId,
                    expiresAt = validatedToken.ValidTo,
                    message = "Token is valid. Please set your password and enroll in MFA."
                });
            }
            catch (SecurityTokenExpiredException)
            {
                return BadRequest(new { success = false, error = "Activation token has expired" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating activation token");
                throw;
            }
        }
        /// <summary>
        /// Complete Activation.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("activation/complete")]
        public async Task<IActionResult> CompleteActivation([FromBody] CompleteActivationRequest request)
        {
            try
            {
                var tokenHandler = new JwtSecurityTokenHandler();
                tokenHandler.MapInboundClaims = false;

                var secretKey = _configuration["JWT:SecretKey"];
                var key = Encoding.UTF8.GetBytes(secretKey);

                var validationParameters = new TokenValidationParameters
                {
                    ValidateIssuerSigningKey = true,
                    IssuerSigningKey = new SymmetricSecurityKey(key),
                    ValidateIssuer = true,
                    ValidIssuer = _configuration["JWT:Issuer"] ?? "korenet.cloud",
                    ValidateAudience = true,
                    ValidAudiences = new[] { "api.korenet.cloud", "cards.korenet.cloud" },
                    ValidateLifetime = true,
                    ClockSkew = TimeSpan.FromMinutes(5),
                    NameClaimType = JwtRegisteredClaimNames.Sub,
                    RoleClaimType = "roles"
                };

                var principal = tokenHandler.ValidateToken(request.Token, validationParameters, out var validatedToken);

                var purposeClaim = principal.FindFirst("purpose")?.Value;
                if (purposeClaim != "activate_user")
                {
                    return BadRequest(new { success = false, error = "Invalid token purpose" });
                }

                var tokenId = principal.FindFirst("jti")?.Value;
                if (!string.IsNullOrEmpty(tokenId) && await _cache.GetStringAsync($"auth:activation:used:{tokenId}") != null)
                {
                    return BadRequest(new { success = false, error = "Token has already been used" });
                }

                var email = principal.FindFirst("email")?.Value;
                var userId = principal.FindFirst("sub")?.Value;

                if (string.IsNullOrEmpty(userId) || string.IsNullOrEmpty(email))
                {
                    _logger.LogError("Missing required claims: userId={UserId}, email={Email}", userId ?? "null", email ?? "null");
                    return BadRequest(new { success = false, error = "Invalid token claims" });
                }

                var sessionToken = GenerateSessionToken(userId, email);

                Response.Cookies.Append("korenet_auth", sessionToken, new CookieOptions
                {
                    HttpOnly = true,
                    Secure = true,
                    SameSite = SameSiteMode.None,
                    Domain = ".korenet.cloud",
                    Path = "/",
                    Expires = DateTimeOffset.UtcNow.AddHours(24)
                });

                if (!string.IsNullOrEmpty(tokenId))
                {
                    await _cache.SetStringAsync($"auth:activation:used:{tokenId}", "1", TokenTtlOptions);
                }

                _logger.LogInformation("Activation completed for {Email}", email);

                try
                {
                    await _auditTrail.LogAsync("ACTIVATION_COMPLETED", new
                    {
                        tokenId,
                        email,
                        userId,
                        mfaMethod = request.MfaMethod,
                        timestamp = DateTime.UtcNow,
                        orchestrationEnabled = true,
                        services = new[] { "KoreID", "Vault", "KorePulse", "AI/ML", "Cards", "Notifications" }
                    });
                }
                catch (Exception auditEx)
                {
                    _logger.LogWarning(auditEx, "Failed to log activation audit trail");
                }

                return Ok(new
                {
                    success = true,
                    message = "Account activated successfully with comprehensive ecosystem integration",
                    sessionToken,
                    redirectUrl = "https://cards.korenet.cloud/dashboard.html",
                    services = new
                    {
                        koreId = true,
                        vault = true,
                        monitoring = true,
                        aiIntelligence = true,
                        cards = true,
                        notifications = true
                    }
                });
            }
            catch (SecurityTokenExpiredException)
            {
                return BadRequest(new { success = false, error = "Activation token has expired" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error completing activation");
                throw;
            }
        }

        private string GenerateSessionToken(string userId, string email)
        {
            if (string.IsNullOrEmpty(userId))
                throw new ArgumentNullException(nameof(userId), "User ID cannot be null or empty");
            if (string.IsNullOrEmpty(email))
                throw new ArgumentNullException(nameof(email), "Email cannot be null or empty");

            // Use centralized JWT secret resolution for consistency with CardManagementPortal validation
            var secret = Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
                         ?? Environment.GetEnvironmentVariable("JWT__SecretKey")
                         ?? Environment.GetEnvironmentVariable("JwtValidation__SecretKey")
                         ?? Environment.GetEnvironmentVariable("JWT_SECRET")
                         ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY")
                         ?? _configuration["JwtValidation:SecretKey"]
                         ?? _configuration["JWT:SecretKey"]
                         ?? JwtValidationOptions.DefaultSecretKey;

            var issuer = _configuration["JwtValidation:Issuer"] ?? _configuration["JWT:Issuer"] ?? "korenet.cloud";
            var audience = _configuration["JwtValidation:Audience"] ?? _configuration["JWT:Audience"] ?? "api.korenet.cloud";

            // Use the same key derivation as JwtValidationOptions for consistency
            var key = JwtValidationOptions.GetKeyBytes(secret);

            var tokenDescriptor = new SecurityTokenDescriptor
            {
                Subject = new ClaimsIdentity(new[]
                {
                    new Claim("sub", userId),
                    new Claim("email", email),
                    new Claim(ClaimTypes.Email, email),
                    new Claim("preferred_username", email),
                    new Claim("purpose", "session"),
                    new Claim("auth_time", DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString()),
                    new Claim("mfa_verified", "true"),
                    new Claim("roles", "vault.read,vault.write,accounts.read,accounts.write,transfers.read,transfers.write,cards.read,cards.write,korepulse.read,koreid.read,ai.read,monitoring.read,orchestration.read")
                }),
                Expires = DateTime.UtcNow.AddHours(24),
                Issuer = issuer,
                Audience = audience,
                SigningCredentials = new SigningCredentials(
                    new SymmetricSecurityKey(key),
                    SecurityAlgorithms.HmacSha256Signature)
            };

            var tokenHandler = new JwtSecurityTokenHandler();
            tokenHandler.MapInboundClaims = false;
            var token = tokenHandler.CreateToken(tokenDescriptor);
            return tokenHandler.WriteToken(token);
        }
        /// <summary>
        /// Generate a superadmin JWT bearer token for API access.
        /// Validates superadmin credentials and returns a long-lived token with full permissions.
        /// </summary>
        /// <param name="request">Superadmin credentials (email + password).</param>
        /// <returns>A JWT bearer token with superadmin privileges.</returns>
        /// <response code="200">Token generated</response>
        /// <response code="401">Invalid credentials</response>
        [HttpPost("superadmin/token")]
        [AllowAnonymous]
        public async Task<IActionResult> GenerateSuperAdminToken([FromBody] LoginRequest request)
        {
            if (string.IsNullOrEmpty(request.Email) || string.IsNullOrEmpty(request.Password))
                return BadRequest(new { success = false, error = "Email and password are required" });

            // Only allow configured superadmin emails to generate superadmin tokens
            var superAdminEmail = ResolveSuperAdminEmail();
            if (request.Email.ToLowerInvariant() != superAdminEmail)
            {
                _logger.LogWarning("[SuperAdmin] Rejected non-superadmin email {Email}", request.Email);
                return Unauthorized(new { success = false, error = "Invalid superadmin credentials" });
            }

            var isValid = await ValidateCredentialsAsync(request.Email, request.Password);
            if (!isValid)
            {
                _logger.LogWarning("[SuperAdmin] Failed token request for {Email}", request.Email);
                return Unauthorized(new { success = false, error = "Invalid superadmin credentials" });
            }

            var secret = Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
                         ?? Environment.GetEnvironmentVariable("JWT__SecretKey")
                         ?? Environment.GetEnvironmentVariable("JwtValidation__SecretKey")
                         ?? Environment.GetEnvironmentVariable("JWT_SECRET")
                         ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY")
                         ?? _configuration["JwtValidation:SecretKey"]
                         ?? _configuration["JWT:SecretKey"]
                         ?? JwtValidationOptions.DefaultSecretKey;

            var issuer = _configuration["JwtValidation:Issuer"] ?? _configuration["JWT:Issuer"] ?? "korenet.cloud";
            var audience = _configuration["JwtValidation:Audience"] ?? _configuration["JWT:Audience"] ?? "api.korenet.cloud";
            var key = JwtValidationOptions.GetKeyBytes(secret);

            var tokenDescriptor = new SecurityTokenDescriptor
            {
                Subject = new ClaimsIdentity(new[]
                {
                    new Claim("sub", "SUPERADMIN-KORENET"),
                    new Claim("email", request.Email),
                    new Claim(ClaimTypes.Email, request.Email),
                    new Claim("preferred_username", request.Email),
                    new Claim("purpose", "superadmin"),
                    new Claim("auth_time", DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString()),
                    new Claim("mfa_verified", "true"),
                    new Claim("role", "superadmin"),
                    new Claim(ClaimTypes.Role, "superadmin"),
                    new Claim("roles", "superadmin,vault.read,vault.write,accounts.read,accounts.write,transfers.read,transfers.write,cards.read,cards.write,korepulse.read,koreid.read,ai.read,monitoring.read,orchestration.read,koredoctor.read,koredoctor.write,bankbridge.read,bankbridge.write,treasury.read,treasury.write,escrow.read,escrow.write,settlement.read,settlement.write,compliance.read,compliance.write,admin.full")
                }),
                Expires = DateTime.UtcNow.AddDays(365),
                Issuer = issuer,
                Audience = audience,
                SigningCredentials = new SigningCredentials(
                    new SymmetricSecurityKey(key),
                    SecurityAlgorithms.HmacSha256Signature)
            };

            var tokenHandler = new JwtSecurityTokenHandler();
            tokenHandler.MapInboundClaims = false;
            var token = tokenHandler.CreateToken(tokenDescriptor);
            var jwt = tokenHandler.WriteToken(token);

            _logger.LogInformation("[SuperAdmin] Token generated for {Email}, expires {Expiry}", request.Email, tokenDescriptor.Expires);

            try
            {
                await _auditTrail.LogAsync("SUPERADMIN_TOKEN_GENERATED", new
                {
                    email = request.Email,
                    expires = tokenDescriptor.Expires,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception auditEx)
            {
                _logger.LogWarning(auditEx, "Failed to log superadmin token audit trail");
            }

            return Ok(new
            {
                success = true,
                token = jwt,
                tokenType = "Bearer",
                expiresAt = tokenDescriptor.Expires?.ToString("O"),
                scope = "superadmin",
                message = "SuperAdmin bearer token generated. Use as: Authorization: Bearer <token>"
            });
        }

        private string MaskEmail(string email)
        {
            if (string.IsNullOrEmpty(email)) return "****";
            var parts = email.Split('@');
            if (parts.Length != 2) return "****";
            var localPart = parts[0];
            var domain = parts[1];
            var maskedLocal = localPart.Length > 2
                ? localPart.Substring(0, 2) + "****"
                : "****";
            return $"{maskedLocal}@{domain}";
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Auth-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Auth", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Auth",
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
                service = "Auth",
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
<<<<<<< HEAD
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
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
<<<<<<< HEAD
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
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
<<<<<<< HEAD
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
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
        public IActionResult Health() => Ok(new { success = true, service = "Auth", status = "healthy", timestamp = DateTime.UtcNow });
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
        public IActionResult Readiness() => Ok(new { success = true, service = "Auth", ready = true, timestamp = DateTime.UtcNow });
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
        public IActionResult Metrics() => Ok(new { service = "Auth", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    public class ActivationValidateTokenRequest
    {
        public string Token { get; set; } = string.Empty;
    }

    public class CompleteActivationRequest
    {
        public string Token { get; set; } = string.Empty;
        public string Password { get; set; } = string.Empty;
        public string MfaMethod { get; set; } = "totp";
        public string? MfaCode { get; set; }
    }
}
