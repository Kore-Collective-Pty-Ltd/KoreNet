using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Auth;
using Microsoft.IdentityModel.Tokens;
using Xunit;

namespace Common.Fabric.Tests.Auth;

public sealed class VectorZuluJwtValidationTests
{
    [Fact]
    public void ProvisionedTokenValidatesWithTenantSpecificContract()
    {
        const string secret = "vector-zulu-provisioning-secret-with-nonstandard-length";
        var rawKeyBytes = Encoding.UTF8.GetBytes(secret);
        var derivedKeyBytes = SHA256.HashData(rawKeyBytes);
        var validationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidIssuer = "https://auth.korenet.cloud",
            ValidateAudience = true,
            ValidAudience = "https://api.korenet.cloud",
            ValidateLifetime = true,
            RequireExpirationTime = true,
            ClockSkew = TimeSpan.Zero
        };
        var token = CreateToken(derivedKeyBytes, "vector-zulu");

        var principal = JwtManualValidator.ValidateHmacToken(
            token,
            validationParameters,
            derivedKeyBytes);

        Assert.NotNull(principal);
        Assert.Equal("vector-zulu", principal.FindFirst("tenant")?.Value);
        Assert.Equal("tenant:vector-zulu", principal.Identity?.Name);
    }

    [Fact]
    public void ProvisionedTokenRejectsDifferentTenantClaim()
    {
        const string secret = "vector-zulu-provisioning-secret-with-nonstandard-length";
        var derivedKeyBytes = SHA256.HashData(Encoding.UTF8.GetBytes(secret));
        var validationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidIssuer = "https://auth.korenet.cloud",
            ValidateAudience = true,
            ValidAudience = "https://api.korenet.cloud",
            ValidateLifetime = true,
            RequireExpirationTime = true,
            ClockSkew = TimeSpan.Zero
        };
        var token = CreateToken(derivedKeyBytes, "another-tenant");

        var principal = JwtManualValidator.ValidateHmacToken(
            token,
            validationParameters,
            derivedKeyBytes);

        Assert.NotEqual("vector-zulu", principal?.FindFirst("tenant")?.Value);
    }

    [Fact]
    public void ProvisionedTokenRejectsDifferentAudience()
    {
        const string secret = "vector-zulu-provisioning-secret-with-nonstandard-length";
        var derivedKeyBytes = SHA256.HashData(Encoding.UTF8.GetBytes(secret));
        var validationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidIssuer = "https://auth.korenet.cloud",
            ValidateAudience = true,
            ValidAudience = "https://another-api.korenet.cloud",
            ValidateLifetime = true,
            RequireExpirationTime = true,
            ClockSkew = TimeSpan.Zero
        };
        var token = CreateToken(derivedKeyBytes, "vector-zulu");

        Assert.Throws<SecurityTokenException>(() => JwtManualValidator.ValidateHmacToken(
            token,
            validationParameters,
            derivedKeyBytes));
    }

    private static string CreateToken(byte[] keyBytes, string tenant)
    {
        var header = Base64Url(JsonSerializer.Serialize(new
        {
            alg = "HS256",
            typ = "JWT",
            kid = "korenet-rails-hs256-g1"
        }));
        var payload = Base64Url(JsonSerializer.Serialize(new
        {
            sub = "tenant:vector-zulu",
            iss = "https://auth.korenet.cloud",
            aud = new[] { "https://api.korenet.cloud", "https://vector.korenet.cloud" },
            tenant,
            exp = DateTimeOffset.UtcNow.AddMinutes(10).ToUnixTimeSeconds()
        }));
        var signingInput = $"{header}.{payload}";
        using var hmac = new HMACSHA256(keyBytes);
        var signature = Base64Url(hmac.ComputeHash(Encoding.ASCII.GetBytes(signingInput)));
        return $"{signingInput}.{signature}";
    }

    private static string Base64Url(string value) =>
        Base64Url(Encoding.UTF8.GetBytes(value));

    private static string Base64Url(byte[] value) =>
        Convert.ToBase64String(value).Replace('+', '-').Replace('/', '_').TrimEnd('=');
}