using System;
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
        /// Default JWT secret key for KoreNet production systems.
        /// Can be overridden via environment variables or configuration.
        /// </summary>
        public const string DefaultSecretKey = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade";

        /// <summary>
        /// Creates TokenValidationParameters with proper HMAC-SHA256 validation.
        /// Secret resolution: env vars → IConfiguration → DefaultSecretKey.
        /// Key bytes derived via GetKeyBytes (UTF-8 default, opt-in base64: prefix).
        /// </summary>
        public static TokenValidationParameters CreateTokenValidationParameters(JwtValidationOptions? options = null)
        {
            var secret = Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
                         ?? Environment.GetEnvironmentVariable("JWT__SecretKey")
                         ?? Environment.GetEnvironmentVariable("JwtValidation__SecretKey")
                         ?? Environment.GetEnvironmentVariable("JWT_SECRET")
                         ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY")
                         ?? (string.IsNullOrEmpty(options?.SecretKey) ? null : options!.SecretKey)
                         ?? DefaultSecretKey;

            byte[] keyBytes = GetKeyBytes(secret);

            return new TokenValidationParameters
            {
                ValidateIssuer = true,
                ValidIssuer = options?.Issuer ?? "korenet.cloud",
                ValidateAudience = true,
                ValidAudience = options?.Audience ?? "api.korenet.cloud",
                ValidateIssuerSigningKey = true,
                IssuerSigningKey = new SymmetricSecurityKey(keyBytes),
                RequireExpirationTime = true,
                ValidateLifetime = true,
                RequireSignedTokens = true,
                ClockSkew = TimeSpan.FromMinutes(5),
                // Try all configured signing keys regardless of the token's kid header.
                // Without this, tokens with a kid that doesn't match the SymmetricSecurityKey's
                // KeyId (which is empty for HMAC keys) are rejected with IDX10503/IDX10517,
                // even though the key itself is correct. This is required for service-to-service
                // JWT auth where the ServiceJwtTokenHandler issues tokens.
                TryAllIssuerSigningKeys = true
            };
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
