using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Auth;
using Microsoft.IdentityModel.Tokens;
using Xunit;

namespace Common.Fabric.Tests.Auth;

/// <summary>
/// Validates the fleet RS256 issuance path: tokens minted by the
/// jwt-issuance-service (RS256, issuer https://auth.korenet.cloud, audience
/// korenet-fleet) must validate against the PUBLIC key only, and every
/// deviation — wrong key, wrong issuer, wrong audience, expiry, other algs —
/// must fail closed.
/// </summary>
public sealed class FleetRsaJwtValidationTests : IDisposable
{
    private readonly RSA _signingKey = RSA.Create(2048);
    private readonly RSA _publicKey = RSA.Create(2048);

    public FleetRsaJwtValidationTests()
    {
        _publicKey.ImportParameters(_signingKey.ExportParameters(false));
    }

    public void Dispose()
    {
        _signingKey.Dispose();
        _publicKey.Dispose();
    }

    private static TokenValidationParameters FleetTvp() => new()
    {
        ValidateIssuer = true,
        ValidIssuer = "https://auth.korenet.cloud",
        ValidateAudience = true,
        ValidAudience = "korenet-fleet",
        ValidAudiences = new[] { "korenet-fleet" },
        ValidateLifetime = true,
        RequireExpirationTime = true,
        ClockSkew = TimeSpan.Zero
    };

    private string CreateToken(
        string alg = "RS256",
        string iss = "https://auth.korenet.cloud",
        string aud = "korenet-fleet",
        long? expOverride = null,
        RSA? signingKey = null,
        bool signAsHmac = false)
    {
        var header = Base64Url(Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new { alg, typ = "JWT", kid = "korenet-jwt-rs256" })));
        var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var payload = Base64Url(Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new
        {
            sub = "mcp-atomic-settlement",
            role = "execution_agent",
            iss,
            aud,
            exp = expOverride ?? now + 300,
            iat = now,
            jti = Guid.NewGuid().ToString()
        })));
        var input = Encoding.ASCII.GetBytes($"{header}.{payload}");
        byte[] sig;
        if (signAsHmac)
        {
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes("some-shared-secret"));
            sig = hmac.ComputeHash(input);
        }
        else
        {
            sig = (signingKey ?? _signingKey).SignData(input, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
        }
        return $"{header}.{payload}.{Base64Url(sig)}";
    }

    private static string Base64Url(byte[] bytes) =>
        Convert.ToBase64String(bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_');

    [Fact]
    public void FleetTokenValidatesWithPublicKeyOnly()
    {
        var token = CreateToken();
        var principal = JwtManualValidator.ValidateRsaToken(token, FleetTvp(), _publicKey);

        Assert.NotNull(principal);
        Assert.Equal("mcp-atomic-settlement", principal.FindFirst(System.Security.Claims.ClaimTypes.NameIdentifier)?.Value);
        Assert.Equal("execution_agent", principal.FindFirst(System.Security.Claims.ClaimTypes.Role)?.Value);
    }

    [Fact]
    public void FleetTokenRejectsWrongSigningKey()
    {
        using var otherKey = RSA.Create(2048);
        var token = CreateToken(signingKey: otherKey);
        Assert.Throws<SecurityTokenException>(() => JwtManualValidator.ValidateRsaToken(token, FleetTvp(), _publicKey));
    }

    [Fact]
    public void FleetTokenRejectsWrongIssuer()
    {
        var token = CreateToken(iss: "korenet.cloud"); // the HMAC issuer — must NOT cross over
        Assert.Throws<SecurityTokenException>(() => JwtManualValidator.ValidateRsaToken(token, FleetTvp(), _publicKey));
    }

    [Fact]
    public void FleetTokenRejectsWrongAudience()
    {
        var token = CreateToken(aud: "api.korenet.cloud");
        Assert.Throws<SecurityTokenException>(() => JwtManualValidator.ValidateRsaToken(token, FleetTvp(), _publicKey));
    }

    [Fact]
    public void FleetTokenRejectsExpired()
    {
        var token = CreateToken(expOverride: DateTimeOffset.UtcNow.ToUnixTimeSeconds() - 60);
        Assert.Throws<SecurityTokenExpiredException>(() => JwtManualValidator.ValidateRsaToken(token, FleetTvp(), _publicKey));
    }

    [Fact]
    public void NonRs256TokenReturnsNullSoOtherPathsCanTry()
    {
        // An HS256 token must return null on the RSA path — the HMAC validator owns it.
        var hmacToken = CreateToken(alg: "HS256", signAsHmac: true);
        Assert.Null(JwtManualValidator.ValidateRsaToken(hmacToken, FleetTvp(), _publicKey));
    }

    [Fact]
    public void HmacPathStillReturnsNullForRs256Tokens()
    {
        // Symmetric regression guard: the fleet token must NOT be swallowed or
        // rejected by the HMAC path — it returns null so the RSA path runs.
        var token = CreateToken();
        var hmacTvp = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidIssuer = "korenet.cloud",
            ValidateAudience = true,
            ValidAudience = "api.korenet.cloud",
            ValidateLifetime = true,
            ClockSkew = TimeSpan.Zero
        };
        Assert.Null(JwtManualValidator.ValidateHmacToken(token, hmacTvp, Encoding.UTF8.GetBytes("some-shared-secret")));
    }

    [Fact]
    public void ValidIssuersListIsHonouredWhenConfigured()
    {
        var tvp = FleetTvp();
        tvp.ValidIssuer = "https://auth.korenet.cloud";
        tvp.ValidIssuers = new[] { "https://auth.korenet.cloud", "https://staging-auth.korenet.cloud" };
        var token = CreateToken(iss: "https://staging-auth.korenet.cloud");
        var principal = JwtManualValidator.ValidateRsaToken(token, tvp, _publicKey);
        Assert.NotNull(principal);
    }
}
