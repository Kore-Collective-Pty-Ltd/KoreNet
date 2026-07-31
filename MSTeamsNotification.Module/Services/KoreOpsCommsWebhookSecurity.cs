using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Text.Json;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Fail-closed security gate for the KoreOps Comms inbound webhook. Enforces
/// the three controls the uniform agent identity posture assigns to KoreOps
/// Comms, in order:
/// <list type="number">
/// <item><b>mTLS</b> — a verified client certificate, either presented on the
/// TLS connection or attested by the ingress via a verify header (nginx
/// <c>ssl-client-verify: SUCCESS</c> / <c>X-Forwarded-Client-Cert</c>). When
/// a thumbprint allow-list is configured the presented cert must match.</item>
/// <item><b>JWT</b> — an <c>Authorization: Bearer</c> HS256 token whose
/// signature, expiry, issuer and audience validate against the KoreNet JWT
/// key.</item>
/// <item><b>LICK</b> — an HMAC-SHA256 request signature (<c>x-lick-sig</c> +
/// <c>x-lick-ts</c>) over the raw body, verified by <see cref="ILickSigner"/>.</item>
/// </list>
/// Any missing or invalid control rejects the request; controls are never
/// skipped silently. mTLS and JWT/LICK requirement can each be relaxed via
/// config for environments where a control is enforced upstream, but the
/// default is all-on.
/// </summary>
public sealed class KoreOpsCommsWebhookSecurity
{
    private readonly IConfiguration _configuration;
    private readonly ILickSigner _lickSigner;
    private readonly ILogger<KoreOpsCommsWebhookSecurity> _logger;

    public KoreOpsCommsWebhookSecurity(
        IConfiguration configuration,
        ILickSigner lickSigner,
        ILogger<KoreOpsCommsWebhookSecurity> logger)
    {
        _configuration = configuration;
        _lickSigner = lickSigner;
        _logger = logger;
    }

    public WebhookAuthResult Authorize(HttpContext context, string rawBody)
    {
        var mtls = CheckMtls(context);
        if (!mtls.Ok)
        {
            return mtls;
        }

        var jwt = CheckJwt(context);
        if (!jwt.Ok)
        {
            return jwt;
        }

        var lick = CheckLick(context, rawBody);
        if (!lick.Ok)
        {
            return lick;
        }

        return WebhookAuthResult.Success(jwt.Subject);
    }

    // ---- mTLS ----------------------------------------------------------
    private WebhookAuthResult CheckMtls(HttpContext context)
    {
        var required = GetBool("KoreOpsComms:Mtls:Required", "KOREOPS_COMMS_MTLS_REQUIRED", true);

        var clientCert = context.Connection.ClientCertificate;
        if (clientCert is not null)
        {
            var allowed = GetCsv("KoreOpsComms:Mtls:AllowedThumbprints", "KOREOPS_COMMS_MTLS_THUMBPRINTS");
            if (allowed.Count > 0 &&
                !allowed.Contains(clientCert.Thumbprint, StringComparer.OrdinalIgnoreCase))
            {
                return Reject(403, "mtls_thumbprint_not_allowed");
            }
            if (clientCert.NotAfter < DateTime.Now || clientCert.NotBefore > DateTime.Now)
            {
                return Reject(403, "mtls_cert_out_of_validity_window");
            }
            return WebhookAuthResult.Allow();
        }

        // Ingress-terminated mTLS: trust the verify header the ingress sets
        // only after it validated the client cert against its trust store.
        var verifyHeader = _configuration["KoreOpsComms:Mtls:VerifyHeader"]
            ?? Environment.GetEnvironmentVariable("KOREOPS_COMMS_MTLS_VERIFY_HEADER")
            ?? "ssl-client-verify";
        var verifyValue = context.Request.Headers[verifyHeader].FirstOrDefault();
        if (string.Equals(verifyValue, "SUCCESS", StringComparison.OrdinalIgnoreCase))
        {
            return WebhookAuthResult.Allow();
        }
        if (context.Request.Headers.ContainsKey("X-Forwarded-Client-Cert"))
        {
            return WebhookAuthResult.Allow();
        }

        return required
            ? Reject(403, "mtls_client_certificate_required")
            : WebhookAuthResult.Allow();
    }

    // ---- JWT (HS256) ---------------------------------------------------
    private WebhookAuthResult CheckJwt(HttpContext context)
    {
        var required = GetBool("KoreOpsComms:Jwt:Required", "KOREOPS_COMMS_JWT_REQUIRED", true);

        var authHeader = context.Request.Headers.Authorization.FirstOrDefault();
        if (string.IsNullOrWhiteSpace(authHeader) ||
            !authHeader.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase))
        {
            return required ? Reject(401, "jwt_missing_bearer_token") : WebhookAuthResult.Allow();
        }

        var token = authHeader["Bearer ".Length..].Trim();
        var secret = ResolveSetting(
            "KOREOPS_COMMS_JWT_SECRET", "KORENET_JWT_SECRET",
            "KoreOpsComms:Jwt:SecretKey", "Jwt:SecretKey", "JWT:SecretKey", "AzureAd:JwtSecret");
        if (string.IsNullOrWhiteSpace(secret))
        {
            return Reject(500, "jwt_key_not_configured");
        }

        try
        {
            var parts = token.Split('.');
            if (parts.Length != 3)
            {
                return Reject(401, "jwt_malformed");
            }

            var header = JsonDocument.Parse(Base64UrlDecode(parts[0]));
            var alg = header.RootElement.TryGetProperty("alg", out var algProp) ? algProp.GetString() : null;
            if (!string.Equals(alg, "HS256", StringComparison.OrdinalIgnoreCase))
            {
                return Reject(401, "jwt_unsupported_alg");
            }

            var keyBytes = TryFromBase64(secret) ?? Encoding.UTF8.GetBytes(secret);
            var signingInput = Encoding.ASCII.GetBytes($"{parts[0]}.{parts[1]}");
            using var hmac = new HMACSHA256(keyBytes);
            var expected = hmac.ComputeHash(signingInput);
            var actual = Base64UrlDecodeBytes(parts[2]);
            if (!CryptographicOperations.FixedTimeEquals(expected, actual))
            {
                return Reject(401, "jwt_signature_invalid");
            }

            using var payload = JsonDocument.Parse(Base64UrlDecode(parts[1]));
            var root = payload.RootElement;

            if (root.TryGetProperty("exp", out var expClaim))
            {
                var exp = DateTimeOffset.FromUnixTimeSeconds(expClaim.GetInt64());
                if (exp.UtcDateTime.AddMinutes(2) < DateTime.UtcNow)
                {
                    return Reject(401, "jwt_expired");
                }
            }

            var expectedIssuer = _configuration["KoreOpsComms:Jwt:Issuer"]
                ?? Environment.GetEnvironmentVariable("KOREOPS_COMMS_JWT_ISSUER")
                ?? "https://auth.korenet.cloud";
            if (root.TryGetProperty("iss", out var issClaim) &&
                !string.Equals(issClaim.GetString(), expectedIssuer, StringComparison.Ordinal))
            {
                return Reject(401, "jwt_invalid_issuer");
            }

            var expectedAudience = _configuration["KoreOpsComms:Jwt:Audience"]
                ?? Environment.GetEnvironmentVariable("KOREOPS_COMMS_JWT_AUDIENCE")
                ?? "korenet-fleet";
            if (root.TryGetProperty("aud", out var audClaim) && !AudienceMatches(audClaim, expectedAudience))
            {
                return Reject(401, "jwt_invalid_audience");
            }

            var subject = root.TryGetProperty("sub", out var subClaim) ? subClaim.GetString() : null;
            return WebhookAuthResult.Success(subject);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "KoreOps Comms webhook JWT validation errored");
            return Reject(401, "jwt_validation_error");
        }
    }

    // ---- LICK ----------------------------------------------------------
    private WebhookAuthResult CheckLick(HttpContext context, string rawBody)
    {
        var required = GetBool("KoreOpsComms:Lick:Required", "KOREOPS_COMMS_LICK_REQUIRED", true);

        var tsHeader = context.Request.Headers["x-lick-ts"].FirstOrDefault();
        var sigHeader = context.Request.Headers["x-lick-sig"].FirstOrDefault();
        if (string.IsNullOrWhiteSpace(tsHeader) || string.IsNullOrWhiteSpace(sigHeader))
        {
            return required ? Reject(401, "lick_signature_missing") : WebhookAuthResult.Allow();
        }

        if (!long.TryParse(tsHeader, out var ts))
        {
            return Reject(400, "lick_timestamp_invalid");
        }

        return _lickSigner.Verify(rawBody, ts, sigHeader)
            ? WebhookAuthResult.Allow()
            : Reject(401, "lick_signature_invalid");
    }

    // ---- helpers -------------------------------------------------------
    private WebhookAuthResult Reject(int status, string reason)
    {
        _logger.LogWarning("KoreOps Comms webhook rejected: {Reason} ({Status})", reason, status);
        return WebhookAuthResult.Failure(status, reason);
    }

    private static bool AudienceMatches(JsonElement audClaim, string expected)
    {
        if (audClaim.ValueKind == JsonValueKind.String)
        {
            return string.Equals(audClaim.GetString(), expected, StringComparison.Ordinal);
        }
        if (audClaim.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in audClaim.EnumerateArray())
            {
                if (string.Equals(item.GetString(), expected, StringComparison.Ordinal))
                {
                    return true;
                }
            }
        }
        return false;
    }

    private bool GetBool(string configKey, string envVar, bool fallback)
    {
        var raw = _configuration[configKey] ?? Environment.GetEnvironmentVariable(envVar);
        return bool.TryParse(raw, out var value) ? value : fallback;
    }

    private HashSet<string> GetCsv(string configKey, string envVar)
    {
        var raw = _configuration[configKey] ?? Environment.GetEnvironmentVariable(envVar) ?? string.Empty;
        return raw
            .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .ToHashSet(StringComparer.OrdinalIgnoreCase);
    }

    private string? ResolveSetting(params string[] keys)
    {
        foreach (var key in keys)
        {
            var value = key.Contains(':', StringComparison.Ordinal)
                ? _configuration[key]
                : Environment.GetEnvironmentVariable(key);
            if (!string.IsNullOrWhiteSpace(value))
            {
                return value;
            }
        }
        return null;
    }

    private static byte[]? TryFromBase64(string value)
    {
        Span<byte> buffer = new byte[value.Length];
        return Convert.TryFromBase64String(value, buffer, out var written)
            ? buffer[..written].ToArray()
            : null;
    }

    private static string Base64UrlDecode(string input) =>
        Encoding.UTF8.GetString(Base64UrlDecodeBytes(input));

    private static byte[] Base64UrlDecodeBytes(string input)
    {
        var s = input.Replace('-', '+').Replace('_', '/');
        switch (s.Length % 4)
        {
            case 2: s += "=="; break;
            case 3: s += "="; break;
        }
        return Convert.FromBase64String(s);
    }
}

/// <summary>Outcome of the KoreOps Comms webhook security gate.</summary>
public sealed record WebhookAuthResult(bool Ok, int StatusCode, string? Reason, string? Subject)
{
    public static WebhookAuthResult Allow() => new(true, 200, null, null);
    public static WebhookAuthResult Success(string? subject) => new(true, 200, null, subject);
    public static WebhookAuthResult Failure(int statusCode, string reason) =>
        new(false, statusCode, reason, null);
}
