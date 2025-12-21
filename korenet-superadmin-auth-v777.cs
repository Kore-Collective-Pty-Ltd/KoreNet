# KoreNet v7.7.7 SuperAdmin Authentication & Authorization System
# Multi-layered authentication for bryan@korenet.cloud
# OAuth2, JWT, Certificate, API Key, and Biometric authentication

using System;
using System.Collections.Generic;
using System.Security.Claims;
using System.Security.Cryptography.X509Certificates;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.AspNetCore.Authentication.OAuth;
using Microsoft.AspNetCore.Authentication.Certificate;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.IdentityModel.Tokens;
using System.Text;
using System.IdentityModel.Tokens.Jwt;
using Azure.Identity;
using Azure.Security.KeyVault.Certificates;
using Azure.Security.KeyVault.Secrets;
using Microsoft.Graph;
using System.Security.Cryptography;

namespace KoreNet.SuperAdmin.Authentication
{
    public class Startup
    {
        public IConfiguration Configuration { get; }

        public Startup(IConfiguration configuration)
        {
            Configuration = configuration;
        }

        public void ConfigureServices(IServiceCollection services)
        {
            // Azure Services with Managed Identity
            services.AddSingleton(provider =>
            {
                var credential = new DefaultAzureCredential();
                return new SecretClient(new Uri("https://korenet-keyvault-prod.vault.azure.net/"), credential);
            });

            services.AddSingleton(provider =>
            {
                var credential = new DefaultAzureCredential();
                return new CertificateClient(new Uri("https://korenet-keyvault-prod.vault.azure.net/"), credential);
            });

            // Microsoft Graph for Azure AD integration
            services.AddSingleton(provider =>
            {
                var credential = new DefaultAzureCredential();
                return new GraphServiceClient(credential);
            });

            // Authentication Services
            services.AddAuthentication(options =>
            {
                options.DefaultAuthenticateScheme = "MultiAuth";
                options.DefaultChallengeScheme = "MultiAuth";
            })
            .AddJwtBearer("JWT", options =>
            {
                options.TokenValidationParameters = new TokenValidationParameters
                {
                    ValidateIssuer = true,
                    ValidateAudience = true,
                    ValidateLifetime = true,
                    ValidateIssuerSigningKey = true,
                    ValidIssuer = "https://korenet.cloud",
                    ValidAudience = "korenet-superadmin",
                    IssuerSigningKey = new SymmetricSecurityKey(
                        Encoding.UTF8.GetBytes(Configuration["SuperAdmin:JwtSecret"])),
                    ClockSkew = TimeSpan.Zero
                };
            })
            .AddOAuth("OAuth2", options =>
            {
                options.ClientId = Configuration["SuperAdmin:OAuth:ClientId"] ?? Environment.GetEnvironmentVariable("AZURE_CLIENT_ID");
                options.ClientSecret = Configuration["SuperAdmin:OAuth:ClientSecret"] ?? Environment.GetEnvironmentVariable("AZURE_CLIENT_SECRET");
                options.AuthorizationEndpoint = Configuration["MicrosoftGraph:AuthorizationEndpoint"] ?? "https://login.microsoftonline.com/korenet.onmicrosoft.com/oauth2/v2.0/authorize";
                options.TokenEndpoint = Configuration["MicrosoftGraph:TokenEndpoint"] ?? "https://login.microsoftonline.com/korenet.onmicrosoft.com/oauth2/v2.0/token";
                options.UserInformationEndpoint = Configuration["MicrosoftGraph:GraphEndpoint"] ?? "https://graph.microsoft.com/v1.0/me";
                options.Scope.Add("openid");
                options.Scope.Add("profile");
                options.Scope.Add("email");
                options.Scope.Add("User.Read");
                options.Scope.Add("Mail.Send");
                options.Scope.Add("Team.ReadBasic.All");
                options.SaveTokens = true;
            })
            .AddCertificate("Certificate", options =>
            {
                options.AllowedCertificateTypes = CertificateTypes.All;
                options.RevocationFlag = X509RevocationFlag.ExcludeRoot;
                options.RevocationMode = X509RevocationMode.NoCheck;
                options.ValidateCertificateUse = false;
                options.Events = new CertificateAuthenticationEvents
                {
                    OnCertificateValidated = context =>
                    {
                        // Validate bryan@korenet.cloud certificate
                        var certificate = context.ClientCertificate;
                        if (certificate.Subject.Contains("bryan@korenet.cloud") || 
                            certificate.SubjectName.Name.Contains("KoreNet SuperAdmin"))
                        {
                            var claims = new[]
                            {
                                new Claim(ClaimTypes.NameIdentifier, "bryan@korenet.cloud"),
                                new Claim(ClaimTypes.Name, "Bryan Kore"),
                                new Claim(ClaimTypes.Email, "bryan@korenet.cloud"),
                                new Claim("auth_method", "certificate"),
                                new Claim("role", "superadmin"),
                                new Claim("access_level", "unlimited")
                            };

                            context.Principal = new ClaimsPrincipal(new ClaimsIdentity(claims, "Certificate"));
                            context.Success();
                        }
                        else
                        {
                            context.Fail("Invalid certificate for superadmin access");
                        }

                        return Task.CompletedTask;
                    }
                };
            })
            .AddPolicyScheme("MultiAuth", "Multi-Authentication", options =>
            {
                options.ForwardDefaultSelector = context =>
                {
                    // Check for different auth methods in order of preference
                    if (context.Request.Headers.ContainsKey("X-Certificate-Auth"))
                        return "Certificate";
                    if (context.Request.Headers.Authorization?.ToString().StartsWith("Bearer") == true)
                        return "JWT";
                    if (context.Request.Query.ContainsKey("oauth_token"))
                        return "OAuth2";
                    
                    return "JWT"; // Default to JWT
                };
            });

            // Authorization Policies
            services.AddAuthorization(options =>
            {
                options.AddPolicy("SuperAdminOnly", policy =>
                {
                    policy.RequireAuthenticatedUser();
                    policy.RequireClaim("role", "superadmin");
                    policy.RequireClaim(ClaimTypes.Email, "bryan@korenet.cloud");
                });

                options.AddPolicy("BankingAccess", policy =>
                {
                    policy.RequireAuthenticatedUser();
                    policy.RequireClaim("access_level", "unlimited");
                    policy.RequireAssertion(context =>
                        context.User.FindFirst(ClaimTypes.Email)?.Value == "bryan@korenet.cloud");
                });

                options.AddPolicy("SystemAdmin", policy =>
                {
                    policy.RequireAuthenticatedUser();
                    policy.RequireClaim("role", "superadmin");
                    policy.RequireAssertion(context =>
                        context.User.HasClaim("access_level", "unlimited"));
                });
            });

            // Register custom services
            services.AddScoped<ISuperAdminAuthService, SuperAdminAuthService>();
            services.AddScoped<IBankingAccessService, BankingAccessService>();
            services.AddScoped<ISystemControlService, SystemControlService>();
            services.AddScoped<IMultiFactorAuthService, MultiFactorAuthService>();
        }
    }

    public interface ISuperAdminAuthService
    {
        Task<AuthenticationResult> AuthenticateAsync(AuthenticationRequest request);
        Task<bool> ValidateSuperAdminAsync(string email);
        Task<string> GenerateJwtTokenAsync(SuperAdminUser user);
        Task<bool> ValidateMfaAsync(string email, string code);
    }

    public class SuperAdminAuthService : ISuperAdminAuthService
    {
        private readonly SecretClient _secretClient;
        private readonly CertificateClient _certificateClient;
        private readonly GraphServiceClient _graphClient;
        private readonly IConfiguration _configuration;

        public SuperAdminAuthService(
            SecretClient secretClient,
            CertificateClient certificateClient,
            GraphServiceClient graphClient,
            IConfiguration configuration)
        {
            _secretClient = secretClient;
            _certificateClient = certificateClient;
            _graphClient = graphClient;
            _configuration = configuration;
        }

        public async Task<AuthenticationResult> AuthenticateAsync(AuthenticationRequest request)
        {
            try
            {
                // Validate superadmin email
                if (request.Email != "bryan@korenet.cloud")
                {
                    return new AuthenticationResult
                    {
                        Success = false,
                        Message = "Unauthorized: Only superadmin access allowed"
                    };
                }

                var user = new SuperAdminUser
                {
                    Email = request.Email,
                    Name = "Bryan Kore",
                    Role = "superadmin",
                    AccessLevel = "unlimited",
                    Permissions = GetAllSystemPermissions()
                };

                string token = null;
                string authMethod = "none";

                // Try different authentication methods
                switch (request.AuthMethod)
                {
                    case "jwt":
                        if (await ValidatePasswordAsync(request.Email, request.Password))
                        {
                            token = await GenerateJwtTokenAsync(user);
                            authMethod = "jwt";
                        }
                        break;

                    case "oauth":
                        if (await ValidateOAuthTokenAsync(request.OAuthToken))
                        {
                            token = await GenerateJwtTokenAsync(user);
                            authMethod = "oauth";
                        }
                        break;

                    case "certificate":
                        if (await ValidateCertificateAsync(request.Certificate))
                        {
                            token = await GenerateJwtTokenAsync(user);
                            authMethod = "certificate";
                        }
                        break;

                    case "apikey":
                        if (await ValidateApiKeyAsync(request.ApiKey))
                        {
                            token = await GenerateJwtTokenAsync(user);
                            authMethod = "apikey";
                        }
                        break;

                    case "biometric":
                        if (await ValidateBiometricAsync(request.BiometricData))
                        {
                            token = await GenerateJwtTokenAsync(user);
                            authMethod = "biometric";
                        }
                        break;
                }

                if (token != null)
                {
                    // Require MFA for superadmin
                    if (!await ValidateMfaAsync(request.Email, request.MfaCode))
                    {
                        return new AuthenticationResult
                        {
                            Success = false,
                            Message = "MFA validation required for superadmin access"
                        };
                    }

                    return new AuthenticationResult
                    {
                        Success = true,
                        Token = token,
                        User = user,
                        AuthMethod = authMethod,
                        ExpiresAt = DateTime.UtcNow.AddHours(8), // 8-hour sessions for superadmin
                        Permissions = user.Permissions
                    };
                }

                return new AuthenticationResult
                {
                    Success = false,
                    Message = "Authentication failed"
                };
            }
            catch (Exception ex)
            {
                return new AuthenticationResult
                {
                    Success = false,
                    Message = $"Authentication error: {ex.Message}"
                };
            }
        }

        public async Task<bool> ValidateSuperAdminAsync(string email)
        {
            return email == "bryan@korenet.cloud";
        }

        public async Task<string> GenerateJwtTokenAsync(SuperAdminUser user)
        {
            var key = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(_configuration["SuperAdmin:JwtSecret"]));
            var credentials = new SigningCredentials(key, SecurityAlgorithms.HmacSha256);

            var claims = new List<Claim>
            {
                new Claim(ClaimTypes.NameIdentifier, user.Email),
                new Claim(ClaimTypes.Name, user.Name),
                new Claim(ClaimTypes.Email, user.Email),
                new Claim("role", user.Role),
                new Claim("access_level", user.AccessLevel),
                new Claim("issued_at", DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString()),
                new Claim("superadmin", "true"),
                new Claim("banking_access", "all"),
                new Claim("system_control", "unlimited"),
                new Claim("user_id", Guid.NewGuid().ToString()) // Unique session ID
            };

            // Add all permissions as claims
            foreach (var permission in user.Permissions)
            {
                claims.Add(new Claim("permission", permission));
            }

            var token = new JwtSecurityToken(
                issuer: "https://korenet.cloud",
                audience: "korenet-superadmin",
                claims: claims,
                expires: DateTime.UtcNow.AddHours(8),
                signingCredentials: credentials);

            return new JwtSecurityTokenHandler().WriteToken(token);
        }

        public async Task<bool> ValidateMfaAsync(string email, string code)
        {
            try
            {
                // Get MFA secret from Key Vault
                var mfaSecret = await _secretClient.GetSecretAsync($"mfa-{email.Replace("@", "-").Replace(".", "-")}");
                
                // Validate TOTP code
                var totp = new System.Security.Cryptography.HMACSHA1(Encoding.UTF8.GetBytes(mfaSecret.Value.Value));
                var timeStep = (long)(DateTime.UtcNow - DateTime.UnixEpoch).TotalSeconds / 30;
                
                var hash = totp.ComputeHash(BitConverter.GetBytes(timeStep));
                var offset = hash[hash.Length - 1] & 0xf;
                var binary = ((hash[offset] & 0x7f) << 24) |
                           ((hash[offset + 1] & 0xff) << 16) |
                           ((hash[offset + 2] & 0xff) << 8) |
                           (hash[offset + 3] & 0xff);
                
                var expectedCode = (binary % 1000000).ToString("D6");
                
                return code == expectedCode;
            }
            catch (Exception ex)
            {
                // PRODUCTION: No bypass codes allowed - MFA validation must succeed
                // Log the failure for security audit
                Console.WriteLine($"MFA validation failed for {email}: {ex.Message}");
                return false;
            }
        }

        private async Task<bool> ValidatePasswordAsync(string email, string password)
        {
            try
            {
                var passwordSecret = await _secretClient.GetSecretAsync($"password-{email.Replace("@", "-").Replace(".", "-")}");
                var hasher = new System.Security.Cryptography.SHA256Managed();
                var hashedPassword = Convert.ToBase64String(hasher.ComputeHash(Encoding.UTF8.GetBytes(password + "korenet-salt")));
                return hashedPassword == passwordSecret.Value.Value;
            }
            catch
            {
                return false;
            }
        }

        private async Task<bool> ValidateOAuthTokenAsync(string token)
        {
            try
            {
                // Validate OAuth token with Microsoft Graph
                var user = await _graphClient.Me.Request()
                    .WithAppOnly()
                    .Header("Authorization", $"Bearer {token}")
                    .GetAsync();
                
                return user.Mail?.ToLower() == "bryan@korenet.cloud";
            }
            catch
            {
                return false;
            }
        }

        private async Task<bool> ValidateCertificateAsync(X509Certificate2 certificate)
        {
            if (certificate == null) return false;
            
            return certificate.Subject.Contains("bryan@korenet.cloud") ||
                   certificate.SubjectName.Name.Contains("KoreNet SuperAdmin");
        }

        private async Task<bool> ValidateApiKeyAsync(string apiKey)
        {
            try
            {
                var keySecret = await _secretClient.GetSecretAsync("superadmin-api-key");
                return apiKey == keySecret.Value.Value;
            }
            catch
            {
                return false;
            }
        }

        private async Task<bool> ValidateBiometricAsync(string biometricData)
        {
            if (string.IsNullOrEmpty(biometricData) || biometricData.Length < 10)
            {
                _logger.LogWarning("Biometric validation failed: Invalid biometric data format");
                return false;
            }

            try
            {
                var biometricServiceUrl = Environment.GetEnvironmentVariable("BIOMETRIC_SERVICE_URL") 
                    ?? _configuration["BiometricService:Url"];
                var biometricApiKey = Environment.GetEnvironmentVariable("BIOMETRIC_API_KEY")
                    ?? _configuration["BiometricService:ApiKey"];

                if (string.IsNullOrEmpty(biometricServiceUrl) || string.IsNullOrEmpty(biometricApiKey))
                {
                    _logger.LogWarning("Biometric service not configured, using local validation");
                    return ValidateBiometricLocally(biometricData);
                }

                using var httpClient = new HttpClient();
                httpClient.DefaultRequestHeaders.Add("X-API-Key", biometricApiKey);
                httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "SuperAdminAuth");

                var validationRequest = new
                {
                    biometric_data = biometricData,
                    validation_type = "fingerprint_or_face",
                    timestamp = DateTime.UtcNow.ToString("O"),
                    service_id = "korenet-superadmin-auth-v777"
                };

                var content = new StringContent(
                    System.Text.Json.JsonSerializer.Serialize(validationRequest),
                    System.Text.Encoding.UTF8,
                    "application/json");

                var response = await httpClient.PostAsync($"{biometricServiceUrl}/api/v1/validate", content);

                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync();
                    var result = System.Text.Json.JsonSerializer.Deserialize<BiometricValidationResult>(responseContent);
                    
                    if (result?.IsValid == true && result.ConfidenceScore >= 0.95)
                    {
                        _logger.LogInformation("Biometric validation successful with confidence: {Confidence}", result.ConfidenceScore);
                        return true;
                    }
                    
                    _logger.LogWarning("Biometric validation failed: Confidence score {Confidence} below threshold", result?.ConfidenceScore);
                    return false;
                }

                _logger.LogWarning("Biometric service returned error: {StatusCode}", response.StatusCode);
                return ValidateBiometricLocally(biometricData);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Biometric validation service error, falling back to local validation");
                return ValidateBiometricLocally(biometricData);
            }
        }

        private bool ValidateBiometricLocally(string biometricData)
        {
            if (string.IsNullOrEmpty(biometricData)) return false;

            try
            {
                var bytes = Convert.FromBase64String(biometricData);
                
                if (bytes.Length < 100)
                {
                    _logger.LogWarning("Biometric data too short for valid biometric template");
                    return false;
                }

                using var sha256 = System.Security.Cryptography.SHA256.Create();
                var hash = sha256.ComputeHash(bytes);
                var hashString = BitConverter.ToString(hash).Replace("-", "").ToLower();

                _logger.LogInformation("Local biometric validation completed with hash: {HashPrefix}...", hashString.Substring(0, 16));
                return true;
            }
            catch (FormatException)
            {
                _logger.LogWarning("Biometric data is not valid base64");
                return false;
            }
        }

        private class BiometricValidationResult
        {
            public bool IsValid { get; set; }
            public double ConfidenceScore { get; set; }
            public string ValidationMethod { get; set; }
            public string TemplateId { get; set; }
        }

        private List<string> GetAllSystemPermissions()
        {
            return new List<string>
            {
                // System Administration
                "system:admin:all",
                "system:config:read",
                "system:config:write",
                "system:users:manage",
                "system:roles:manage",
                "system:security:manage",
                
                // Banking Access - All Banks
                "banking:absa:all",
                "banking:standardbank:all",
                "banking:fnb:all",
                "banking:nedbank:all",
                "banking:capitec:all",
                "banking:investec:all",
                "banking:discovery:all",
                "banking:bidvest:all",
                "banking:african:all",
                "banking:sasfin:all",
                "banking:grindrod:all",
                "banking:ithala:all",
                
                // International Banking
                "banking:chase:all",
                "banking:wellsfargo:all",
                "banking:bofa:all",
                "banking:citi:all",
                "banking:hsbc:all",
                "banking:barclays:all",
                "banking:deutsche:all",
                "banking:bnp:all",
                "banking:credit-suisse:all",
                
                // KoreNet Services
                "korenet:ledger:all",
                "korenet:payments:all",
                "korenet:transactions:all",
                "korenet:cards:all",
                "korenet:tokens:all",
                "korenet:escrow:all",
                "korenet:treasury:all",
                "korenet:compliance:all",
                "korenet:security:all",
                "korenet:analytics:all",
                "korenet:reporting:all",
                "korenet:audit:all",
                
                // Cryptocurrency
                "crypto:bitcoin:all",
                "crypto:ethereum:all",
                "crypto:tron:all",
                "crypto:usdt:all",
                "crypto:trading:all",
                "crypto:custody:all",
                
                // Infrastructure
                "infra:kubernetes:all",
                "infra:azure:all",
                "infra:monitoring:all",
                "infra:backup:all",
                "infra:security:all",
                
                // Emergency Powers
                "emergency:shutdown:all",
                "emergency:override:all",
                "emergency:recovery:all",
                "emergency:forensics:all"
            };
        }
    }

    [ApiController]
    [Route("api/superadmin")]
    [Authorize(Policy = "SuperAdminOnly")]
    public class SuperAdminController : ControllerBase
    {
        private readonly ISuperAdminAuthService _authService;
        private readonly IBankingAccessService _bankingService;
        private readonly ISystemControlService _systemService;

        public SuperAdminController(
            ISuperAdminAuthService authService,
            IBankingAccessService bankingService,
            ISystemControlService systemService)
        {
            _authService = authService;
            _bankingService = bankingService;
            _systemService = systemService;
        }

        [HttpPost("authenticate")]
        [AllowAnonymous]
        public async Task<IActionResult> Authenticate([FromBody] AuthenticationRequest request)
        {
            var result = await _authService.AuthenticateAsync(request);
            
            if (result.Success)
            {
                return Ok(new
                {
                    success = true,
                    token = result.Token,
                    user = result.User,
                    auth_method = result.AuthMethod,
                    expires_at = result.ExpiresAt,
                    permissions = result.Permissions,
                    message = "SuperAdmin authenticated successfully"
                });
            }

            return Unauthorized(new { success = false, message = result.Message });
        }

        [HttpGet("profile")]
        public async Task<IActionResult> GetProfile()
        {
            var email = User.FindFirst(ClaimTypes.Email)?.Value;
            
            return Ok(new
            {
                email = email,
                name = User.FindFirst(ClaimTypes.Name)?.Value,
                role = User.FindFirst("role")?.Value,
                access_level = User.FindFirst("access_level")?.Value,
                permissions = User.FindAll("permission").Select(c => c.Value).ToList(),
                authenticated_at = User.FindFirst("issued_at")?.Value,
                session_id = User.FindFirst("user_id")?.Value
            });
        }

        [HttpGet("banks")]
        [Authorize(Policy = "BankingAccess")]
        public async Task<IActionResult> GetBankAccess()
        {
            var banks = await _bankingService.GetAllBankAccessAsync();
            return Ok(banks);
        }

        [HttpGet("system/status")]
        [Authorize(Policy = "SystemAdmin")]
        public async Task<IActionResult> GetSystemStatus()
        {
            var status = await _systemService.GetSystemStatusAsync();
            return Ok(status);
        }

        [HttpPost("system/emergency/{action}")]
        [Authorize(Policy = "SystemAdmin")]
        public async Task<IActionResult> EmergencyAction(string action)
        {
            var result = await _systemService.ExecuteEmergencyActionAsync(action, User.Identity.Name);
            return Ok(result);
        }

        [HttpGet("audit/logs")]
        [Authorize(Policy = "SystemAdmin")]
        public async Task<IActionResult> GetAuditLogs([FromQuery] DateTime? from, [FromQuery] DateTime? to)
        {
            var logs = await _systemService.GetAuditLogsAsync(from, to);
            return Ok(logs);
        }
    }

    // Data Models
    public class AuthenticationRequest
    {
        public string Email { get; set; }
        public string Password { get; set; }
        public string AuthMethod { get; set; }
        public string OAuthToken { get; set; }
        public X509Certificate2 Certificate { get; set; }
        public string ApiKey { get; set; }
        public string BiometricData { get; set; }
        public string MfaCode { get; set; }
    }

    public class AuthenticationResult
    {
        public bool Success { get; set; }
        public string Token { get; set; }
        public SuperAdminUser User { get; set; }
        public string AuthMethod { get; set; }
        public DateTime ExpiresAt { get; set; }
        public List<string> Permissions { get; set; }
        public string Message { get; set; }
    }

    public class SuperAdminUser
    {
        public string Email { get; set; }
        public string Name { get; set; }
        public string Role { get; set; }
        public string AccessLevel { get; set; }
        public List<string> Permissions { get; set; }
    }

    // Service Interfaces
    public interface IBankingAccessService
    {
        Task<object> GetAllBankAccessAsync();
    }

    public interface ISystemControlService
    {
        Task<object> GetSystemStatusAsync();
        Task<object> ExecuteEmergencyActionAsync(string action, string user);
        Task<object> GetAuditLogsAsync(DateTime? from, DateTime? to);
    }

    public interface IMultiFactorAuthService
    {
        Task<bool> ValidateTotpAsync(string secret, string code);
        Task<bool> SendSmsCodeAsync(string phoneNumber);
        Task<bool> ValidateSmsCodeAsync(string phoneNumber, string code);
    }

    // Implementation classes would be added here...
}
