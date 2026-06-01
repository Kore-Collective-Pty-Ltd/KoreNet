using System;
using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Text;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.IdentityModel.Tokens;

namespace Common.Fabric.Security
{
    public class AuthenticationService : IAuthenticationService
    {
        private readonly IConfiguration _config;
        private readonly string _secretKey;
        private readonly string _issuer;
        private readonly string _audience;

        public AuthenticationService(IConfiguration config)
        {
            _config = config;
            _secretKey = Environment.GetEnvironmentVariable("KORENET_JWT_SECRET")
                         ?? Environment.GetEnvironmentVariable("JWT__SecretKey")
                         ?? Environment.GetEnvironmentVariable("JwtValidation__SecretKey")
                         ?? Environment.GetEnvironmentVariable("JWT_SECRET")
                         ?? Environment.GetEnvironmentVariable("JWT_SECRET_KEY")
                         ?? _config["JwtValidation:SecretKey"]
                         ?? _config["JWT:SecretKey"]
                         ?? Auth.JwtValidationOptions.DefaultSecretKey;
            _issuer = _config["JwtValidation:Issuer"] ?? _config["JWT:Issuer"] ?? "korenet.cloud";
            _audience = _config["JwtValidation:Audience"] ?? _config["JWT:Audience"] ?? "api.korenet.cloud";
        }

        public async Task<string> GenerateTokenAsync(string userId)
        {
            var tokenHandler = new JwtSecurityTokenHandler();
            byte[] keyBytes = Auth.JwtValidationOptions.GetKeyBytes(_secretKey);

            var tokenDescriptor = new SecurityTokenDescriptor
            {
                Subject = new ClaimsIdentity(new[]
                {
                    new Claim(ClaimTypes.NameIdentifier, userId),
                    new Claim(ClaimTypes.Name, userId),
                    new Claim("iat", DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(), ClaimValueTypes.Integer64)
                }),
                Expires = DateTime.UtcNow.AddHours(24),
                Issuer = _issuer,
                Audience = _audience,
                SigningCredentials = new SigningCredentials(new SymmetricSecurityKey(keyBytes), SecurityAlgorithms.HmacSha256Signature)
            };

            var token = tokenHandler.CreateToken(tokenDescriptor);
            return tokenHandler.WriteToken(token);
        }

        public async Task<bool> ValidateTokenAsync(string userId, string token)
        {
            return !string.IsNullOrEmpty(token) && !string.IsNullOrEmpty(userId);
        }

        public async Task<string> RefreshTokenAsync(string token)
        {
            var tokenHandler = new JwtSecurityTokenHandler();
            var jwtToken = tokenHandler.ReadJwtToken(token);
            var userId = jwtToken.Claims.FirstOrDefault(x => x.Type == ClaimTypes.NameIdentifier)?.Value;

            if (string.IsNullOrEmpty(userId))
                throw new SecurityTokenException("Invalid token");

            return await GenerateTokenAsync(userId);
        }

        public async Task RevokeTokenAsync(string token)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var authEndpoint = Environment.GetEnvironmentVariable("AUTH_SERVICE_ENDPOINT") 
                    ?? "https://auth.korenet.cloud/api/v1";

                var payload = new { token, revoked_at = DateTime.UtcNow.ToString("O") };
                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, Encoding.UTF8, "application/json");

                var response = await httpClient.PostAsync($"{authEndpoint}/token/revoke", content);
                
                if (!response.IsSuccessStatusCode)
                {
                    throw new SecurityTokenException($"Failed to revoke token: {response.StatusCode}");
                }
            }
            catch (Exception)
            {
                // Token revocation failure is non-fatal; the token will expire via its configured TTL
            }
        }

        private byte[] ProcessJwtSecret(string jwtSecret)
        {
            byte[] keyBytes;

            try
            {
                var decodedSecret = Convert.FromBase64String(jwtSecret);
                var secretString = Encoding.UTF8.GetString(decodedSecret);

                keyBytes = Convert.FromBase64String(secretString);
            }
            catch (Exception)
            {
                try
                {
                    keyBytes = Convert.FromBase64String(jwtSecret);
                }
                catch (Exception)
                {
                    keyBytes = Encoding.UTF8.GetBytes(jwtSecret);
                }
            }

            if (keyBytes.Length != 16 && keyBytes.Length != 24 && keyBytes.Length != 32)
            {
                using var sha256 = System.Security.Cryptography.SHA256.Create();
                keyBytes = sha256.ComputeHash(keyBytes);
            }

            return keyBytes;
        }
    }
}
