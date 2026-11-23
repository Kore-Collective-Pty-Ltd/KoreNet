using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using KoreWorkflow.Fabric.Data;
using Microsoft.AspNetCore.Authentication;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;

namespace KoreWorkflow.Fabric.Security;

public sealed class LickAuthenticationOptions : AuthenticationSchemeOptions
{
    public string? HmacKey { get; set; }
    public TimeSpan AllowedSkew { get; set; } = TimeSpan.FromMinutes(5);
}

/// <summary>
/// Verifies the fleet LICK request signature (X-Kore-LICK-Signature / -Timestamp / -Nonce) sent by the
/// portal proxy, which asserts the authenticated operator in X-Kore-Actor. Nonces are persisted in MSSQL
/// so replays are rejected across replicas.
/// </summary>
public sealed class LickAuthenticationHandler(
    IOptionsMonitor<LickAuthenticationOptions> options,
    ILoggerFactory logger,
    UrlEncoder encoder,
    IServiceScopeFactory scopes,
    TimeProvider clock)
    : AuthenticationHandler<LickAuthenticationOptions>(options, logger, encoder)
{
    public const string SchemeName = "KoreLick";
    public const string SignatureHeader = "X-Kore-LICK-Signature";
    public const string TimestampHeader = "X-Kore-LICK-Timestamp";
    public const string NonceHeader = "X-Kore-LICK-Nonce";
    public const string ActorHeader = "X-Kore-Actor";

    protected override async Task<AuthenticateResult> HandleAuthenticateAsync()
    {
        var req = Request;
        if (!req.Headers.TryGetValue(SignatureHeader, out var signature))
        {
            return AuthenticateResult.NoResult();
        }
        if (string.IsNullOrEmpty(Options.HmacKey))
        {
            return AuthenticateResult.Fail("LICK key not configured");
        }

        var timestamp = req.Headers[TimestampHeader].ToString();
        var nonce = req.Headers[NonceHeader].ToString();
        var actor = req.Headers[ActorHeader].ToString();
        if (!long.TryParse(timestamp, out var ts) || nonce.Length is < 16 or > 128 || actor.Length == 0)
        {
            return AuthenticateResult.Fail("malformed LICK headers");
        }
        var now = clock.GetUtcNow();
        if (Math.Abs(now.ToUnixTimeSeconds() - ts) > Options.AllowedSkew.TotalSeconds)
        {
            return AuthenticateResult.Fail("LICK timestamp outside allowed skew");
        }

        req.EnableBuffering();
        string bodyDigest;
        using (var sha = SHA256.Create())
        {
            bodyDigest = Convert.ToHexStringLower(await sha.ComputeHashAsync(req.Body, Context.RequestAborted));
        }
        req.Body.Position = 0;

        var expected = Sign(Options.HmacKey, req.Method, req.Path + req.QueryString, timestamp, nonce, bodyDigest, actor);
        if (!CryptographicOperations.FixedTimeEquals(Encoding.ASCII.GetBytes(expected), Encoding.ASCII.GetBytes(signature.ToString())))
        {
            return AuthenticateResult.Fail("LICK signature mismatch");
        }

        using (var scope = scopes.CreateScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            db.Nonces.Add(new UsedNonce { Nonce = nonce, ExpiresAt = now + Options.AllowedSkew * 2 });
            try
            {
                await db.SaveChangesAsync(Context.RequestAborted);
            }
            catch (DbUpdateException)
            {
                return AuthenticateResult.Fail("LICK nonce replay");
            }
        }

        ActorAssertion? assertion;
        try
        {
            assertion = JsonSerializer.Deserialize<ActorAssertion>(Base64UrlDecode(actor), Actions.FabricJson.Options);
        }
        catch (Exception ex) when (ex is JsonException or FormatException)
        {
            return AuthenticateResult.Fail("malformed actor assertion");
        }
        if (assertion is null || string.IsNullOrWhiteSpace(assertion.Sub))
        {
            return AuthenticateResult.Fail("actor assertion missing subject");
        }

        var claims = new List<Claim>
        {
            new("sub", assertion.Sub),
            new("name", assertion.Name ?? assertion.Sub),
            new("tenant", string.IsNullOrWhiteSpace(assertion.Tenant) ? FabricActor.PlatformTenant : assertion.Tenant),
            new("auth_channel", "lick-portal"),
        };
        if (!string.IsNullOrWhiteSpace(assertion.Email))
        {
            claims.Add(new Claim("email", assertion.Email));
        }
        claims.AddRange((assertion.Roles ?? []).Select(r => new Claim("roles", r)));
        var principal = new ClaimsPrincipal(new ClaimsIdentity(claims, SchemeName, "name", "roles"));
        return AuthenticateResult.Success(new AuthenticationTicket(principal, SchemeName));
    }

    public static string Sign(string key, string method, string pathAndQuery, string timestamp, string nonce, string bodySha256Hex, string actor)
    {
        var canonical = string.Join('\n', method.ToUpperInvariant(), pathAndQuery, timestamp, nonce, bodySha256Hex, actor);
        return Convert.ToHexStringLower(HMACSHA256.HashData(Encoding.UTF8.GetBytes(key), Encoding.UTF8.GetBytes(canonical)));
    }

    private static byte[] Base64UrlDecode(string value)
    {
        var s = value.Replace('-', '+').Replace('_', '/');
        return Convert.FromBase64String(s.PadRight(s.Length + ((4 - (s.Length % 4)) % 4), '='));
    }

    private sealed record ActorAssertion(string Sub, string? Name, string? Email, string? Tenant, string[]? Roles);
}
