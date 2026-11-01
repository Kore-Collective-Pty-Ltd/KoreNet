using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Configuration;

namespace KoreNet.Common.Security;

/// <summary>
/// Role claims carried by service-to-service tokens for calls into the Fabric host.
/// </summary>
public static class FabricServiceRoles
{
    /// <summary>Required to submit crypto withdrawals through the Fabric crypto relay.</summary>
    public const string CryptoRelaySender = "fabric.crypto-relay.send";

    /// <summary>Identifies callers of the Fabric ops control-plane gRPC service.</summary>
    public const string OpsControlPlane = "fabric.ops-control-plane";
}

/// <summary>
/// Mints short-lived HS256 service tokens that validate against the KoreNet JWT contract
/// enforced by Common.Fabric (AddKoreNetJwtAuthentication): same secret chain, same
/// key-byte derivation (UTF-8, or raw bytes behind a "base64:" prefix), same issuer and
/// audience resolution. Fails closed: with no signing secret configured it throws rather
/// than letting a request go out unauthenticated.
/// </summary>
public sealed class ServiceTokenIssuer
{
    private static readonly string[] SecretEnvironmentVariables =
    {
        "KORENET_JWT_SECRET", "JWT__SecretKey", "JwtValidation__SecretKey", "JWT_SECRET", "JWT_SECRET_KEY",
    };

    private static readonly TimeSpan RenewBeforeExpiry = TimeSpan.FromSeconds(60);

    private readonly IConfiguration? _configuration;
    private readonly string _subject;
    private readonly string[] _roles;
    private readonly TimeSpan _lifetime;
    private readonly Func<DateTimeOffset> _clock;
    private readonly object _gate = new();
    private string? _cachedToken;
    private DateTimeOffset _cachedExpiry;

    public ServiceTokenIssuer(
        IConfiguration? configuration,
        string subject,
        IEnumerable<string> roles,
        TimeSpan? lifetime = null,
        Func<DateTimeOffset>? clock = null)
    {
        if (string.IsNullOrWhiteSpace(subject))
            throw new ArgumentException("Service token subject is required.", nameof(subject));

        _configuration = configuration;
        _subject = subject.Trim();
        _roles = (roles ?? Array.Empty<string>()).Where(r => !string.IsNullOrWhiteSpace(r)).Select(r => r.Trim()).ToArray();
        _lifetime = lifetime ?? TimeSpan.FromMinutes(5);
        if (_lifetime <= RenewBeforeExpiry)
            throw new ArgumentOutOfRangeException(nameof(lifetime), "Service token lifetime must exceed 60 seconds.");
        _clock = clock ?? (() => DateTimeOffset.UtcNow);
    }

    /// <summary>
    /// Returns a valid token, reusing the cached one until 60 seconds before it expires.
    /// </summary>
    /// <exception cref="InvalidOperationException">No JWT signing secret is configured.</exception>
    public string GetToken()
    {
        var now = _clock();
        lock (_gate)
        {
            if (_cachedToken is not null && now < _cachedExpiry - RenewBeforeExpiry)
                return _cachedToken;

            var expiry = now + _lifetime;
            _cachedToken = Mint(now, expiry);
            _cachedExpiry = expiry;
            return _cachedToken;
        }
    }

    private string Mint(DateTimeOffset issuedAt, DateTimeOffset expiresAt)
    {
        var keyBytes = GetKeyBytes(ResolveSecret());
        var issuer = Resolve("JwtValidation:Issuer", "JWT:Issuer") ?? "korenet.cloud";
        var audience = (Resolve("JwtValidation:Audience", "JWT:Audience") ?? "api.korenet.cloud")
            .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .FirstOrDefault() ?? "api.korenet.cloud";

        var header = new Dictionary<string, object>
        {
            ["alg"] = "HS256",
            ["typ"] = "JWT",
            ["kid"] = DeriveKeyId(keyBytes),
        };
        var payload = new Dictionary<string, object>
        {
            ["iss"] = issuer,
            ["aud"] = audience,
            ["sub"] = _subject,
            ["iat"] = issuedAt.ToUnixTimeSeconds(),
            ["nbf"] = issuedAt.ToUnixTimeSeconds(),
            ["exp"] = expiresAt.ToUnixTimeSeconds(),
            ["jti"] = Guid.NewGuid().ToString("N"),
            ["token_use"] = "service",
        };
        if (_roles.Length > 0)
            payload["role"] = _roles;

        var signingInput = $"{Base64Url(JsonSerializer.SerializeToUtf8Bytes(header))}.{Base64Url(JsonSerializer.SerializeToUtf8Bytes(payload))}";
        var signature = HMACSHA256.HashData(keyBytes, Encoding.ASCII.GetBytes(signingInput));
        return $"{signingInput}.{Base64Url(signature)}";
    }

    private string ResolveSecret()
    {
        foreach (var name in SecretEnvironmentVariables)
        {
            var value = Environment.GetEnvironmentVariable(name);
            if (!string.IsNullOrWhiteSpace(value))
                return value;
        }

        return Resolve("JwtValidation:SecretKey", "JWT:SecretKey")
            ?? throw new InvalidOperationException(
                "FAIL-CLOSED: no JWT signing secret is configured for service-to-service calls. "
                + "Provide KORENET_JWT_SECRET (or JWT__SecretKey) from Key Vault.");
    }

    private string? Resolve(params string[] keys)
    {
        if (_configuration is null)
            return null;
        foreach (var key in keys)
        {
            var value = _configuration[key];
            if (!string.IsNullOrWhiteSpace(value))
                return value;
        }
        return null;
    }

    // Must stay byte-identical to Common.Fabric.Auth.JwtValidationOptions.GetKeyBytes.
    internal static byte[] GetKeyBytes(string secret)
    {
        const string base64Prefix = "base64:";
        return secret.StartsWith(base64Prefix, StringComparison.Ordinal)
            ? Convert.FromBase64String(secret[base64Prefix.Length..])
            : Encoding.UTF8.GetBytes(secret);
    }

    // Must stay identical to Common.Fabric.Auth.JwtValidationOptions.DeriveKeyId.
    internal static string DeriveKeyId(byte[] keyBytes)
    {
        var hash = SHA256.HashData(keyBytes);
        return Convert.ToBase64String(hash, 0, 8).Replace('+', '-').Replace('/', '_').TrimEnd('=');
    }

    private static string Base64Url(byte[] data)
        => Convert.ToBase64String(data).TrimEnd('=').Replace('+', '-').Replace('/', '_');
}

/// <summary>
/// Attaches a <see cref="ServiceTokenIssuer"/> bearer token to outbound requests that do not
/// already carry an Authorization header. Works for REST clients and for gRPC channels
/// (set as the channel's HttpHandler), so in-cluster plaintext channels need no
/// insecure-call-credential override.
/// </summary>
public sealed class ServiceTokenHandler : DelegatingHandler
{
    private readonly ServiceTokenIssuer _issuer;

    public ServiceTokenHandler(ServiceTokenIssuer issuer)
    {
        _issuer = issuer ?? throw new ArgumentNullException(nameof(issuer));
    }

    public ServiceTokenHandler(ServiceTokenIssuer issuer, HttpMessageHandler innerHandler)
        : base(innerHandler)
    {
        _issuer = issuer ?? throw new ArgumentNullException(nameof(issuer));
    }

    protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        request.Headers.Authorization ??= new AuthenticationHeaderValue("Bearer", _issuer.GetToken());
        return base.SendAsync(request, cancellationToken);
    }
}
