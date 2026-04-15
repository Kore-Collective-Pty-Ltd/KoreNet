using System;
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
        /// Default JWT secret key for KoreNet production systems.
        /// Can be overridden via environment variables or configuration.
        /// </summary>
        public const string DefaultSecretKey = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade";

        /// <summary>
        /// Creates TokenValidationParameters with proper HMAC-SHA256 validation.
        /// Supports multiple secret key formats (base64, double-base64, plain text).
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
        /// Detects base64-encoded secrets (e.g. from JWT_SECRET env var) and decodes
        /// them to raw bytes. Plain text secrets are converted via UTF-8 encoding.
        /// This ensures consistent key material regardless of the secret format.
        /// </summary>
        public static byte[] GetKeyBytes(string secret)
        {
            // Try base64 decode first — secrets from environment variables (e.g. JWT_SECRET)
            // are often base64-encoded 32-byte keys. If the secret is valid base64 and
            // decodes to a reasonable HMAC key size (16-64 bytes), use the decoded bytes.
            // Otherwise fall back to raw UTF-8 for plain text secrets like DefaultSecretKey.
            if (secret.Length % 4 == 0 && secret.Length >= 16)
            {
                try
                {
                    byte[] decoded = Convert.FromBase64String(secret);
                    if (decoded.Length >= 16 && decoded.Length <= 64)
                        return decoded;
                }
                catch (FormatException)
                {
                    // Not valid base64, fall through to UTF-8
                }
            }

            return Encoding.UTF8.GetBytes(secret);
        }
    }
}
