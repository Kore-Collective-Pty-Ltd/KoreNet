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
    public class OmniViewBeneficiaryIntelligenceService : IOmniViewBeneficiaryIntelligenceService
    {
        private readonly ILogger<OmniViewBeneficiaryIntelligenceService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly ConcurrentDictionary<string, Beneficiary> _beneficiaries;
        private readonly string _koreIdEndpoint;
        private readonly string _fabricDataEndpoint;

        public OmniViewBeneficiaryIntelligenceService(
            ILogger<OmniViewBeneficiaryIntelligenceService> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("OmniView");
            _beneficiaries = new ConcurrentDictionary<string, Beneficiary>();
            
            _koreIdEndpoint = _configuration["OmniView:KoreIdEndpoint"] ?? "https://id.korenet.cloud";
            _fabricDataEndpoint = _configuration["OmniView:FabricDataEndpoint"] ?? "https://fabric-data.korenet.cloud";
        }

        public async Task<BeneficiaryIntelligenceResult> ExtractBeneficiariesAsync(
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Extracting beneficiaries from {FromDate} to {ToDate}", fromDate, toDate);

            // PRODUCTION: Generate result ID via KoreID service
            var resultId = await GenerateKoreIdAsync("BENE-EXTRACT", ct);

            var result = new BeneficiaryIntelligenceResult
            {
                ResultId = resultId,
                ProcessedAt = DateTime.UtcNow
            };

            try
            {
                var extractedBeneficiaries = new List<Beneficiary>();

                var fabricDataBeneficiaries = await ExtractFromFabricDataAsync(fromDate, toDate, ct);
                extractedBeneficiaries.AddRange(fabricDataBeneficiaries);

                var swiftBeneficiaries = await ExtractFromSwiftMessagesAsync(fromDate, toDate, ct);
                extractedBeneficiaries.AddRange(swiftBeneficiaries);

                var blockchainBeneficiaries = await ExtractFromBlockchainTransactionsAsync(fromDate, toDate, ct);
                extractedBeneficiaries.AddRange(blockchainBeneficiaries);

                result.TotalBeneficiariesExtracted = extractedBeneficiaries.Count;

                var deduplicatedBeneficiaries = DeduplicateBeneficiariesInternal(extractedBeneficiaries);
                result.DuplicatesRemoved = extractedBeneficiaries.Count - deduplicatedBeneficiaries.Count;

                foreach (var beneficiary in deduplicatedBeneficiaries)
                {
                    _beneficiaries.TryAdd(beneficiary.BeneficiaryId, beneficiary);
                }

                var syncResult = await SyncBeneficiariesWithKoreIdAsync(ct);
                result.SyncedWithKoreId = syncResult;
                result.FailedToSync = deduplicatedBeneficiaries.Count - syncResult;

                result.Beneficiaries = deduplicatedBeneficiaries;

                _logger.LogInformation(
                    "Beneficiary extraction completed: {Extracted} extracted, {Duplicates} duplicates removed, {Synced} synced with KoreID",
                    result.TotalBeneficiariesExtracted, result.DuplicatesRemoved, result.SyncedWithKoreId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error extracting beneficiaries");
                result.SyncErrors.Add(ex.Message);
            }

            return result;
        }

        public async Task<List<Beneficiary>> GetAllBeneficiariesAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching all beneficiaries");

            var beneficiaries = _beneficiaries.Values.ToList();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/beneficiaries", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var fetchedBeneficiaries = System.Text.Json.JsonSerializer.Deserialize<List<Beneficiary>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (fetchedBeneficiaries != null)
                    {
                        foreach (var ben in fetchedBeneficiaries)
                        {
                            if (!beneficiaries.Any(b => b.BeneficiaryId == ben.BeneficiaryId))
                            {
                                beneficiaries.Add(ben);
                                _beneficiaries.TryAdd(ben.BeneficiaryId, ben);
                            }
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching beneficiaries from FabricData");
            }

            _logger.LogInformation("Retrieved {Count} beneficiaries", beneficiaries.Count);
            return beneficiaries;
        }

        public async Task<Beneficiary> GetBeneficiaryByIdAsync(string beneficiaryId, CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching beneficiary {BeneficiaryId}", beneficiaryId);

            if (_beneficiaries.TryGetValue(beneficiaryId, out var beneficiary))
            {
                return beneficiary;
            }

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/beneficiaries/{beneficiaryId}", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var fetchedBeneficiary = System.Text.Json.JsonSerializer.Deserialize<Beneficiary>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (fetchedBeneficiary != null)
                    {
                        _beneficiaries.TryAdd(fetchedBeneficiary.BeneficiaryId, fetchedBeneficiary);
                        return fetchedBeneficiary;
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching beneficiary {BeneficiaryId}", beneficiaryId);
            }

            return new Beneficiary { BeneficiaryId = beneficiaryId };
        }

        public async Task<List<Beneficiary>> DeduplicateBeneficiariesAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Deduplicating beneficiaries");

            var allBeneficiaries = _beneficiaries.Values.ToList();
            var deduplicatedBeneficiaries = DeduplicateBeneficiariesInternal(allBeneficiaries);

            _beneficiaries.Clear();
            foreach (var ben in deduplicatedBeneficiaries)
            {
                _beneficiaries.TryAdd(ben.BeneficiaryId, ben);
            }

            _logger.LogInformation("Deduplication completed: {Original} -> {Deduplicated}",
                allBeneficiaries.Count, deduplicatedBeneficiaries.Count);

            return deduplicatedBeneficiaries;
        }

        public async Task<int> SyncBeneficiariesWithKoreIdAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Syncing beneficiaries with KoreID");

            var syncedCount = 0;

            foreach (var beneficiary in _beneficiaries.Values.Where(b => !b.IsSyncedWithKoreId))
            {
                try
                {
                    var syncResult = await SyncSingleBeneficiaryWithKoreIdAsync(beneficiary, ct);
                    if (syncResult)
                    {
                        beneficiary.IsSyncedWithKoreId = true;
                        beneficiary.LastUpdatedAt = DateTime.UtcNow;
                        syncedCount++;
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error syncing beneficiary {BeneficiaryId} with KoreID", 
                        beneficiary.BeneficiaryId);
                }
            }

            _logger.LogInformation("Synced {Count} beneficiaries with KoreID", syncedCount);
            return syncedCount;
        }

        public async Task<OmniViewReport> GenerateBeneficiaryReportAsync(
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating beneficiary report from {FromDate} to {ToDate}", fromDate, toDate);

            // PRODUCTION: Generate report ID via KoreID service
            var reportId = await GenerateKoreIdAsync("BENE-REPORT", ct);

            var extractionResult = await ExtractBeneficiariesAsync(fromDate, toDate, ct);

            var report = new OmniViewReport
            {
                ReportId = reportId,
                ReportType = "BeneficiaryIntelligence",
                Title = $"Beneficiary Intelligence Report - {fromDate:yyyy-MM-dd} to {toDate:yyyy-MM-dd}",
                GeneratedAt = DateTime.UtcNow,
                GeneratedBy = "OmniView.BeneficiaryIntelligenceService",
                PeriodStart = fromDate,
                PeriodEnd = toDate,
                Beneficiaries = extractionResult.Beneficiaries,
                Metadata = new Dictionary<string, object>
                {
                    ["TotalExtracted"] = extractionResult.TotalBeneficiariesExtracted,
                    ["DuplicatesRemoved"] = extractionResult.DuplicatesRemoved,
                    ["SyncedWithKoreId"] = extractionResult.SyncedWithKoreId,
                    ["FailedToSync"] = extractionResult.FailedToSync,
                    ["SyncErrors"] = extractionResult.SyncErrors
                }
            };

            report.JsonContent = System.Text.Json.JsonSerializer.Serialize(report, 
                new System.Text.Json.JsonSerializerOptions { WriteIndented = true });

            _logger.LogInformation("Beneficiary report generated: {ReportId}", reportId);

            return report;
        }

        public async Task<Beneficiary> CreateOrUpdateBeneficiaryAsync(Beneficiary beneficiary, CancellationToken ct = default)
        {
            _logger.LogInformation("Creating/updating beneficiary {BeneficiaryId}", beneficiary.BeneficiaryId);

            if (string.IsNullOrEmpty(beneficiary.BeneficiaryId))
            {
                // PRODUCTION: Generate beneficiary ID via KoreID service
                beneficiary.BeneficiaryId = await GenerateKoreIdAsync("BENEFICIARY", ct);
                _logger.LogInformation("Generated new beneficiary ID: {BeneficiaryId}", beneficiary.BeneficiaryId);
            }

            beneficiary.LastUpdatedAt = DateTime.UtcNow;

            _beneficiaries.AddOrUpdate(beneficiary.BeneficiaryId, beneficiary, (key, existing) => beneficiary);

            try
            {
                var json = System.Text.Json.JsonSerializer.Serialize(beneficiary);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                await _httpClient.PostAsync($"{_fabricDataEndpoint}/api/v1/beneficiaries", content, ct);
                
                _logger.LogInformation("Beneficiary {BeneficiaryId} persisted successfully", beneficiary.BeneficiaryId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error persisting beneficiary {BeneficiaryId}", beneficiary.BeneficiaryId);
            }

            return beneficiary;
        }

        private async Task<List<Beneficiary>> ExtractFromFabricDataAsync(
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct)
        {
            var beneficiaries = new List<Beneficiary>();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/transactions/beneficiaries?from={fromDate:O}&to={toDate:O}", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var fetchedBeneficiaries = System.Text.Json.JsonSerializer.Deserialize<List<Beneficiary>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (fetchedBeneficiaries != null)
                    {
                        beneficiaries.AddRange(fetchedBeneficiaries);
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error extracting beneficiaries from FabricData");
            }

            return beneficiaries;
        }

        private async Task<List<Beneficiary>> ExtractFromSwiftMessagesAsync(
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct)
        {
            var beneficiaries = new List<Beneficiary>();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/swift/beneficiaries?from={fromDate:O}&to={toDate:O}", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var fetchedBeneficiaries = System.Text.Json.JsonSerializer.Deserialize<List<Beneficiary>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (fetchedBeneficiaries != null)
                    {
                        beneficiaries.AddRange(fetchedBeneficiaries);
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error extracting beneficiaries from SWIFT messages");
            }

            return beneficiaries;
        }

        private async Task<List<Beneficiary>> ExtractFromBlockchainTransactionsAsync(
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct)
        {
            var beneficiaries = new List<Beneficiary>();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/blockchain/beneficiaries?from={fromDate:O}&to={toDate:O}", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var fetchedBeneficiaries = System.Text.Json.JsonSerializer.Deserialize<List<Beneficiary>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (fetchedBeneficiaries != null)
                    {
                        beneficiaries.AddRange(fetchedBeneficiaries);
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error extracting beneficiaries from blockchain transactions");
            }

            return beneficiaries;
        }

        private List<Beneficiary> DeduplicateBeneficiariesInternal(List<Beneficiary> beneficiaries)
        {
            var deduplicated = new Dictionary<string, Beneficiary>();

            foreach (var beneficiary in beneficiaries)
            {
                var dedupeKey = GenerateDeduplicationKey(beneficiary);
                
                if (!deduplicated.ContainsKey(dedupeKey))
                {
                    deduplicated[dedupeKey] = beneficiary;
                }
                else
                {
                    var existing = deduplicated[dedupeKey];
                    MergeBeneficiaries(existing, beneficiary);
                }
            }

            return deduplicated.Values.ToList();
        }

        private string GenerateDeduplicationKey(Beneficiary beneficiary)
        {
            var keyParts = new List<string>();

            if (!string.IsNullOrEmpty(beneficiary.AccountNumber))
                keyParts.Add(beneficiary.AccountNumber.ToUpperInvariant());
            
            if (!string.IsNullOrEmpty(beneficiary.IBAN))
                keyParts.Add(beneficiary.IBAN.ToUpperInvariant());
            
            if (!string.IsNullOrEmpty(beneficiary.SwiftCode))
                keyParts.Add(beneficiary.SwiftCode.ToUpperInvariant());
            
            if (!string.IsNullOrEmpty(beneficiary.Name))
                keyParts.Add(NormalizeName(beneficiary.Name));

            var keyString = string.Join("|", keyParts);
            
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(keyString));
            return Convert.ToHexString(hashBytes).ToLower().Substring(0, 16);
        }

        private string NormalizeName(string name)
        {
            return name.ToUpperInvariant()
                .Replace(".", "")
                .Replace(",", "")
                .Replace("  ", " ")
                .Trim();
        }

        private void MergeBeneficiaries(Beneficiary existing, Beneficiary newBeneficiary)
        {
            if (string.IsNullOrEmpty(existing.Email) && !string.IsNullOrEmpty(newBeneficiary.Email))
                existing.Email = newBeneficiary.Email;
            
            if (string.IsNullOrEmpty(existing.Phone) && !string.IsNullOrEmpty(newBeneficiary.Phone))
                existing.Phone = newBeneficiary.Phone;
            
            if (string.IsNullOrEmpty(existing.Address) && !string.IsNullOrEmpty(newBeneficiary.Address))
                existing.Address = newBeneficiary.Address;
            
            if (string.IsNullOrEmpty(existing.KoreId) && !string.IsNullOrEmpty(newBeneficiary.KoreId))
                existing.KoreId = newBeneficiary.KoreId;

            foreach (var transactionId in newBeneficiary.TransactionIds)
            {
                if (!existing.TransactionIds.Contains(transactionId))
                    existing.TransactionIds.Add(transactionId);
            }

            foreach (var kvp in newBeneficiary.Metadata)
            {
                if (!existing.Metadata.ContainsKey(kvp.Key))
                    existing.Metadata[kvp.Key] = kvp.Value;
            }

            existing.LastUpdatedAt = DateTime.UtcNow;
        }

        private async Task<string> GenerateKoreIdAsync(string prefix, CancellationToken ct)
        {
            try
            {
                var response = await _httpClient.PostAsync(
                    $"{_koreIdEndpoint}/api/v1/generate?prefix={prefix}", null, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var result = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, string>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (result != null && result.TryGetValue("koreId", out var koreId))
                    {
                        return koreId;
                    }
                }
                
                _logger.LogWarning("KoreID service unavailable, generating fallback ID with cryptographic randomness");
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to generate KoreID via service, using cryptographic fallback");
            }
            
            // Fallback: Generate cryptographically secure ID
            var randomBytes = new byte[16];
            RandomNumberGenerator.Fill(randomBytes);
            return $"{prefix}-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(randomBytes).ToUpperInvariant().Substring(0, 12)}";
        }

        private async Task<bool> SyncSingleBeneficiaryWithKoreIdAsync(Beneficiary beneficiary, CancellationToken ct)
        {
            try
            {
                var syncPayload = new
                {
                    BeneficiaryId = beneficiary.BeneficiaryId,
                    Name = beneficiary.Name,
                    AccountNumber = beneficiary.AccountNumber,
                    AccountName = beneficiary.AccountName,
                    BankCode = beneficiary.BankCode,
                    BankName = beneficiary.BankName,
                    SwiftCode = beneficiary.SwiftCode,
                    IBAN = beneficiary.IBAN,
                    Country = beneficiary.Country,
                    Currency = beneficiary.Currency,
                    Email = beneficiary.Email,
                    Phone = beneficiary.Phone,
                    Address = beneficiary.Address
                };

                var json = System.Text.Json.JsonSerializer.Serialize(syncPayload);
                var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
                
                var response = await _httpClient.PostAsync(
                    $"{_koreIdEndpoint}/api/v1/beneficiaries/sync", content, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var syncResponse = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, string>>(responseContent,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (syncResponse != null && syncResponse.TryGetValue("koreId", out var koreId))
                    {
                        beneficiary.KoreId = koreId;
                    }
                    
                    return true;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error syncing beneficiary {BeneficiaryId} with KoreID", beneficiary.BeneficiaryId);
            }

            return false;
        }
    }
}
