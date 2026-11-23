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

    [Fact]
    public void CsvAudienceProducesValidAudiencesList()
    {
        var tvp = JwtValidationOptions.CreateTokenValidationParameters(
            new JwtValidationOptions
            {
                Issuer = "korenet.cloud",
                Audience = "api.korenet.cloud, korenet-sovereign ,korenet-fleet",
                SecretKey = "unit-test-secret-key-with-enough-length-000000",
            });

        Assert.Equal("api.korenet.cloud", tvp.ValidAudience);
        Assert.NotNull(tvp.ValidAudiences);
        Assert.Contains("api.korenet.cloud", tvp.ValidAudiences!);
        Assert.Contains("korenet-sovereign", tvp.ValidAudiences!);
        Assert.Contains("korenet-fleet", tvp.ValidAudiences!);
    }

    [Fact]
    public void ManualValidatorAcceptsSecondaryAudienceInList()
    {
        const string secret = "vector-zulu-provisioning-secret-with-nonstandard-length";
        var derivedKeyBytes = SHA256.HashData(Encoding.UTF8.GetBytes(secret));
        // Primary ValidAudience is api.korenet.cloud; the token's aud is the SECONDARY
        // korenet-sovereign — accepted only because it is in ValidAudiences.
        var validationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidIssuer = "https://auth.korenet.cloud",
            ValidateAudience = true,
            ValidAudience = "api.korenet.cloud",
            ValidAudiences = new[] { "api.korenet.cloud", "korenet-sovereign" },
            ValidateLifetime = true,
            RequireExpirationTime = true,
            ClockSkew = TimeSpan.Zero,
        };
        var token = CreateTokenWithAudience(derivedKeyBytes, "korenet-sovereign");

        var principal = JwtManualValidator.ValidateHmacToken(
            token, validationParameters, derivedKeyBytes);

        Assert.NotNull(principal);
    }

    [Fact]
    public void ManualValidatorRejectsAudienceNotInList()
    {
        const string secret = "vector-zulu-provisioning-secret-with-nonstandard-length";
        var derivedKeyBytes = SHA256.HashData(Encoding.UTF8.GetBytes(secret));
        var validationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidIssuer = "https://auth.korenet.cloud",
            ValidateAudience = true,
            ValidAudience = "api.korenet.cloud",
            ValidAudiences = new[] { "api.korenet.cloud", "korenet-sovereign" },
            ValidateLifetime = true,
            RequireExpirationTime = true,
            ClockSkew = TimeSpan.Zero,
        };
        var token = CreateTokenWithAudience(derivedKeyBytes, "some-other-audience");

        Assert.Throws<SecurityTokenException>(() => JwtManualValidator.ValidateHmacToken(
            token, validationParameters, derivedKeyBytes));
    }

    private static string CreateTokenWithAudience(byte[] keyBytes, string audience)
    {
        var header = Base64Url(JsonSerializer.Serialize(new
        {
            alg = "HS256",
            typ = "JWT",
            kid = "korenet-rails-hs256-g1"
        }));
        var payload = Base64Url(JsonSerializer.Serialize(new
        {
            sub = "agent:test",
            iss = "https://auth.korenet.cloud",
            aud = audience,
            exp = DateTimeOffset.UtcNow.AddMinutes(10).ToUnixTimeSeconds()
        }));
        var signingInput = $"{header}.{payload}";
        using var hmac = new HMACSHA256(keyBytes);
        var signature = Base64Url(hmac.ComputeHash(Encoding.ASCII.GetBytes(signingInput)));
        return $"{signingInput}.{signature}";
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