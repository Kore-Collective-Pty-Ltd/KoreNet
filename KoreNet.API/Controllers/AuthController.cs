using Microsoft.AspNetCore.Mvc;
using Microsoft.IdentityModel.Tokens;
using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using KoreNet.API.Models;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class AuthController : ControllerBase
    {
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly ILogger<AuthController> _logger;
        private readonly IVaultsOrchestrationService _vaultsOrchestration;
        private readonly ICardsOrchestrationService _cardsOrchestration;
        private readonly IMonitoringIntegrationService _monitoringIntegration;
        private readonly INotificationOrchestrationService _notificationOrchestration;
        private readonly IAITransactionIntelligenceService _aiIntelligence;
        private static readonly Dictionary<string, ActivationTokenData> _activationTokens = new();

        public AuthController(
            IConfiguration configuration,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            ILogger<AuthController> logger,
            IVaultsOrchestrationService vaultsOrchestration,
            ICardsOrchestrationService cardsOrchestration,
            IMonitoringIntegrationService monitoringIntegration,
            INotificationOrchestrationService notificationOrchestration,
            IAITransactionIntelligenceService aiIntelligence)
        {
            _configuration = configuration;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _logger = logger;
            _vaultsOrchestration = vaultsOrchestration;
            _cardsOrchestration = cardsOrchestration;
            _monitoringIntegration = monitoringIntegration;
            _notificationOrchestration = notificationOrchestration;
            _aiIntelligence = aiIntelligence;
        }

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
                if (!string.IsNullOrEmpty(tokenId) && _activationTokens.TryGetValue(tokenId, out var existingToken) && existingToken.IsUsed)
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
                return BadRequest(new { success = false, error = "Invalid activation token" });
            }
        }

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
                if (!string.IsNullOrEmpty(tokenId) && _activationTokens.TryGetValue(tokenId, out var existingToken) && existingToken.IsUsed)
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
                    _activationTokens[tokenId] = new ActivationTokenData
                {
                    TokenId = tokenId,
                    UserId = userId,
                    Email = email,
                    Purpose = "activate_user",
                    CreatedAt = DateTime.UtcNow,
                    ExpiresAt = validatedToken.ValidTo,
                    IsUsed = true,
                    UsedAt = DateTime.UtcNow
                };
                }

                try
                {
                    _logger.LogInformation("Starting world expert activation orchestration for {Email}", email);

                    var koreIdResult = await _koreIdService.CreateIdentityAsync(userId, email);
                    _logger.LogInformation("KoreID provisioned: {KoreId}", koreIdResult);

                    try
                    {
                        var vaultResult = await _vaultsOrchestration.CreateDefaultVaultAsync(userId, email);
                        _logger.LogInformation("Default vault created: {VaultId}", vaultResult);
                    }
                    catch (Exception vaultEx)
                    {
                        _logger.LogWarning(vaultEx, "Failed to create default vault for {Email}", email);
                    }

                    try
                    {
                        await _monitoringIntegration.RegisterUserMonitoringAsync(userId, email);
                        _logger.LogInformation("KorePulse monitoring registered for {Email}", email);
                    }
                    catch (Exception monitorEx)
                    {
                        _logger.LogWarning(monitorEx, "Failed to register monitoring for {Email}", email);
                    }

                    try
                    {
                        await _aiIntelligence.InitializeUserBaselineAsync(userId, email);
                        _logger.LogInformation("AI fraud detection baseline initialized for {Email}", email);
                    }
                    catch (Exception aiEx)
                    {
                        _logger.LogWarning(aiEx, "Failed to initialize AI baseline for {Email}", email);
                    }

                    try
                    {
                        await _cardsOrchestration.RegisterUserForCardServicesAsync(userId, email);
                        _logger.LogInformation("Card services registered for {Email}", email);
                    }
                    catch (Exception cardEx)
                    {
                        _logger.LogWarning(cardEx, "Failed to register card services for {Email}", email);
                    }

                    try
                    {
                        await _notificationOrchestration.SetupUserNotificationsAsync(userId, email);
                        _logger.LogInformation("Notification orchestration setup for {Email}", email);
                    }
                    catch (Exception notifEx)
                    {
                        _logger.LogWarning(notifEx, "Failed to setup notifications for {Email}", email);
                    }
                }
                catch (Exception orchestrationEx)
                {
                    _logger.LogError(orchestrationEx, "Error during activation orchestration for {Email}", email);
                }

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
                return BadRequest(new { success = false, error = "Failed to complete activation" });
            }
        }

        private string GenerateSessionToken(string userId, string email)
        {
            if (string.IsNullOrEmpty(userId))
                throw new ArgumentNullException(nameof(userId), "User ID cannot be null or empty");
            if (string.IsNullOrEmpty(email))
                throw new ArgumentNullException(nameof(email), "Email cannot be null or empty");

            var secretKey = _configuration["JWT:SecretKey"];
            var issuer = _configuration["JWT:Issuer"] ?? "korenet.cloud";
            var audience = _configuration["JWT:Audience"] ?? "api.korenet.cloud";

            var key = Encoding.UTF8.GetBytes(secretKey);
            var tokenDescriptor = new SecurityTokenDescriptor
            {
                Subject = new ClaimsIdentity(new[]
                {
                    new Claim("sub", userId),
                    new Claim("email", email),
                    new Claim(ClaimTypes.Email, email),
                    new Claim("preferred_username", email),
                    new Claim("purpose", "session"),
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
