using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using KoreNet.Api.Client.Abstractions;
using KoreNet.Api.Client.Configuration;
using KoreNet.Api.Client.Internal;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Microsoft.IdentityModel.Tokens;

namespace KoreNet.Api.Client.Providers;

/// <summary>
/// Resolves JWT from environment (Key Vault injection) or mints a short-lived service token from KORENET_JWT_SECRET.
/// Never logs token material.
/// </summary>
public sealed class EnvironmentVariableJwtProvider : IJwtProvider
{
    private readonly LickExtractionProviderOptions _options;
    private readonly ILogger<EnvironmentVariableJwtProvider> _logger;
    private readonly object _cacheLock = new();
    private string? _cachedToken;
    private DateTime _tokenExpiryUtc = DateTime.MinValue;

    public EnvironmentVariableJwtProvider(
        IOptions<LickExtractionProviderOptions> options,
        ILogger<EnvironmentVariableJwtProvider> logger)
    {
        _options = options.Value;
        _logger = logger;
    }

    public Task<string> GetBearerTokenAsync(CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();

        var preissued = Environment.GetEnvironmentVariable(_options.JwtTokenEnvironmentVariable);
        if (!string.IsNullOrWhiteSpace(preissued))
            return Task.FromResult(preissued.Trim());

        lock (_cacheLock)
        {
            if (_cachedToken != null && DateTime.UtcNow < _tokenExpiryUtc.AddMinutes(-5))
                return Task.FromResult(_cachedToken);

            var secret = Environment.GetEnvironmentVariable(_options.JwtSecretEnvironmentVariable);
            if (string.IsNullOrWhiteSpace(secret))
            {
                throw new InvalidOperationException(
                    $"Neither {_options.JwtTokenEnvironmentVariable} nor {_options.JwtSecretEnvironmentVariable} is configured.");
            }

            _cachedToken = MintServiceToken(secret);
            _tokenExpiryUtc = DateTime.UtcNow.AddMinutes(_options.JwtLifetimeMinutes);
            _logger.LogDebug("Minted service JWT for LICK extraction client principal {PrincipalId}", _options.ServicePrincipalId);
            return Task.FromResult(_cachedToken);
        }
    }

    private string MintServiceToken(string secret)
    {
        var keyBytes = KoreNetJwtTokenFactory.GetKeyBytes(secret);
        var signingKey = new SymmetricSecurityKey(keyBytes)
        {
            KeyId = KoreNetJwtTokenFactory.DeriveKeyId(keyBytes)
        };

        var descriptor = new SecurityTokenDescriptor
        {
            Subject = new ClaimsIdentity(new[]
            {
                new Claim(ClaimTypes.NameIdentifier, _options.ServicePrincipalId),
                new Claim(ClaimTypes.Name, _options.ServicePrincipalId),
                new Claim("roles", "vault.read,vault.write,transfers.read,transfers.write,pdf.view,korevault.read,korevault.write"),
                new Claim("service", "lick-extraction-client")
            }),
            Expires = DateTime.UtcNow.AddMinutes(_options.JwtLifetimeMinutes),
            Issuer = _options.JwtIssuer,
            Audience = _options.JwtAudience,
            SigningCredentials = new SigningCredentials(signingKey, SecurityAlgorithms.HmacSha256Signature)
        };

        var handler = new JwtSecurityTokenHandler { MapInboundClaims = false };
        return handler.WriteToken(handler.CreateToken(descriptor));
    }
}
