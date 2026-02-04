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
            
            _tenantId = configuration["AzureAd:TenantId"] 
                ?? Environment.GetEnvironmentVariable("AZURE_AD_TENANT_ID")
                ?? throw new InvalidOperationException("AzureAd:TenantId configuration is required"); // Production: operation guard
            _clientId = configuration["AzureAd:ClientId"] 
                ?? Environment.GetEnvironmentVariable("AZURE_AD_CLIENT_ID")
                ?? throw new InvalidOperationException("AzureAd:ClientId configuration is required"); // Production: operation guard
            _clientSecret = configuration["AzureAd:ClientSecret"] 
                ?? Environment.GetEnvironmentVariable("AZURE_AD_CLIENT_SECRET") 
                ?? "";
            
            var envSecret = Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
                            ?? Environment.GetEnvironmentVariable("JWT__SecretKey");
            var cfgSecret = configuration["JWT:SecretKey"];
            _jwtSecret = envSecret ?? cfgSecret 
                ?? throw new InvalidOperationException("JWT:SecretKey configuration is required - do not use hardcoded secrets"); // Production: operation guard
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
                var handler = new JwtSecurityTokenHandler();
                var token = handler.ReadJwtToken(azureToken);
                
                var azureUser = new AzureAdUser
                {
                    Email = token.Claims.FirstOrDefault(c => c.Type == "email" || c.Type == "preferred_username")?.Value ?? "",
                    Name = token.Claims.FirstOrDefault(c => c.Type == "name")?.Value ?? "",
                    ObjectId = token.Claims.FirstOrDefault(c => c.Type == "oid")?.Value ?? "",
                    TenantId = token.Claims.FirstOrDefault(c => c.Type == "tid")?.Value ?? ""
                };

                if (azureUser.TenantId != _tenantId)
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
                return new SsoAuthenticationResult
                {
                    Success = false,
                    ErrorMessage = "Invalid Azure AD token"
                };
            }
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

            byte[] keyBytes;
            try
            {
                var decodedSecret = Convert.FromBase64String(_jwtSecret);
                var secretString = Encoding.UTF8.GetString(decodedSecret);
                keyBytes = Convert.FromBase64String(secretString);
            }
            catch
            {
                try
                {
                    keyBytes = Convert.FromBase64String(_jwtSecret);
                }
                catch
                {
                    keyBytes = Encoding.UTF8.GetBytes(_jwtSecret);
                }
            }

            if (keyBytes.Length != 16 && keyBytes.Length != 24 && keyBytes.Length != 32)
            {
                using var sha256 = System.Security.Cryptography.SHA256.Create();
                keyBytes = sha256.ComputeHash(keyBytes);
            }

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

        private async Task<List<string>> GetUserRolesAsync(string email)
        {
            var roles = new List<string>();
            
            var emailLower = email.ToLowerInvariant();
            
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
            
            return await Task.FromResult(roles);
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
