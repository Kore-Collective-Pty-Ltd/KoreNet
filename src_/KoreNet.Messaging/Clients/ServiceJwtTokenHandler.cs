using System.IdentityModel.Tokens.Jwt;
using System.Net.Http.Headers;
using System.Security.Claims;
using System.Text;
using Microsoft.Extensions.Configuration;
using Microsoft.IdentityModel.Tokens;

namespace KoreNet.Messaging.Clients;

/// <summary>
/// DelegatingHandler that attaches a self-issued service-to-service JWT bearer token to
/// outgoing requests to KoreNet module endpoints protected by [Authorize] (e.g. the
/// KoreOrchestrator UETR search API). Mirrors Common.Fabric.Auth.JwtValidationOptions
/// and KORS.GoLive.Module's ServiceJwtDelegatingHandler — kept self-contained here so
/// KoreNet.Messaging stays a leaf dependency for standalone modules.
///
/// The token is signed with the same shared HMAC-SHA256 secret the receiving modules
/// validate against (KORENET_JWT_SECRET / JWT__SecretKey / JwtValidation:SecretKey),
/// issuer korenet.cloud, audience api.korenet.cloud.
/// </summary>
public sealed class ServiceJwtTokenHandler : DelegatingHandler
{
    private readonly IConfiguration _config;

    // Shared across all handler instances — survives HttpClientFactory pipeline rotation
    private static readonly object _tokenLock = new();
    private static string? _cachedToken;
    private static DateTime _tokenExpiry = DateTime.MinValue;

    public ServiceJwtTokenHandler(IConfiguration config)
    {
        _config = config;
    }

    protected override async Task<HttpResponseMessage> SendAsync(
        HttpRequestMessage request, CancellationToken cancellationToken)
    {
        if (request.Headers.Authorization == null)
        {
            var token = GetOrGenerateToken();
            if (token != null)
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
        }

        return await base.SendAsync(request, cancellationToken);
    }

    private string? GetOrGenerateToken()
    {
        lock (_tokenLock)
        {
            if (_cachedToken != null && DateTime.UtcNow < _tokenExpiry.AddMinutes(-5))
                return _cachedToken;

            // Resolution order mirrors JwtValidationOptions.ResolveSecret — the receiving
            // module validates against the identical chain, so both sides stay in sync.
            var secret = Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
                         ?? Environment.GetEnvironmentVariable("JWT__SecretKey")
                         ?? Environment.GetEnvironmentVariable("JwtValidation__SecretKey")
                         ?? Environment.GetEnvironmentVariable("JWT_SECRET")
                         ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY")
                         ?? _config["JwtValidation:SecretKey"]
                         ?? _config["JWT:SecretKey"];

            // No signing secret configured → send the request unauthenticated rather
            // than minting a token with an unknown key. The receiver fails closed (401).
            if (string.IsNullOrEmpty(secret))
                return null;

            var issuer = _config["JwtValidation:Issuer"] ?? _config["JWT:Issuer"] ?? "korenet.cloud";
            var audience = _config["JwtValidation:Audience"] ?? _config["JWT:Audience"] ?? "api.korenet.cloud";

            byte[] keyBytes = GetKeyBytes(secret);
            var signingKey = new SymmetricSecurityKey(keyBytes)
            {
                KeyId = DeriveKeyId(keyBytes)
            };

            var tokenHandler = new JwtSecurityTokenHandler();
            var tokenDescriptor = new SecurityTokenDescriptor
            {
                Subject = new ClaimsIdentity(new[]
                {
                    new Claim(ClaimTypes.NameIdentifier, "korenet-service"),
                    new Claim(ClaimTypes.Name, "korenet-service"),
                    new Claim(ClaimTypes.Role, "superadmin"),
                    new Claim("service", "korenet-module"),
                    new Claim("auth_time", DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString()),
                    new Claim("iat", DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(), ClaimValueTypes.Integer64)
                }),
                Expires = DateTime.UtcNow.AddHours(1),
                Issuer = issuer,
                Audience = audience,
                SigningCredentials = new SigningCredentials(signingKey, SecurityAlgorithms.HmacSha256Signature)
            };

            var token = tokenHandler.CreateToken(tokenDescriptor);
            _cachedToken = tokenHandler.WriteToken(token);
            _tokenExpiry = tokenDescriptor.Expires!.Value;

            return _cachedToken;
        }
    }

    // Mirrors JwtValidationOptions.GetKeyBytes: raw UTF-8 by default, "base64:" opt-in decode.
    private static byte[] GetKeyBytes(string secret)
    {
        const string base64Prefix = "base64:";
        if (secret.StartsWith(base64Prefix, StringComparison.Ordinal))
            return Convert.FromBase64String(secret[base64Prefix.Length..]);
        return Encoding.UTF8.GetBytes(secret);
    }

    // Mirrors JwtValidationOptions.DeriveKeyId: truncated Base64url SHA-256 of key material.
    private static string DeriveKeyId(byte[] keyBytes)
    {
        byte[] hash = System.Security.Cryptography.SHA256.HashData(keyBytes);
        return Convert.ToBase64String(hash, 0, 8)
            .Replace('+', '-').Replace('/', '_').TrimEnd('=');
    }
}
