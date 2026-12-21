using System;
using System.Collections.Generic;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.IdentityModel.Tokens;

namespace Common.Fabric.Auth;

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
    private static byte[]? _hmacKeyBytes;

    /// <summary>
    /// Maps standard JWT claim names to their ClaimTypes URI equivalents.
    /// The default JwtBearerHandler performs this mapping automatically;
    /// since we bypass it, we must replicate the mapping so that code
    /// using ClaimTypes.NameIdentifier, ClaimTypes.Role, ClaimTypes.Name,
    /// etc. finds the claims produced by this validator.
    /// </summary>
    private static readonly Dictionary<string, string> JwtToClaimTypeMap = new(StringComparer.Ordinal)
    {
        ["sub"] = ClaimTypes.NameIdentifier,
        ["name"] = ClaimTypes.Name,
        ["role"] = ClaimTypes.Role,
        ["email"] = ClaimTypes.Email,
        ["given_name"] = ClaimTypes.GivenName,
        ["family_name"] = ClaimTypes.Surname,
    };

    /// <summary>
    /// Initializes the validator with the raw HMAC key bytes.
    /// Must be called once at startup before any tokens are validated.
    /// </summary>
    public static void Initialize(byte[] hmacKeyBytes)
    {
        _hmacKeyBytes = hmacKeyBytes;
    }

    /// <summary>
    /// Validates an HMAC-SHA256 JWT token and returns a ClaimsPrincipal on success,
    /// or null if the token is not an HS256 token (so the default handler can try).
    /// Throws SecurityTokenException on validation failure (expired, bad signature, etc.).
    /// </summary>
    public static ClaimsPrincipal? ValidateHmacToken(string rawToken, TokenValidationParameters tvp)
    {
        if (_hmacKeyBytes == null)
            return null; // Not initialized

        return ValidateHmacToken(rawToken, tvp, _hmacKeyBytes);
    }

    /// <summary>
    /// Validates an HMAC-SHA256 JWT with caller-supplied key bytes. This keeps
    /// tenant-specific compatibility keys isolated from the default API key.
    /// </summary>
    public static ClaimsPrincipal? ValidateHmacToken(
        string rawToken,
        TokenValidationParameters tvp,
        byte[] hmacKeyBytes)
    {
        ArgumentNullException.ThrowIfNull(hmacKeyBytes);

        var parts = rawToken.Split('.');
        if (parts.Length != 3)
            return null;

        // Decode header to check algorithm
        var headerJson = Base64UrlDecode(parts[0]);
        using var headerDoc = JsonDocument.Parse(headerJson);
        var alg = headerDoc.RootElement.TryGetProperty("alg", out var algProp)
            ? algProp.GetString() : null;

        if (!string.Equals(alg, "HS256", StringComparison.OrdinalIgnoreCase))
            return null; // Not HMAC -- let default handler try

        // Verify signature using the raw HMAC key bytes resolved at startup
        var signatureInput = Encoding.ASCII.GetBytes($"{parts[0]}.{parts[1]}");
        var expectedSig = ComputeHmacSha256(hmacKeyBytes, signatureInput);
        var actualSig = Base64UrlDecodeBytes(parts[2]);

        if (!CryptographicOperations.FixedTimeEquals(expectedSig, actualSig))
            throw new SecurityTokenException("HMAC-SHA256 signature validation failed");

        return ValidatePayloadAndBuildPrincipal(Base64UrlDecode(parts[1]), tvp);
    }

    /// <summary>
    /// Validates an RS256 (RSA-SHA256) JWT token against a caller-supplied RSA
    /// public key — the asymmetric fleet-issuance path. The KoreNet jwt-issuance
    /// service mints RS256 tokens (issuer https://auth.korenet.cloud) signed with
    /// a Key Vault-held private key; the API only needs the PUBLIC key to verify
    /// them, so no symmetric secret is shared with callers.
    ///
    /// Returns a ClaimsPrincipal on success, or null if the token is not an RS256
    /// token (so other validators can try). Throws SecurityTokenException on
    /// validation failure — fail-closed: a token that LOOKS like a fleet token
    /// but fails signature/issuer/audience/lifetime validation is rejected, never
    /// passed through.
    /// </summary>
    public static ClaimsPrincipal? ValidateRsaToken(
        string rawToken,
        TokenValidationParameters tvp,
        RSA rsaPublicKey)
    {
        ArgumentNullException.ThrowIfNull(rsaPublicKey);

        var parts = rawToken.Split('.');
        if (parts.Length != 3)
            return null;

        // Decode header to check algorithm — only RS256 is accepted on this path.
        var headerJson = Base64UrlDecode(parts[0]);
        using var headerDoc = JsonDocument.Parse(headerJson);
        var alg = headerDoc.RootElement.TryGetProperty("alg", out var algProp)
            ? algProp.GetString() : null;

        if (!string.Equals(alg, "RS256", StringComparison.Ordinal))
            return null; // Not RS256 -- let other handlers try

        // Verify the RS256 signature: RSASSA-PKCS1-v1_5 with SHA-256.
        var signatureInput = Encoding.ASCII.GetBytes($"{parts[0]}.{parts[1]}");
        var actualSig = Base64UrlDecodeBytes(parts[2]);

        bool signatureValid;
        try
        {
            signatureValid = rsaPublicKey.VerifyData(
                signatureInput,
                actualSig,
                HashAlgorithmName.SHA256,
                RSASignaturePadding.Pkcs1);
        }
        catch (CryptographicException)
        {
            signatureValid = false;
        }

        if (!signatureValid)
            throw new SecurityTokenException("RS256 signature validation failed");

        return ValidatePayloadAndBuildPrincipal(Base64UrlDecode(parts[1]), tvp);
    }

    /// <summary>
    /// Shared post-signature validation: lifetime, issuer (ValidIssuer or any of
    /// ValidIssuers), audience allow-list, and ClaimsPrincipal construction.
    /// Used by both the HMAC and the RS256 validation paths so the claim contract
    /// is identical regardless of the signature algorithm.
    /// </summary>
    private static ClaimsPrincipal ValidatePayloadAndBuildPrincipal(string payloadJson, TokenValidationParameters tvp)
    {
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

            // Validate not-before (nbf) -- reject tokens that are not yet valid
            if (root.TryGetProperty("nbf", out var nbfProp))
            {
                var nbf = DateTimeOffset.FromUnixTimeSeconds(nbfProp.GetInt64());
                if (nbf.UtcDateTime.Subtract(tvp.ClockSkew) > DateTime.UtcNow)
                    throw new SecurityTokenException($"Token is not yet valid (nbf={nbf.UtcDateTime:O})");
            }
        }

        // Validate issuer — accepts ValidIssuer (single) OR any entry in
        // ValidIssuers, mirroring the audience allow-list behaviour.
        if (tvp.ValidateIssuer)
        {
            var iss = root.TryGetProperty("iss", out var issProp) ? issProp.GetString() : null;
            var issOk = string.Equals(iss, tvp.ValidIssuer, StringComparison.Ordinal);
            if (!issOk && tvp.ValidIssuers != null)
            {
                foreach (var validIssuer in tvp.ValidIssuers)
                {
                    if (string.Equals(iss, validIssuer, StringComparison.Ordinal))
                    {
                        issOk = true;
                        break;
                    }
                }
            }
            if (!issOk)
                throw new SecurityTokenException($"Invalid issuer: '{iss}'");
        }

        // Validate audience (supports both string and array per RFC 7519 section 4.1.3).
        // Accepts a match against EITHER TokenValidationParameters.ValidAudience (single)
        // or any entry in ValidAudiences (comma-separated allow-list) so a gateway
        // configured with "api.korenet.cloud,korenet-sovereign" honours tokens minted
        // for either audience.
        if (tvp.ValidateAudience)
        {
            var accepted = new HashSet<string>(StringComparer.Ordinal);
            if (!string.IsNullOrEmpty(tvp.ValidAudience)) accepted.Add(tvp.ValidAudience);
            if (tvp.ValidAudiences != null)
            {
                foreach (var a in tvp.ValidAudiences)
                    if (!string.IsNullOrEmpty(a)) accepted.Add(a);
            }

            bool audOk = false;
            string? audSeen = null;
            if (root.TryGetProperty("aud", out var audProp))
            {
                if (audProp.ValueKind == JsonValueKind.String)
                {
                    audSeen = audProp.GetString();
                    audOk = audSeen != null && accepted.Contains(audSeen);
                }
                else if (audProp.ValueKind == JsonValueKind.Array)
                {
                    foreach (var item in audProp.EnumerateArray())
                    {
                        var v = item.GetString();
                        if (audSeen == null) audSeen = v;
                        if (v != null && accepted.Contains(v)) { audOk = true; break; }
                    }
                }
            }
            if (!audOk)
                throw new SecurityTokenException($"Invalid audience: '{audSeen}'");
        }

        // Build ClaimsPrincipal from payload — expand JSON array claims
        // (e.g. "role": ["admin","user"]) into individual Claim objects
        // so that User.IsInRole() and [Authorize(Roles=...)] work correctly.
        // Additionally, emit mapped ClaimTypes URIs (e.g. sub → ClaimTypes.NameIdentifier)
        // so code using ClaimTypes.* constants finds the claims.
        var claims = new List<Claim>();
        foreach (var prop in root.EnumerateObject())
        {
            var mappedType = JwtToClaimTypeMap.GetValueOrDefault(prop.Name);

            if (prop.Value.ValueKind == JsonValueKind.Array)
            {
                foreach (var item in prop.Value.EnumerateArray())
                {
                    var itemValue = item.ValueKind == JsonValueKind.String
                        ? item.GetString() ?? string.Empty
                        : item.GetRawText();
                    claims.Add(new Claim(prop.Name, itemValue));
                    if (mappedType != null)
                        claims.Add(new Claim(mappedType, itemValue));
                }
            }
            else
            {
                var value = prop.Value.ValueKind == JsonValueKind.String
                    ? prop.Value.GetString() ?? string.Empty
                    : prop.Value.GetRawText();
                claims.Add(new Claim(prop.Name, value));
                if (mappedType != null)
                    claims.Add(new Claim(mappedType, value));
            }
        }

        // Use ClaimTypes.NameIdentifier and ClaimTypes.Role as the identity's
        // nameType/roleType so User.Identity.Name and User.IsInRole() work
        // with the mapped URI claims.
        var identity = new ClaimsIdentity(claims, "Bearer", ClaimTypes.NameIdentifier, ClaimTypes.Role);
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
