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
                         ?? options?.SecretKey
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
                ClockSkew = TimeSpan.FromMinutes(5)
            };
        }

        /// <summary>
        /// Converts a secret string to proper key bytes for HMAC-SHA256 signing.
        /// Handles base64, double-base64, and plain text formats.
        /// Ensures key length is valid (16, 24, or 32 bytes) by hashing if needed.
        /// </summary>
        public static byte[] GetKeyBytes(string secret)
        {
            byte[] keyBytes;

            try
            {
                var decodedSecret = Convert.FromBase64String(secret);
                var secretString = Encoding.UTF8.GetString(decodedSecret);
                keyBytes = Convert.FromBase64String(secretString);
            }
            catch
            {
                try
                {
                    keyBytes = Convert.FromBase64String(secret);
                }
                catch
                {
                    keyBytes = Encoding.UTF8.GetBytes(secret);
                }
            }

            if (keyBytes.Length != 16 && keyBytes.Length != 24 && keyBytes.Length != 32)
            {
                using var sha256 = SHA256.Create();
                keyBytes = sha256.ComputeHash(keyBytes);
            }

            return keyBytes;
        }
    }
}
