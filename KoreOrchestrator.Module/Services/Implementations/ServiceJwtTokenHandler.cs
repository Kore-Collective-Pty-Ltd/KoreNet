using System.IdentityModel.Tokens.Jwt;
using System.Net.Http.Headers;
using System.Security.Claims;
using System.Text;
using Common.Fabric.Auth;
using Microsoft.Extensions.Options;
using Microsoft.IdentityModel.Tokens;

namespace KoreOrchestrator.Module.Services.Implementations;

/// <summary>
/// DelegatingHandler that auto-attaches a self-issued JWT bearer token to all outgoing
/// service-to-service HTTP requests. This ensures the orchestrator can authenticate
/// with KoreNet cloud endpoints that require JWT authentication.
///
/// The token is issued using the same HMAC-SHA256 secret used for inbound validation,
/// ensuring symmetric trust between the orchestrator and the cloud API.
/// </summary>
public class ServiceJwtTokenHandler : DelegatingHandler
{
    private readonly string _jwtSecret;
    private readonly string _issuer;
    private readonly string _audience;
    private string? _cachedToken;
    private DateTime _tokenExpiry = DateTime.MinValue;

    public ServiceJwtTokenHandler(IOptions<JwtValidationOptions> jwtOptions)
    {
        var opts = jwtOptions.Value;
        // Use the same secret resolution chain as inbound JWT validation
        // (JwtValidationOptions.CreateTokenValidationParameters) to ensure
        // outgoing tokens are signed with the same key that the receiving
        // API validates against. This includes the IConfiguration-backed
        // SecretKey property, not just environment variables.
        _jwtSecret = Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
                     ?? Environment.GetEnvironmentVariable("JWT__SecretKey")
                     ?? Environment.GetEnvironmentVariable("JwtValidation__SecretKey")
                     ?? Environment.GetEnvironmentVariable("JWT_SECRET")
                     ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY")
                     ?? (string.IsNullOrEmpty(opts.SecretKey) ? null : opts.SecretKey)
                     ?? JwtValidationOptions.DefaultSecretKey;
        _issuer = opts.Issuer;
        _audience = opts.Audience;
    }

    protected override async Task<HttpResponseMessage> SendAsync(
        HttpRequestMessage request,
        CancellationToken cancellationToken)
    {
        // Only attach token if no Authorization header already present
        if (request.Headers.Authorization == null)
        {
            var token = GetOrRefreshToken();
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
            // Add kid header for KoreNet JWT validation
            request.Headers.TryAddWithoutValidation("kid", "korenet-orchestrator-service");
        }

        return await base.SendAsync(request, cancellationToken);
    }

    private string GetOrRefreshToken()
    {
        // Refresh token if expired or within 2 minutes of expiry
        if (_cachedToken == null || DateTime.UtcNow >= _tokenExpiry.AddMinutes(-2))
        {
            _cachedToken = GenerateServiceToken();
            _tokenExpiry = DateTime.UtcNow.AddHours(1);
        }

        return _cachedToken;
    }

    private string GenerateServiceToken()
    {
        var keyBytes = JwtValidationOptions.GetKeyBytes(_jwtSecret);
        var securityKey = new SymmetricSecurityKey(keyBytes)
        {
            KeyId = JwtValidationOptions.DeriveKeyId(keyBytes)
        };
        var credentials = new SigningCredentials(securityKey, SecurityAlgorithms.HmacSha256);

        var claims = new[]
        {
            new Claim(JwtRegisteredClaimNames.Sub, "korenet-orchestrator-service"),
            new Claim(JwtRegisteredClaimNames.Jti, Guid.NewGuid().ToString()),
            new Claim("service", "KoreOrchestrator"),
            new Claim("version", "7.7.7"),
            new Claim("role", "service-account"),
            new Claim("tier", "OMNIVERSAL_QUANTUM_CELESTIAL_SOVEREIGN_MASTER")
        };

        var token = new JwtSecurityToken(
            issuer: _issuer,
            audience: _audience,
            claims: claims,
            expires: DateTime.UtcNow.AddHours(1),
            signingCredentials: credentials
        );

        return new JwtSecurityTokenHandler().WriteToken(token);
    }
}
