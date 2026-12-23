using Common.Fabric.Configuration;
using Microsoft.Identity.Client;
using Microsoft.IdentityModel.Tokens;
using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Text;

namespace KoreNet.API.Services
{
    public interface IAzureAdSsoService
    {
        Task<SsoAuthenticationResult> AuthenticateWithAzureAdAsync(string authorizationCode, string redirectUri);
        Task<SsoAuthenticationResult> ValidateAzureAdTokenAsync(string azureToken);
        Task<string> GenerateKoreNetTokenAsync(AzureAdUser azureUser);
        Task<bool> ValidateUserAccessAsync(string email, string requiredRole);
    }

    public class AzureAdSsoService : IAzureAdSsoService
    {
        private readonly IConfiguration _configuration;
        private readonly ILogger<AzureAdSsoService> _logger;
        private readonly string _tenantId;
        private readonly string _clientId;
        private readonly string _clientSecret;
        private readonly string _jwtSecret;

        public AzureAdSsoService(
            IConfiguration configuration,
            ILogger<AzureAdSsoService> logger)
        {
            _configuration = configuration;
            _logger = logger;
            
            _tenantId = EntraSecretResolver.ResolveTenantId(configuration)
                ?? throw new InvalidOperationException(
                    "M365 login requires Entra credentials. Set AzureAd:*, MicrosoftGraph:*, or GRAPH_* / M365_* environment variables (Key Vault: MicrosoftGraph-TenantId).");
            _clientId = EntraSecretResolver.ResolveClientId(configuration)
                ?? throw new InvalidOperationException(
                    "M365 login requires Entra client id. Set AzureAd:ClientId, MicrosoftGraph:ClientId, or GRAPH_CLIENT_ID (Key Vault: MicrosoftGraph-ClientId).");
            _clientSecret = EntraSecretResolver.ResolveClientSecret(configuration)
                ?? throw new InvalidOperationException(
                    "M365 login requires Entra client secret. Set AzureAd:ClientSecret, MicrosoftGraph:ClientSecret, or GRAPH_CLIENT_SECRET (Key Vault: MicrosoftGraph-ClientSecret).");
            
            _jwtSecret = Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
                         ?? Environment.GetEnvironmentVariable("JWT__SecretKey")
                         ?? Environment.GetEnvironmentVariable("JwtValidation__SecretKey")
                         ?? Environment.GetEnvironmentVariable("JWT_SECRET")
                         ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY")
                         ?? configuration["JwtValidation:SecretKey"]
                         ?? configuration["JWT:SecretKey"]
                         ?? global::Common.Fabric.Auth.JwtValidationOptions.DefaultSecretKey;
        }

        public async Task<SsoAuthenticationResult> AuthenticateWithAzureAdAsync(string authorizationCode, string redirectUri)
        {
            try
            {
                var confidentialClientApplication = ConfidentialClientApplicationBuilder
                    .Create(_clientId)
                    .WithClientSecret(_clientSecret)
                    .WithAuthority(new Uri($"https://login.microsoftonline.com/{_tenantId}"))
                    .Build();

                var result = await confidentialClientApplication
                    .AcquireTokenByAuthorizationCode(
                        new[] { "openid", "profile", "email", "User.Read" },
                        authorizationCode)
                    .ExecuteAsync();

                var azureUser = ExtractUserFromToken(result.IdToken);
                var koreNetToken = await GenerateKoreNetTokenAsync(azureUser);

                _logger.LogInformation("Azure AD authentication successful for user: {Email}", azureUser.Email);

                return new SsoAuthenticationResult
                {
                    Success = true,
                    KoreNetToken = koreNetToken,
                    AzureUser = azureUser,
                    ExpiresAt = result.ExpiresOn.UtcDateTime
                };
            }
            catch (MsalException ex)
            {
                _logger.LogError(ex, "Azure AD authentication failed: {Message}", ex.Message);
                return new SsoAuthenticationResult
                {
                    Success = false,
                    ErrorMessage = $"Azure AD authentication failed: {ex.Message}"
                };
            }
        }

        public async Task<SsoAuthenticationResult> ValidateAzureAdTokenAsync(string azureToken)
        {
            try
            {
                // The token is attacker-supplied: it is only trusted after signature,
                // issuer, audience and lifetime validation against Entra's published keys.
                var principal = await ValidateEntraSignatureAsync(azureToken);
                if (principal is null)
                {
                    return new SsoAuthenticationResult
                    {
                        Success = false,
                        ErrorMessage = "Invalid token"
                    };
                }

                var azureUser = new AzureAdUser
                {
                    Email = principal.Claims.FirstOrDefault(c => c.Type == "email" || c.Type == "preferred_username" || c.Type == "upn")?.Value ?? "",
                    Name = principal.Claims.FirstOrDefault(c => c.Type == "name")?.Value ?? "",
                    ObjectId = principal.Claims.FirstOrDefault(c => c.Type == "oid")?.Value ?? "",
                    TenantId = principal.Claims.FirstOrDefault(c => c.Type == "tid")?.Value ?? ""
                };

                if (azureUser.TenantId != _tenantId || string.IsNullOrEmpty(azureUser.Email))
                {
                    return new SsoAuthenticationResult
                    {
                        Success = false,
                        ErrorMessage = "Invalid tenant"
                    };
                }

                var koreNetToken = await GenerateKoreNetTokenAsync(azureUser);

                return new SsoAuthenticationResult
                {
                    Success = true,
                    KoreNetToken = koreNetToken,
                    AzureUser = azureUser
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Azure AD token validation failed");
                throw;
            }
        }

        private static readonly System.Collections.Concurrent.ConcurrentDictionary<string,
            Microsoft.IdentityModel.Protocols.ConfigurationManager<Microsoft.IdentityModel.Protocols.OpenIdConnect.OpenIdConnectConfiguration>>
            EntraMetadata = new(StringComparer.OrdinalIgnoreCase);

        /// <summary>
        /// Audiences a presented Entra token may carry: the server's own app plus any
        /// public clients (e.g. the KoreNet mobile app) listed in
        /// <c>AzureAd:SsoAllowedAudiences</c> (comma-separated client ids).
        /// </summary>
        internal static IReadOnlyList<string> ResolveAllowedAudiences(IConfiguration configuration, string serverClientId)
        {
            var extra = (configuration["AzureAd:SsoAllowedAudiences"] ?? string.Empty)
                .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
            return new[] { serverClientId }
                .Concat(extra)
                .SelectMany(a => new[] { a, $"api://{a}" })
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .ToList();
        }

        /// <summary>Returns the validated principal, or null when the token fails any check.</summary>
        private async Task<ClaimsPrincipal?> ValidateEntraSignatureAsync(string azureToken)
        {
            var authority = $"https://login.microsoftonline.com/{_tenantId}/v2.0";
            var manager = EntraMetadata.GetOrAdd(authority, a =>
                new Microsoft.IdentityModel.Protocols.ConfigurationManager<Microsoft.IdentityModel.Protocols.OpenIdConnect.OpenIdConnectConfiguration>(
                    $"{a}/.well-known/openid-configuration",
                    new Microsoft.IdentityModel.Protocols.OpenIdConnect.OpenIdConnectConfigurationRetriever(),
                    new Microsoft.IdentityModel.Protocols.HttpDocumentRetriever { RequireHttps = true }));

            var metadata = await manager.GetConfigurationAsync(CancellationToken.None);
            var parameters = new TokenValidationParameters
            {
                ValidateIssuerSigningKey = true,
                IssuerSigningKeys = metadata.SigningKeys,
                ValidateIssuer = true,
                ValidIssuers = new[] { authority, $"https://sts.windows.net/{_tenantId}/" },
                ValidateAudience = true,
                ValidAudiences = ResolveAllowedAudiences(_configuration, _clientId),
                ValidateLifetime = true,
                RequireExpirationTime = true,
                RequireSignedTokens = true,
                ClockSkew = TimeSpan.FromMinutes(5)
            };

            var result = await new Microsoft.IdentityModel.JsonWebTokens.JsonWebTokenHandler { MapInboundClaims = false }
                .ValidateTokenAsync(azureToken, parameters);
            if (!result.IsValid)
            {
                _logger.LogWarning("Entra token rejected: {Reason}", result.Exception?.GetType().Name ?? "invalid");
                return null;
            }

            return new ClaimsPrincipal(result.ClaimsIdentity);
        }

        public async Task<string> GenerateKoreNetTokenAsync(AzureAdUser azureUser)
        {
            var roles = await GetUserRolesAsync(azureUser.Email);
            
            var claims = new List<Claim>
            {
                new Claim(ClaimTypes.NameIdentifier, azureUser.ObjectId),
                new Claim(ClaimTypes.Email, azureUser.Email),
                new Claim(ClaimTypes.Name, azureUser.Name),
                new Claim("azure_oid", azureUser.ObjectId),
                new Claim("azure_tid", azureUser.TenantId),
                new Claim("auth_method", "azure_ad_sso"),
                new Claim("roles", string.Join(",", roles))
            };

            foreach (var role in roles)
            {
                claims.Add(new Claim(ClaimTypes.Role, role));
            }

            var keyBytes = global::Common.Fabric.Auth.JwtValidationOptions.GetKeyBytes(_jwtSecret);
            var signingKey = new SymmetricSecurityKey(keyBytes);
            var credentials = new SigningCredentials(signingKey, SecurityAlgorithms.HmacSha256);

            var tokenDescriptor = new SecurityTokenDescriptor
            {
                Subject = new ClaimsIdentity(claims),
                Expires = DateTime.UtcNow.AddHours(8),
                Issuer = _configuration["JWT:Issuer"] ?? "korenet.cloud",
                Audience = _configuration["JWT:Audience"] ?? "api.korenet.cloud",
                SigningCredentials = credentials
            };

            var tokenHandler = new JwtSecurityTokenHandler();
            var token = tokenHandler.CreateToken(tokenDescriptor);
            
            return await Task.FromResult(tokenHandler.WriteToken(token));
        }

        public async Task<bool> ValidateUserAccessAsync(string email, string requiredRole)
        {
            var roles = await GetUserRolesAsync(email);
            return roles.Contains(requiredRole);
        }

        // Owner-set approver roster; release.conditional satisfies the CHECKER and RELEASER-1 bands.
        internal static readonly IReadOnlySet<string> ApprovalAuthorityEmails = new HashSet<string>(StringComparer.Ordinal)
        {
            "bryan@korenet.cloud",
            "zaheer@korenet.cloud",
            "buddyf@korenet.cloud",
            "guy@korenet.cloud",
            "lara@korenet.cloud",
            "luke@korenet.cloud",
            "sarah@korenet.cloud",
            "corne@korenet.cloud",
            "brett@korenet.cloud",
            "millicent@korenet.cloud",
            "francis@korenet.cloud",
            "shaun@korenet.cloud",
            "thabiso.mokoena@korenet.cloud",
        };

        private Task<List<string>> GetUserRolesAsync(string email) => Task.FromResult(ResolveRoles(email));

        internal static List<string> ResolveRoles(string? email)
        {
            var roles = new List<string>();
            
            var emailLower = (email ?? string.Empty).ToLowerInvariant();
            
            if (emailLower == "bryan@korenet.cloud")
            {
                roles.AddRange(new[]
                {
                    "transfers.read",
                    "transfers.write",
                    "pdf.view",
                    "korevault.read",
                    "korevault.write",
                    "stage.execute",
                    "release.execute",
                    "superadmin"
                });
            }
            else if (emailLower == "sarah@korenet.cloud")
            {
                roles.AddRange(new[]
                {
                    "transfers.read",
                    "transfers.write",
                    "pdf.view",
                    "korevault.read",
                    "korevault.write",
                    "stage.execute",
                    "release.conditional"
                });
            }
            else if (emailLower.EndsWith("@korenet.cloud"))
            {
                roles.AddRange(new[]
                {
                    "transfers.read",
                    "pdf.view",
                    "korevault.read"
                });
            }

            if (ApprovalAuthorityEmails.Contains(emailLower) && !roles.Contains("release.conditional"))
            {
                roles.Add("release.conditional");
            }
            
            return roles;
        }

        private AzureAdUser ExtractUserFromToken(string idToken)
        {
            var handler = new JwtSecurityTokenHandler();
            var token = handler.ReadJwtToken(idToken);
            
            return new AzureAdUser
            {
                Email = token.Claims.FirstOrDefault(c => c.Type == "email" || c.Type == "preferred_username")?.Value ?? "",
                Name = token.Claims.FirstOrDefault(c => c.Type == "name")?.Value ?? "",
                ObjectId = token.Claims.FirstOrDefault(c => c.Type == "oid")?.Value ?? "",
                TenantId = token.Claims.FirstOrDefault(c => c.Type == "tid")?.Value ?? ""
            };
        }
    }

    public class SsoAuthenticationResult
    {
        public bool Success { get; set; }
        public string KoreNetToken { get; set; } = "";
        public AzureAdUser? AzureUser { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public string ErrorMessage { get; set; } = "";
    }

    public class AzureAdUser
    {
        public string Email { get; set; } = "";
        public string Name { get; set; } = "";
        public string ObjectId { get; set; } = "";
        public string TenantId { get; set; } = "";
    }
}
