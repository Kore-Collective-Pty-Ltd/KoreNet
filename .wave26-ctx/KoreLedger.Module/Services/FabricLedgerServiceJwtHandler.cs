using System.IdentityModel.Tokens.Jwt;
using System.Net.Http.Headers;
using System.Security.Claims;
using Common.Fabric.Auth;
using Microsoft.Extensions.Options;
using Microsoft.IdentityModel.Tokens;

namespace KoreLedger.Module.Services;

public sealed class FabricLedgerServiceJwtHandler(IOptions<JwtValidationOptions> jwtOptions) : DelegatingHandler
{
    private readonly JwtValidationOptions _options = jwtOptions.Value;
    private readonly object _gate = new();
    private string? _cachedToken;
    private DateTime _refreshAtUtc;

    protected override Task<HttpResponseMessage> SendAsync(
        HttpRequestMessage request,
        CancellationToken cancellationToken)
    {
        request.Headers.Authorization ??= new AuthenticationHeaderValue("Bearer", GetToken());
        return base.SendAsync(request, cancellationToken);
    }

    private string GetToken()
    {
        lock (_gate)
        {
            if (_cachedToken is not null && DateTime.UtcNow < _refreshAtUtc)
            {
                return _cachedToken;
            }

            var keyBytes = JwtValidationOptions.GetKeyBytes(JwtValidationOptions.ResolveSecret(_options));
            var key = new SymmetricSecurityKey(keyBytes)
            {
                KeyId = JwtValidationOptions.DeriveKeyId(keyBytes),
            };
            var now = DateTime.UtcNow;
            var token = new JwtSecurityToken(
                issuer: _options.Issuer,
                audience: _options.Audience.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries).FirstOrDefault()
                    ?? "api.korenet.cloud",
                claims:
                [
                    new Claim(JwtRegisteredClaimNames.Sub, "koreledger-service"),
                    new Claim(JwtRegisteredClaimNames.Jti, Guid.NewGuid().ToString()),
                    new Claim("service", "KoreLedger"),
                    new Claim("role", "service-account"),
                    new Claim("ledger_scope", "shadow.write"),
                ],
                notBefore: now,
                expires: now.AddMinutes(10),
                signingCredentials: new SigningCredentials(key, SecurityAlgorithms.HmacSha256));

            _cachedToken = new JwtSecurityTokenHandler().WriteToken(token);
            _refreshAtUtc = now.AddMinutes(8);
            return _cachedToken;
        }
    }
}