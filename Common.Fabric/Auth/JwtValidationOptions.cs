using System;
using System.Text;
using Microsoft.IdentityModel.Tokens;


namespace Common.Fabric.Auth
{
    public sealed class JwtValidationOptions
    {
        public string Issuer { get; set; } = "https://korenet.cloud";
        public string Audience { get; set; } = "https://api.korenet.cloud";
        public string JwksUri { get; set; } = "https://api.korenet.cloud/.well-known/jwks.json";
        public bool RequireHttpsMetadata { get; set; } = true;
        
        public string SecretKey => Environment.GetEnvironmentVariable("JwtValidation__SecretKey")
                                    ?? Environment.GetEnvironmentVariable("JWT_SECRET")
                                    ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY")
                                    ?? string.Empty;

        public static TokenValidationParameters CreateTokenValidationParameters(JwtValidationOptions options)
        {
            var secret = Environment.GetEnvironmentVariable("JwtValidation__SecretKey")
                         ?? Environment.GetEnvironmentVariable("JWT_SECRET")
                         ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY")
                         ?? string.Empty;

            var signingKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(secret));

            return new TokenValidationParameters
            {
                ValidateIssuer = true,
                ValidIssuer = options?.Issuer ?? "https://korenet.cloud",
                ValidateAudience = true,
                ValidAudience = options?.Audience ?? "https://api.korenet.cloud",
                ValidateIssuerSigningKey = true,
                IssuerSigningKey = signingKey,
                RequireExpirationTime = true,
                ValidateLifetime = true,
                RequireSignedTokens = true,
                ClockSkew = TimeSpan.FromMinutes(2)
            };
        }
    }
}
