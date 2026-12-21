using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using Microsoft.IdentityModel.Tokens;


namespace Common.Fabric.Auth
{
    public sealed class JwtValidationOptions
    {
        public string Issuer { get; set; } = "korenet.cloud";
        public string Audience { get; set; } = "api.korenet.cloud";
        public string JwksUri { get; set; } = "https://api.korenet.cloud/.well-known/jwks.json";
        public bool RequireHttpsMetadata { get; set; } = false;
        public string SecretKey { get; set; } = string.Empty;

        /// <summary>
        /// SECURITY (fail-closed): the hardcoded JWT default has been REMOVED. Accessing
        /// this member throws. The signing key MUST be supplied via environment/Key Vault
        /// (KORENET_JWT_SECRET / JWT__SecretKey). Legacy call sites of the form
        /// "&lt;config&gt; ?? DefaultSecretKey" now short-circuit when the key is
        /// configured (normal case), and FAIL CLOSED (throw) when it is absent — rather
        /// than silently trusting a well-known key that anyone with the source could use
        /// to mint valid tokens. This member is retained only so those call sites keep
        /// compiling; do not reintroduce a literal default.
        /// </summary>
        public static string DefaultSecretKey =>
            throw new InvalidOperationException(
                "FAIL-CLOSED: no JWT signing secret is configured and the hardcoded default "
                + "has been removed for security. Configure the signing key via Key Vault "
                + "(KORENET_JWT_SECRET / JWT__SecretKey).");

        /// <summary>
        /// Resolves the JWT secret from environment variables, configuration, or default.
        /// Resolution order: KORENET_JWT_SECRET → JWT__SecretKey → JwtValidation__SecretKey
        /// → JWT_SECRET → JWT_SECRET_KEY → options.SecretKey → DefaultSecretKey.
        /// Centralised here so callers (CreateTokenValidationParameters,
        /// JwtAuthenticationExtensions, ServiceJwtTokenHandler) share one chain.
        /// </summary>
        public static string ResolveSecret(JwtValidationOptions? options = null)
        {
            return Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
                   ?? Environment.GetEnvironmentVariable("JWT__SecretKey")
                   ?? Environment.GetEnvironmentVariable("JwtValidation__SecretKey")
                   ?? Environment.GetEnvironmentVariable("JWT_SECRET")
                   ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY")
                   ?? (string.IsNullOrEmpty(options?.SecretKey) ? null : options!.SecretKey)
                   ?? DefaultSecretKey;
        }

        /// <summary>
        /// Creates TokenValidationParameters with proper HMAC-SHA256 validation.
        /// Secret resolution: env vars → IConfiguration → DefaultSecretKey.
        /// Key bytes derived via GetKeyBytes (UTF-8 default, opt-in base64: prefix).
        /// </summary>
        public static TokenValidationParameters CreateTokenValidationParameters(JwtValidationOptions? options = null)
        {
            var secret = ResolveSecret(options);

            byte[] keyBytes = GetKeyBytes(secret);
            var signingKey = new SymmetricSecurityKey(keyBytes)
            {
                // Deterministic KeyId derived from the key material. IdentityModel's
                // JsonWebTokenHandler rejects tokens whose kid header doesn't match
                // any IssuerSigningKey.KeyId (IDX10517). By assigning a stable KeyId
                // here and including the same kid in outgoing tokens
                // (ServiceJwtTokenHandler), the kid-match succeeds on all .NET versions.
                KeyId = DeriveKeyId(keyBytes)
            };

            // Audience may be a single value ("api.korenet.cloud") or a comma-separated
            // allow-list ("api.korenet.cloud,korenet-sovereign"). Splitting into
            // ValidAudiences lets the gateway accept tokens minted for EITHER audience
            // without re-minting existing per-agent JWTs. A single value is fully
            // backward-compatible (the list collapses to one entry).
            var audienceRaw = options?.Audience ?? "api.korenet.cloud";
            var audiences = new List<string>();
            foreach (var a in audienceRaw.Split(','))
            {
                var trimmed = a.Trim();
                if (trimmed.Length > 0) audiences.Add(trimmed);
            }
            if (audiences.Count == 0) audiences.Add("api.korenet.cloud");

            return new TokenValidationParameters
            {
                ValidateIssuer = true,
                ValidIssuer = options?.Issuer ?? "korenet.cloud",
                ValidateAudience = true,
                ValidAudience = audiences[0],
                ValidAudiences = audiences,
                ValidateIssuerSigningKey = true,
                IssuerSigningKey = signingKey,
                // IssuerSigningKeyResolver bypasses kid-matching entirely — returns
                // our HMAC key regardless of the token's kid header value (or absence).
                // ASP.NET Core 10's framework-bundled IdentityModel may override the
                // KeyId we set above, so the resolver is the reliable fallback for
                // kid-less tokens from external callers.
                IssuerSigningKeyResolver = (token, securityToken, kid, parameters) =>
                    new List<SecurityKey> { signingKey },
                TryAllIssuerSigningKeys = true,
                RequireExpirationTime = true,
                ValidateLifetime = true,
                RequireSignedTokens = true,
                ClockSkew = TimeSpan.FromMinutes(5)
            };
        }

        /// <summary>
        /// Derives a deterministic, collision-resistant KeyId from the raw key bytes.
        /// This is a truncated Base64url-encoded SHA-256 hash of the key material.
        /// </summary>
        public static string DeriveKeyId(byte[] keyBytes)
        {
            byte[] hash = SHA256.HashData(keyBytes);
            return Convert.ToBase64String(hash, 0, 8)
                .Replace('+', '-').Replace('/', '_').TrimEnd('=');
        }

        /// <summary>
        /// Converts a secret string to proper key bytes for HMAC-SHA256 signing.
        /// Uses raw UTF-8 bytes by default. If the secret is prefixed with "base64:",
        /// the remainder is base64-decoded to raw bytes. This opt-in convention avoids
        /// silent backward-incompatible changes to key material — Python scripts and
        /// other services that use secret.encode('utf-8') continue to work unchanged.
        /// </summary>
        public static byte[] GetKeyBytes(string secret)
        {
            // Opt-in base64 decoding: if the secret starts with "base64:" prefix,
            // strip the prefix and decode the remainder. This is explicit and deterministic,
            // avoiding heuristic detection that could silently change key material for
            // existing callers (AuthController, Python scripts, ServiceJwtTokenHandler, etc.).
            const string base64Prefix = "base64:";
            if (secret.StartsWith(base64Prefix, StringComparison.Ordinal))
            {
                string encoded = secret[base64Prefix.Length..];
                return Convert.FromBase64String(encoded);
            }

            // Default: raw UTF-8 bytes — matches AuthController.GenerateSessionToken,
            // Python scripts using jwt_secret.encode('utf-8'), and all existing callers.
            return Encoding.UTF8.GetBytes(secret);
        }
    }
}
