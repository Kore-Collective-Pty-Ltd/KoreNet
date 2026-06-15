using KoreCard.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace KoreCard.Module.Services
{
    public class CardTokenizationService : ICardTokenizationService
    {
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CardTokenizationService> _logger;

        public CardTokenizationService(
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<CardTokenizationService> logger)
        {
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<Dictionary<string, object>> ProvisionTokenAsync(ProvisionTokenRequest request)
        {
            _logger.LogInformation("Provisioning token for card {CardKoreId}", request.CardKoreId);
            var tokenKoreId = _koreIdService.GenerateEntityKoreId();
            
            await _auditTrail.LogAsync("TokenProvisioned", new
            {
                tokenKoreId,
                cardKoreId = request.CardKoreId,
                provisionedAt = DateTime.UtcNow
            });

            return new Dictionary<string, object>
            {
                ["tokenKoreId"] = tokenKoreId,
                ["cardKoreId"] = request.CardKoreId,
                ["status"] = "ACTIVE",
                ["provisionedAt"] = DateTime.UtcNow
            };
        }

        public async Task SuspendTokenAsync(string tokenId)
        {
            try
            {
                _logger.LogInformation("Suspending token {TokenId}", tokenId);

                await _auditTrail.LogAsync("TokenSuspended", new
                {
                    tokenId,
                    suspendedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error suspending token {TokenId}: {Message}", tokenId, ex.Message);
                await _auditTrail.LogAsync("TokenSuspensionError", new { error = ex.Message, tokenId });
                throw;
            }
        }

        public async Task<Dictionary<string, object>> ValidateTokenTransactionAsync(string tokenId, Dictionary<string, object> cryptogram)
        {
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
                var payload = new { token_id = tokenId, cryptogram, operation = "validate_token_transaction", service_type = "KORECARD" };
                var json = System.Text.Json.JsonSerializer.Serialize(payload);
                var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
                var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
                if (!string.IsNullOrEmpty(lickKey))
                {
                    using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                    var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp));
                    httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                    httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant());
                }
                var response = await httpClient.PostAsync($"{fabricEndpoint}/korecard/token/validate", content);
                if (response.IsSuccessStatusCode)
                {
                    var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(await response.Content.ReadAsStringAsync());
                    _logger.LogInformation("Token transaction validated for TokenId {TokenId}", tokenId);
                    await _auditTrail.LogAsync("TokenTransactionValidated", new { tokenId, validatedAt = DateTime.UtcNow });
                    return data ?? new Dictionary<string, object> { ["status"] = "VALIDATED", ["tokenId"] = tokenId };
                }
                _logger.LogWarning("Token validation returned {StatusCode} for TokenId {TokenId}", response.StatusCode, tokenId);
                return new Dictionary<string, object> { ["status"] = "FAILED", ["tokenId"] = tokenId };
            }
            catch (Exception ex) { _logger.LogError(ex, "Token validation failed for TokenId {TokenId}", tokenId); return new Dictionary<string, object> { ["status"] = "ERROR", ["tokenId"] = tokenId }; }
        }
    }
}
