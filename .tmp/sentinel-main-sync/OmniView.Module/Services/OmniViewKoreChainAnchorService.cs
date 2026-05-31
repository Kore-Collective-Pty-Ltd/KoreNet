using System;
using System.Collections.Generic;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using OmniView.Module.Interfaces;
using OmniView.Module.Models;

namespace OmniView.Module.Services
{
    /// <summary>
    /// PRODUCTION OmniView KoreChain Anchor Service
    /// All methods use real KoreChain API integration for blockchain anchoring
    /// </summary>
    public class OmniViewKoreChainAnchorService : IOmniViewKoreChainAnchorService
    {
        private readonly ILogger<OmniViewKoreChainAnchorService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly string _koreChainEndpoint;
        private readonly string _koreChainValidatorEndpoint;
        private readonly string _chainId;
        private readonly string _apiKey;

        public OmniViewKoreChainAnchorService(
            ILogger<OmniViewKoreChainAnchorService> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("OmniView");
            
            _koreChainEndpoint = _configuration["OmniView:KoreChainEndpoint"] 
                ?? Environment.GetEnvironmentVariable("KORECHAIN_ENDPOINT") 
                ?? "https://chain.korenet.cloud";
            _koreChainValidatorEndpoint = _configuration["OmniView:KoreChainValidatorEndpoint"] 
                ?? Environment.GetEnvironmentVariable("KORECHAIN_VALIDATOR_ENDPOINT") 
                ?? "https://validators.korenet.cloud";
            _chainId = _configuration["OmniView:ChainId"] 
                ?? Environment.GetEnvironmentVariable("KORECHAIN_ID") 
                ?? "korenet-mainnet-1";
            _apiKey = _configuration["OmniView:KoreChainApiKey"] 
                ?? Environment.GetEnvironmentVariable("KORECHAIN_API_KEY") 
                ?? "";
        }

        public async Task<ChainAnchorResult> AnchorDataAsync(
            string data, 
            string dataType, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("PRODUCTION: Anchoring data of type {DataType} to KoreChain", dataType);
            
            var dataHash = ComputeSha256Hash(data);
            var payload = new
            {
                chainId = _chainId,
                dataHash,
                dataType,
                timestamp = DateTime.UtcNow.ToString("o"),
                metadata = new { source = "OmniView", version = "7.7.7" }
            };

            ConfigureClient();
            var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/api/v1/anchors", payload, ct);
            response.EnsureSuccessStatusCode();

            var result = await response.Content.ReadFromJsonAsync<KoreChainAnchorResponse>(cancellationToken: ct);
            
            _logger.LogInformation("PRODUCTION: Data anchored successfully with anchor ID {AnchorId}", result?.AnchorId);
            
            return new ChainAnchorResult
            {
                AnchorId = result?.AnchorId ?? throw new InvalidOperationException("KoreChain API did not return anchor ID"),
                TransactionHash = result?.TransactionHash ?? "",
                BlockNumber = (result?.BlockNumber ?? 0).ToString(),
                ChainId = _chainId,
                AnchoredData = data,
                AnchorHash = dataHash,
                AnchoredAt = DateTime.UtcNow,
                IsConfirmed = true,
                Confirmations = 1,
                Status = "ANCHORED"
            };
        }

        public async Task<ChainAnchorResult> AnchorLedgerEventAsync(
            LedgerEvent ledgerEvent, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("PRODUCTION: Anchoring ledger event {EventId} to KoreChain", ledgerEvent.EventId);
            
            var eventJson = JsonSerializer.Serialize(ledgerEvent);
            var eventHash = ComputeSha256Hash(eventJson);
            
            var payload = new
            {
                chainId = _chainId,
                eventId = ledgerEvent.EventId,
                eventType = ledgerEvent.EventType,
                eventHash,
                vaultId = ledgerEvent.VaultId,
                amount = ledgerEvent.Amount,
                currency = ledgerEvent.Currency,
                timestamp = DateTime.UtcNow.ToString("o")
            };

            ConfigureClient();
            var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/api/v1/anchors/ledger-events", payload, ct);
            response.EnsureSuccessStatusCode();

            var result = await response.Content.ReadFromJsonAsync<KoreChainAnchorResponse>(cancellationToken: ct);
            
            return new ChainAnchorResult
            {
                AnchorId = result?.AnchorId ?? throw new InvalidOperationException("KoreChain API did not return anchor ID"),
                TransactionHash = result?.TransactionHash ?? "",
                BlockNumber = (result?.BlockNumber ?? 0).ToString(),
                ChainId = _chainId,
                AnchoredData = ledgerEvent.EventId,
                AnchorHash = eventHash,
                AnchoredAt = DateTime.UtcNow,
                IsConfirmed = true,
                Confirmations = 1,
                Status = "ANCHORED"
            };
        }

        public async Task<ChainAnchorResult> AnchorVaultStateAsync(string vaultId, CancellationToken ct = default)
        {
            _logger.LogInformation("PRODUCTION: Anchoring vault state for {VaultId} to KoreChain", vaultId);
            
            var payload = new
            {
                chainId = _chainId,
                vaultId,
                anchorType = "VAULT_STATE",
                timestamp = DateTime.UtcNow.ToString("o")
            };

            ConfigureClient();
            var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/api/v1/anchors/vault-states", payload, ct);
            response.EnsureSuccessStatusCode();

            var result = await response.Content.ReadFromJsonAsync<KoreChainAnchorResponse>(cancellationToken: ct);
            
            return new ChainAnchorResult
            {
                AnchorId = result?.AnchorId ?? throw new InvalidOperationException("KoreChain API did not return anchor ID"),
                TransactionHash = result?.TransactionHash ?? "",
                BlockNumber = (result?.BlockNumber ?? 0).ToString(),
                ChainId = _chainId,
                AnchoredData = vaultId,
                AnchorHash = result?.DataHash ?? string.Empty,
                AnchoredAt = DateTime.UtcNow,
                IsConfirmed = true,
                Confirmations = 1,
                Status = "ANCHORED"
            };
        }

        public async Task<ChainAnchorResult> AnchorBeneficiaryAsync(
            Beneficiary beneficiary, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("PRODUCTION: Anchoring beneficiary {BeneficiaryId} to KoreChain", beneficiary.BeneficiaryId);
            
            var beneficiaryJson = JsonSerializer.Serialize(beneficiary);
            var beneficiaryHash = ComputeSha256Hash(beneficiaryJson);
            
            var payload = new
            {
                chainId = _chainId,
                beneficiaryId = beneficiary.BeneficiaryId,
                beneficiaryHash,
                anchorType = "BENEFICIARY",
                timestamp = DateTime.UtcNow.ToString("o")
            };

            ConfigureClient();
            var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/api/v1/anchors/beneficiaries", payload, ct);
            response.EnsureSuccessStatusCode();

            var result = await response.Content.ReadFromJsonAsync<KoreChainAnchorResponse>(cancellationToken: ct);
            
            return new ChainAnchorResult
            {
                AnchorId = result?.AnchorId ?? throw new InvalidOperationException("KoreChain API did not return anchor ID"),
                TransactionHash = result?.TransactionHash ?? "",
                BlockNumber = (result?.BlockNumber ?? 0).ToString(),
                ChainId = _chainId,
                AnchoredData = beneficiary.BeneficiaryId,
                AnchorHash = beneficiaryHash,
                AnchoredAt = DateTime.UtcNow,
                IsConfirmed = true,
                Confirmations = 1,
                Status = "ANCHORED"
            };
        }

        public async Task<ChainAnchorResult> VerifyAnchorAsync(string anchorId, CancellationToken ct = default)
        {
            _logger.LogInformation("PRODUCTION: Verifying anchor {AnchorId} on KoreChain", anchorId);
            
            ConfigureClient();
            var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/api/v1/anchors/{anchorId}/verify", ct);
            response.EnsureSuccessStatusCode();

            var result = await response.Content.ReadFromJsonAsync<KoreChainAnchorResponse>(cancellationToken: ct);
            
            return new ChainAnchorResult
            {
                AnchorId = anchorId,
                TransactionHash = result?.TransactionHash ?? "",
                BlockNumber = (result?.BlockNumber ?? 0).ToString(),
                ChainId = _chainId,
                AnchoredData = anchorId,
                AnchorHash = result?.DataHash ?? string.Empty,
                AnchoredAt = result?.Timestamp ?? DateTime.UtcNow,
                IsConfirmed = result?.Verified == true,
                Confirmations = result?.Verified == true ? 1 : 0,
                Status = result?.Verified == true ? "VERIFIED" : "UNVERIFIED"
            };
        }

        public async Task<List<ChainAnchorResult>> GetAnchorsByEntityAsync(
            string entityId, 
            string entityType, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("PRODUCTION: Getting anchors for entity {EntityId} of type {EntityType}", entityId, entityType);
            
            ConfigureClient();
            var response = await _httpClient.GetAsync(
                $"{_koreChainEndpoint}/api/v1/anchors?entityId={entityId}&entityType={entityType}", ct);
            response.EnsureSuccessStatusCode();

            var results = await response.Content.ReadFromJsonAsync<List<KoreChainAnchorResponse>>(cancellationToken: ct);
            
            return results?.Select(r => new ChainAnchorResult
            {
                AnchorId = r.AnchorId ?? "",
                TransactionHash = r.TransactionHash ?? "",
                BlockNumber = (r.BlockNumber ?? 0).ToString(),
                ChainId = _chainId,
                AnchoredData = entityId,
                AnchorHash = r.DataHash ?? string.Empty,
                AnchoredAt = r.Timestamp ?? DateTime.UtcNow,
                IsConfirmed = string.Equals(r.Status, "VERIFIED", StringComparison.OrdinalIgnoreCase),
                Confirmations = string.Equals(r.Status, "VERIFIED", StringComparison.OrdinalIgnoreCase) ? 1 : 0,
                Status = r.Status ?? "UNKNOWN"
            }).ToList() ?? new List<ChainAnchorResult>();
        }

        public async Task<bool> IsDataAnchoredAsync(string dataHash, CancellationToken ct = default)
        {
            _logger.LogInformation("PRODUCTION: Checking if data hash {DataHash} is anchored", dataHash);
            
            ConfigureClient();
            var response = await _httpClient.GetAsync(
                $"{_koreChainEndpoint}/api/v1/anchors/check?dataHash={dataHash}", ct);
            
            if (!response.IsSuccessStatusCode)
            {
                return false;
            }

            var result = await response.Content.ReadFromJsonAsync<KoreChainCheckResponse>(cancellationToken: ct);
            return result?.IsAnchored ?? false;
        }

        private void ConfigureClient()
        {
            if (!string.IsNullOrEmpty(_apiKey))
            {
                _httpClient.DefaultRequestHeaders.Remove("Authorization");
                _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {_apiKey}");
            }
            _httpClient.DefaultRequestHeaders.Remove("X-Chain-Id");
            _httpClient.DefaultRequestHeaders.Add("X-Chain-Id", _chainId);
        }

        private static string ComputeSha256Hash(string data)
        {
            using var sha256 = SHA256.Create();
            var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
    }

    internal class KoreChainAnchorResponse
    {
        public string? AnchorId { get; set; }
        public string? TransactionHash { get; set; }
        public long? BlockNumber { get; set; }
        public DateTime? Timestamp { get; set; }
        public string? DataHash { get; set; }
        public string? Status { get; set; }
        public bool? Verified { get; set; }
    }

    internal class KoreChainCheckResponse
    {
        public bool IsAnchored { get; set; }
        public string? AnchorId { get; set; }
    }
}
