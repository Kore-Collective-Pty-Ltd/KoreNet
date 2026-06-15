using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using global::Common.Fabric.Services;

namespace KoreNet.API.Services
{
    public interface IProductionTokenGenerator
    {
        Task<ProductionTokenSet> GenerateProductionTokensAsync(string userId, CancellationToken ct = default);
    }

    public class ProductionTokenGenerator : IProductionTokenGenerator
    {
        private readonly ILogger<ProductionTokenGenerator> _logger;
        private readonly IEncryptionService _encryption;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;

        public ProductionTokenGenerator(
            ILogger<ProductionTokenGenerator> logger,
            IEncryptionService encryption,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _encryption = encryption;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
        }

        public async Task<ProductionTokenSet> GenerateProductionTokensAsync(string userId, CancellationToken ct = default)
        {
            _logger.LogInformation("Generating production token set for user {UserId}", userId);

            try
            {
                var scopes = new[] { "vault.read", "vault.write", "transfer.read", "transfer.write", "blockchain.production" };
                
                var accessToken = await GenerateOAuthAccessTokenAsync(userId, scopes, ct);
                var refreshToken = await GenerateRefreshTokenAsync(userId, ct);
                var apiKey = await GenerateApiKeyAsync(userId, ct);

                await _auditTrail.LogAsync("PRODUCTION_TOKENS_GENERATED", new
                {
                    userId,
                    accessTokenGenerated = true,
                    refreshTokenGenerated = true,
                    apiKeyGenerated = true,
                    scopes,
                    timestamp = DateTime.UtcNow
                });

                return new ProductionTokenSet
                {
                    AccessToken = accessToken,
                    RefreshToken = refreshToken,
                    ApiKey = apiKey,
                    TokenType = "Bearer",
                    ExpiresIn = 3600,
                    Scopes = scopes
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate production tokens for user {UserId}", userId);
                throw;
            }
        }

        private async Task<string> GenerateOAuthAccessTokenAsync(string userId, string[] scopes, CancellationToken ct)
        {
            var tokenData = new
            {
                sub = userId,
                scope = string.Join(" ", scopes),
                iat = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                exp = DateTimeOffset.UtcNow.AddHours(1).ToUnixTimeSeconds(),
                iss = "korenet.cloud",
                aud = "api.korenet.cloud"
            };

            var tokenJson = System.Text.Json.JsonSerializer.Serialize(tokenData);
            return await _encryption.EncryptAsync(tokenJson);
        }

        private async Task<string> GenerateRefreshTokenAsync(string userId, CancellationToken ct)
        {
            var refreshTokenId = _koreIdService.GenerateEntityKoreId();
            var refreshTokenData = new
            {
                tokenId = refreshTokenId,
                userId,
                iat = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                exp = DateTimeOffset.UtcNow.AddDays(30).ToUnixTimeSeconds()
            };

            var tokenJson = System.Text.Json.JsonSerializer.Serialize(refreshTokenData);
            return await _encryption.EncryptAsync(tokenJson);
        }

        private async Task<string> GenerateApiKeyAsync(string userId, CancellationToken ct)
        {
            var apiKeyId = _koreIdService.GenerateEntityKoreId();
            var apiKey = $"kn_prod_{apiKeyId.Replace("-", "").Substring(0, 32)}";
            
            await _auditTrail.LogAsync("API_KEY_GENERATED", new
            {
                userId,
                apiKeyId,
                timestamp = DateTime.UtcNow
            });

            return apiKey;
        }
    }

    public class ProductionTokenSet
    {
        public string AccessToken { get; set; } = string.Empty;
        public string RefreshToken { get; set; } = string.Empty;
        public string ApiKey { get; set; } = string.Empty;
        public string TokenType { get; set; } = string.Empty;
        public int ExpiresIn { get; set; }
        public string[] Scopes { get; set; } = Array.Empty<string>();
    }
}
