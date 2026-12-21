using System.IdentityModel.Tokens.Jwt;
using System.Net.Http.Headers;
using System.Security.Claims;
using System.Text;
using Common.Fabric.Auth;
using Microsoft.IdentityModel.Tokens;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// DelegatingHandler that attaches a service-to-service JWT token to outgoing HTTP requests.
/// Used by Go-Live services when calling downstream endpoints (KoreOrchestrator, Sentinel,
/// KoreAudit, GBCC) that require authentication.
///
/// The token is generated using the same HMAC-SHA256 secret key used for validation,
/// ensuring compatibility across all KoreNet services.
///
/// Enhancement: Uses a shared static token cache so that all HttpClient pipelines
/// reuse the same token. This avoids regenerating tokens every ~2 minutes when
/// IHttpClientFactory rotates handler pipelines. Thread-safe via lock.
/// </summary>
public sealed class ServiceJwtDelegatingHandler : DelegatingHandler
{
    private readonly IConfiguration _config;

    // Shared across all handler instances — survives HttpClientFactory pipeline rotation
    private static readonly object _tokenLock = new();
    private static string? _cachedToken;
    private static DateTime _tokenExpiry = DateTime.MinValue;

    public ServiceJwtDelegatingHandler(IConfiguration config)
    {
        _config = config;
    }

    protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        // Only add token if no Authorization header is already present
        if (request.Headers.Authorization == null)
        {
            var token = GetOrGenerateToken();
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
        }

        return await base.SendAsync(request, cancellationToken);
    }

    private string GetOrGenerateToken()
    {
        lock (_tokenLock)
        {
            // Reuse cached token if it hasn't expired (with 5 min buffer)
            if (_cachedToken != null && DateTime.UtcNow < _tokenExpiry.AddMinutes(-5))
            {
                return _cachedToken;
            }

            var secret = Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
                         ?? Environment.GetEnvironmentVariable("JWT__SecretKey")
                         ?? Environment.GetEnvironmentVariable("JwtValidation__SecretKey")
                         ?? _config["JwtValidation:SecretKey"]
                         ?? _config["JWT:SecretKey"]
                         ?? JwtValidationOptions.DefaultSecretKey;

            var issuer = _config["JwtValidation:Issuer"] ?? _config["JWT:Issuer"] ?? "korenet.cloud";
            var audience = _config["JwtValidation:Audience"] ?? _config["JWT:Audience"] ?? "api.korenet.cloud";

            byte[] keyBytes = JwtValidationOptions.GetKeyBytes(secret);
            var signingKey = new SymmetricSecurityKey(keyBytes)
            {
                KeyId = JwtValidationOptions.DeriveKeyId(keyBytes)
            };

            var tokenHandler = new JwtSecurityTokenHandler();
            var tokenDescriptor = new SecurityTokenDescriptor
            {
                Subject = new ClaimsIdentity(new[]
                {
                    new Claim(ClaimTypes.NameIdentifier, "kors-golive-service"),
                    new Claim(ClaimTypes.Name, "kors-golive-service"),
                    new Claim(ClaimTypes.Role, "superadmin"),
                    new Claim("service", "kors-golive"),
                    new Claim("auth_time", DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString()),
                    new Claim("iat", DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(), ClaimValueTypes.Integer64)
                }),
                Expires = DateTime.UtcNow.AddHours(1),
                Issuer = issuer,
                Audience = audience,
                SigningCredentials = new SigningCredentials(
                    signingKey,
                    SecurityAlgorithms.HmacSha256Signature)
            };

            var token = tokenHandler.CreateToken(tokenDescriptor);
            _cachedToken = tokenHandler.WriteToken(token);
            _tokenExpiry = tokenDescriptor.Expires.Value;

            return _cachedToken;
        }
    }
}
