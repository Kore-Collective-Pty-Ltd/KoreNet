using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using OmniView.Module.Interfaces;
using OmniView.Module.Models;

namespace OmniView.Module.Services
{
    public class OmniViewKoreChainAnchorService : IOmniViewKoreChainAnchorService
    {
        private readonly ILogger<OmniViewKoreChainAnchorService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly ConcurrentDictionary<string, ChainAnchorResult> _anchors;
        private readonly string _koreChainEndpoint;
        private readonly string _koreChainValidatorEndpoint;
        private readonly string _chainId;

        public OmniViewKoreChainAnchorService(
            ILogger<OmniViewKoreChainAnchorService> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("OmniView");
            _anchors = new ConcurrentDictionary<string, ChainAnchorResult>();
            
            _koreChainEndpoint = _configuration["OmniView:KoreChainEndpoint"] ?? "https://chain.korenet.cloud";
            _koreChainValidatorEndpoint = _configuration["OmniView:KoreChainValidatorEndpoint"] ?? "https://validators.korenet.cloud";
            _chainId = _configuration["OmniView:ChainId"] ?? "korenet-mainnet-1";
        }

        public async Task<ChainAnchorResult> AnchorDataAsync(
            string data, 
            string dataType, 
            CancellationToken ct = default)
        {
            var anchorId = $"ANCHOR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";
            _logger.LogInformation("Anchoring data of type {DataType} with anchor ID {AnchorId}", dataType, anchorId);

            var anchorHash = ComputeAnchorHash(data, dataType, anchorId);

            var result = new ChainAnchorResult
            {
                AnchorId = anchorId,
                ChainId = _chainId,
                AnchoredData = data,
                AnchorHash = anchorHash,
                AnchoredAt = DateTime.UtcNow,
                Status = "PENDING"
            };

            try
            {
                var anchorPayload = new
                {
                    AnchorId = anchorId,
                    DataType = dataType,
                    DataHash = anchorHash,
                    Timestamp = DateTime.UtcNow,
                    ChainId = _chainId,
                    Metadata = new Dictionary<string, object>
                    {
                        ["Version"] = "7.7.7",
                        ["Source"] = "OmniView.KoreChainAnchorService"
                    }
                };

                var json = System.Text.Json.JsonSerializer.Serialize(anchorPayload);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(
                    $"{_koreChainEndpoint}/api/v1/anchors", content, ct);

                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var anchorResponse = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (anchorResponse != null)
                    {
                        if (anchorResponse.TryGetValue("transactionHash", out var txHash))
                        {
                            result.TransactionHash = txHash?.ToString() ?? string.Empty;
                        }
                        if (anchorResponse.TryGetValue("blockNumber", out var blockNum))
                        {
                            result.BlockNumber = blockNum?.ToString() ?? string.Empty;
                        }
                        if (anchorResponse.TryGetValue("confirmations", out var confirmations))
                        {
                            result.Confirmations = Convert.ToInt32(confirmations);
                        }
                    }

                    result.Status = "SUBMITTED";
                    result.IsConfirmed = result.Confirmations >= 6;

                    if (result.IsConfirmed)
                    {
                        result.Status = "CONFIRMED";
                    }
                }
                else
                {
                    result.Status = "FAILED";
                    _logger.LogWarning("Failed to anchor data: {StatusCode}", response.StatusCode);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error anchoring data to KoreChain");
                result.Status = "ERROR";

                result.TransactionHash = GenerateLocalTransactionHash(anchorHash);
                result.BlockNumber = "pending";
                result.IsConfirmed = false;
            }

            _anchors.TryAdd(anchorId, result);

            _logger.LogInformation("Data anchored: {AnchorId}, Status: {Status}, TxHash: {TxHash}",
                anchorId, result.Status, result.TransactionHash);

            return result;
        }

        public async Task<ChainAnchorResult> AnchorLedgerEventAsync(
            LedgerEvent ledgerEvent, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Anchoring ledger event {EventId}", ledgerEvent.EventId);

            var eventData = System.Text.Json.JsonSerializer.Serialize(new
            {
                ledgerEvent.EventId,
                ledgerEvent.KoreId,
                ledgerEvent.UETR,
                ledgerEvent.PID,
                ledgerEvent.VaultId,
                ledgerEvent.Amount,
                ledgerEvent.Currency,
                ledgerEvent.EventType,
                ledgerEvent.VisibilityState,
                ledgerEvent.Timestamp
            });

            var result = await AnchorDataAsync(eventData, "LedgerEvent", ct);

            ledgerEvent.BlockchainAnchor = result.TransactionHash;
            ledgerEvent.Metadata["AnchorId"] = result.AnchorId;
            ledgerEvent.Metadata["AnchorHash"] = result.AnchorHash;
            ledgerEvent.Metadata["AnchoredAt"] = result.AnchoredAt;

            return result;
        }

        public async Task<ChainAnchorResult> AnchorVaultStateAsync(string vaultId, CancellationToken ct = default)
        {
            _logger.LogInformation("Anchoring vault state for {VaultId}", vaultId);

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_koreChainEndpoint}/api/v1/vaults/{vaultId}/state", ct);

                string vaultStateData;
                if (response.IsSuccessStatusCode)
                {
                    vaultStateData = await response.Content.ReadAsStringAsync(ct);
                }
                else
                {
                    vaultStateData = System.Text.Json.JsonSerializer.Serialize(new
                    {
                        VaultId = vaultId,
                        Timestamp = DateTime.UtcNow,
                        Status = "SNAPSHOT"
                    });
                }

                return await AnchorDataAsync(vaultStateData, "VaultState", ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching vault state for anchoring");

                var fallbackData = System.Text.Json.JsonSerializer.Serialize(new
                {
                    VaultId = vaultId,
                    Timestamp = DateTime.UtcNow,
                    Status = "SNAPSHOT_FALLBACK"
                });

                return await AnchorDataAsync(fallbackData, "VaultState", ct);
            }
        }

        public async Task<ChainAnchorResult> AnchorBeneficiaryAsync(
            Beneficiary beneficiary, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Anchoring beneficiary {BeneficiaryId}", beneficiary.BeneficiaryId);

            var beneficiaryData = System.Text.Json.JsonSerializer.Serialize(new
            {
                beneficiary.BeneficiaryId,
                beneficiary.KoreId,
                NameHash = ComputeHash(beneficiary.Name),
                AccountHash = ComputeHash(beneficiary.AccountNumber),
                beneficiary.BankCode,
                beneficiary.SwiftCode,
                beneficiary.Country,
                beneficiary.Currency,
                beneficiary.IsVerified,
                beneficiary.IsSyncedWithKoreId,
                beneficiary.CreatedAt,
                beneficiary.LastUpdatedAt
            });

            var result = await AnchorDataAsync(beneficiaryData, "Beneficiary", ct);

            beneficiary.Metadata["AnchorId"] = result.AnchorId;
            beneficiary.Metadata["AnchorHash"] = result.AnchorHash;
            beneficiary.Metadata["AnchoredAt"] = result.AnchoredAt;

            return result;
        }

        public async Task<ChainAnchorResult> VerifyAnchorAsync(string anchorId, CancellationToken ct = default)
        {
            _logger.LogInformation("Verifying anchor {AnchorId}", anchorId);

            if (_anchors.TryGetValue(anchorId, out var cachedAnchor))
            {
                if (cachedAnchor.IsConfirmed)
                {
                    return cachedAnchor;
                }
            }

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_koreChainEndpoint}/api/v1/anchors/{anchorId}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var anchorResult = System.Text.Json.JsonSerializer.Deserialize<ChainAnchorResult>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (anchorResult != null)
                    {
                        anchorResult.IsConfirmed = anchorResult.Confirmations >= 6;
                        anchorResult.Status = anchorResult.IsConfirmed ? "CONFIRMED" : "PENDING";

                        _anchors.AddOrUpdate(anchorId, anchorResult, (key, existing) => anchorResult);

                        return anchorResult;
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error verifying anchor {AnchorId}", anchorId);
            }

            if (cachedAnchor != null)
            {
                return cachedAnchor;
            }

            return new ChainAnchorResult
            {
                AnchorId = anchorId,
                Status = "NOT_FOUND",
                IsConfirmed = false
            };
        }

        public async Task<List<ChainAnchorResult>> GetAnchorsByEntityAsync(
            string entityId, 
            string entityType, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching anchors for {EntityType} {EntityId}", entityType, entityId);

            var anchors = _anchors.Values
                .Where(a => a.AnchoredData.Contains(entityId))
                .ToList();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_koreChainEndpoint}/api/v1/anchors/by-entity?entityId={entityId}&entityType={entityType}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var remoteAnchors = System.Text.Json.JsonSerializer.Deserialize<List<ChainAnchorResult>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (remoteAnchors != null)
                    {
                        foreach (var anchor in remoteAnchors)
                        {
                            if (!anchors.Any(a => a.AnchorId == anchor.AnchorId))
                            {
                                anchors.Add(anchor);
                                _anchors.TryAdd(anchor.AnchorId, anchor);
                            }
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching anchors for entity {EntityId}", entityId);
            }

            _logger.LogInformation("Found {Count} anchors for {EntityType} {EntityId}",
                anchors.Count, entityType, entityId);

            return anchors;
        }

        public async Task<bool> IsDataAnchoredAsync(string dataHash, CancellationToken ct = default)
        {
            _logger.LogInformation("Checking if data hash {DataHash} is anchored", dataHash);

            var isLocallyAnchored = _anchors.Values.Any(a => 
                a.AnchorHash == dataHash && a.IsConfirmed);

            if (isLocallyAnchored)
            {
                return true;
            }

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_koreChainEndpoint}/api/v1/anchors/by-hash/{dataHash}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var anchor = System.Text.Json.JsonSerializer.Deserialize<ChainAnchorResult>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    return anchor?.IsConfirmed ?? false;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking if data is anchored");
            }

            return false;
        }

        private string ComputeAnchorHash(string data, string dataType, string anchorId)
        {
            var combinedData = $"{data}|{dataType}|{anchorId}|{DateTime.UtcNow:O}";
            return ComputeHash(combinedData);
        }

        private string ComputeHash(string data)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hashBytes).ToLower();
        }

        private string GenerateLocalTransactionHash(string anchorHash)
        {
            var txData = $"tx_{anchorHash}_{DateTime.UtcNow.Ticks}";
            return $"0x{ComputeHash(txData)}";
        }
    }
}
