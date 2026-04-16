using System;
using System.Collections.Generic;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.IdentityModel.Tokens;

namespace KoreOrchestrator.Module.Services.Implementations;

/// <summary>
/// Validates HMAC-SHA256 JWT tokens using raw System.Security.Cryptography,
/// bypassing Microsoft.IdentityModel entirely.
///
/// ASP.NET Core 10's shared-framework bundles its own IdentityModel assemblies
/// whose JsonWebTokenHandler rejects kid-less HMAC tokens with IDX10517 and
/// ignores IssuerSigningKeyResolver, KeyId, and TryAllIssuerSigningKeys.
/// This validator is invoked from JwtBearerEvents.OnMessageReceived before
/// the framework handler runs, so it resolves the token without kid-matching.
/// </summary>
public static class JwtManualValidator
{
    /// <summary>
    /// Validates an HMAC-SHA256 JWT token and returns a ClaimsPrincipal on success,
    /// or null if the token is not an HS256 token (so the default handler can try).
    /// Throws SecurityTokenException on validation failure (expired, bad signature, etc.).
    /// </summary>
    /// <summary>
    /// The raw HMAC key bytes, resolved once at startup from the same secret
    /// chain as JwtValidationOptions.CreateTokenValidationParameters.
    /// Stored separately because the framework-bundled SymmetricSecurityKey
    /// may not expose .Key reliably.
    /// </summary>
    private static byte[]? _hmacKeyBytes;

    /// <summary>
    /// Initializes the validator with the raw HMAC key bytes.
    /// Must be called once at startup before any tokens are validated.
    /// </summary>
    public static void Initialize(byte[] hmacKeyBytes)
    {
        _hmacKeyBytes = hmacKeyBytes;
    }

    public static ClaimsPrincipal? ValidateHmacToken(string rawToken, TokenValidationParameters tvp)
    {
        if (_hmacKeyBytes == null)
            return null; // Not initialized

        var parts = rawToken.Split('.');
        if (parts.Length != 3)
            return null;

        // Decode header to check algorithm
        var headerJson = Base64UrlDecode(parts[0]);
        using var headerDoc = JsonDocument.Parse(headerJson);
        var alg = headerDoc.RootElement.TryGetProperty("alg", out var algProp)
            ? algProp.GetString() : null;

        if (!string.Equals(alg, "HS256", StringComparison.OrdinalIgnoreCase))
            return null; // Not HMAC — let default handler try

        // Verify signature using the raw HMAC key bytes resolved at startup
        var signatureInput = Encoding.ASCII.GetBytes($"{parts[0]}.{parts[1]}");
        var expectedSig = ComputeHmacSha256(_hmacKeyBytes, signatureInput);
        var actualSig = Base64UrlDecodeBytes(parts[2]);

        if (!CryptographicOperations.FixedTimeEquals(expectedSig, actualSig))
            throw new SecurityTokenException("HMAC-SHA256 signature validation failed");

        // Decode payload and validate claims
        var payloadJson = Base64UrlDecode(parts[1]);
        using var payloadDoc = JsonDocument.Parse(payloadJson);
        var root = payloadDoc.RootElement;

        // Validate expiration
        if (tvp.ValidateLifetime)
        {
            if (root.TryGetProperty("exp", out var expProp))
            {
                var exp = DateTimeOffset.FromUnixTimeSeconds(expProp.GetInt64());
                if (exp.UtcDateTime.Add(tvp.ClockSkew) < DateTime.UtcNow)
                    throw new SecurityTokenExpiredException($"Token expired at {exp.UtcDateTime:O}");
            }
            else if (tvp.RequireExpirationTime)
            {
                throw new SecurityTokenException("Token has no expiration claim");
            }
        }

        // Validate issuer
        if (tvp.ValidateIssuer)
        {
            var iss = root.TryGetProperty("iss", out var issProp) ? issProp.GetString() : null;
            if (!string.Equals(iss, tvp.ValidIssuer, StringComparison.Ordinal))
                throw new SecurityTokenException($"Invalid issuer: '{iss}'");
        }

        // Validate audience
        if (tvp.ValidateAudience)
        {
            var aud = root.TryGetProperty("aud", out var audProp) ? audProp.GetString() : null;
            if (!string.Equals(aud, tvp.ValidAudience, StringComparison.Ordinal))
                throw new SecurityTokenException($"Invalid audience: '{aud}'");
        }

        // Build ClaimsPrincipal from payload
        var claims = new List<Claim>();
        foreach (var prop in root.EnumerateObject())
        {
            var value = prop.Value.ValueKind == JsonValueKind.String
                ? prop.Value.GetString() ?? string.Empty
                : prop.Value.GetRawText();
            claims.Add(new Claim(prop.Name, value));
        }

        var identity = new ClaimsIdentity(claims, "Bearer", "sub", "role");
        return new ClaimsPrincipal(identity);
    }

    private static byte[] ComputeHmacSha256(byte[] key, byte[] data)
    {
        using var hmac = new HMACSHA256(key);
        return hmac.ComputeHash(data);
    }

    private static string Base64UrlDecode(string input)
    {
        return Encoding.UTF8.GetString(Base64UrlDecodeBytes(input));
    }

    private static byte[] Base64UrlDecodeBytes(string input)
    {
        var padded = input.Replace('-', '+').Replace('_', '/');
        switch (padded.Length % 4)
        {
            case 2: padded += "=="; break;
            case 3: padded += "="; break;
        }
        return Convert.FromBase64String(padded);
    }
}
