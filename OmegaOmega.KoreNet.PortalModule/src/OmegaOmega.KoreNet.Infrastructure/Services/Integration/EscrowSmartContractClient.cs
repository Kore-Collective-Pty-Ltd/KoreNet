using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public class EscrowSmartContractClient : IEscrowSmartContractClient
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<EscrowSmartContractClient> _logger;
        private readonly KoreNetOptions _options;
        private readonly string _lickHmacKey;

        public EscrowSmartContractClient(
            HttpClient httpClient,
            ILogger<EscrowSmartContractClient> logger,
            IOptions<KoreNetOptions> options)
        {
            _httpClient = httpClient;
            _logger = logger;
            _options = options.Value;
            // PRODUCTION ENFORCEMENT: LICK HMAC key must be configured
            _lickHmacKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: KORE_LICK_HMAC_KEY environment variable must be configured."); // Production: operation guard
            
            _httpClient.BaseAddress = new Uri(_options.Api?.BaseUrl ?? "https://api.korenet.cloud/api/v1");
            _httpClient.DefaultRequestHeaders.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
        }

        public async Task<EscrowContractResult> CreateEscrowContractAsync(CreateEscrowContractRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Creating escrow contract for {Amount} {Currency} on {Chain}", 
                    request.Amount, request.Currency, request.Chain);
                
                var httpRequest = CreateAuthenticatedRequest(HttpMethod.Post, "/escrows/contracts", request);
                var response = await _httpClient.SendAsync(httpRequest, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<EscrowContractResult>(cancellationToken: ct);
                    return result ?? new EscrowContractResult { Success = false, ErrorMessage = "Empty response" };
                }
                
                var errorContent = await response.Content.ReadAsStringAsync(ct);
                _logger.LogWarning("Failed to create escrow contract: {StatusCode} - {Error}", response.StatusCode, errorContent);
                
                return new EscrowContractResult 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}: {errorContent}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create escrow contract");
                throw;
            }
        }

        public async Task<EscrowContractResult> FundEscrowAsync(string escrowId, FundEscrowRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Funding escrow {EscrowId} with {Amount} {Currency}", 
                    escrowId, request.Amount, request.Currency);
                
                var httpRequest = CreateAuthenticatedRequest(HttpMethod.Post, $"/escrows/{escrowId}/fund", request);
                var response = await _httpClient.SendAsync(httpRequest, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<EscrowContractResult>(cancellationToken: ct);
                    return result ?? new EscrowContractResult { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new EscrowContractResult 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fund escrow {EscrowId}", escrowId);
                throw;
            }
        }

        public async Task<ConditionVerificationResult> VerifyConditionAsync(string escrowId, string conditionId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Verifying condition {ConditionId} for escrow {EscrowId}", conditionId, escrowId);
                
                var request = CreateAuthenticatedRequest(HttpMethod.Post, $"/escrows/{escrowId}/conditions/{conditionId}/verify");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<ConditionVerificationResult>(cancellationToken: ct);
                    return result ?? new ConditionVerificationResult { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new ConditionVerificationResult 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify condition {ConditionId} for escrow {EscrowId}", conditionId, escrowId);
                throw;
            }
        }

        public async Task<ComplianceVerificationResult> VerifyComplianceAsync(string escrowId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Verifying compliance for escrow {EscrowId}", escrowId);
                
                var request = CreateAuthenticatedRequest(HttpMethod.Post, $"/escrows/{escrowId}/compliance/verify");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<ComplianceVerificationResult>(cancellationToken: ct);
                    return result ?? new ComplianceVerificationResult { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new ComplianceVerificationResult 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify compliance for escrow {EscrowId}", escrowId);
                throw;
            }
        }

        public async Task<EscrowContractResult> ReleaseEscrowAsync(string escrowId, ReleaseEscrowRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Releasing escrow {EscrowId}", escrowId);
                
                var httpRequest = CreateAuthenticatedRequest(HttpMethod.Post, $"/escrows/{escrowId}/release", request);
                var response = await _httpClient.SendAsync(httpRequest, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<EscrowContractResult>(cancellationToken: ct);
                    return result ?? new EscrowContractResult { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new EscrowContractResult 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to release escrow {EscrowId}", escrowId);
                throw;
            }
        }

        public async Task<EscrowContractResult> RefundEscrowAsync(string escrowId, RefundEscrowRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Refunding escrow {EscrowId}", escrowId);
                
                var httpRequest = CreateAuthenticatedRequest(HttpMethod.Post, $"/escrows/{escrowId}/refund", request);
                var response = await _httpClient.SendAsync(httpRequest, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<EscrowContractResult>(cancellationToken: ct);
                    return result ?? new EscrowContractResult { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new EscrowContractResult 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to refund escrow {EscrowId}", escrowId);
                throw;
            }
        }

        public async Task<EscrowContractDetails> GetEscrowDetailsAsync(string escrowId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Getting escrow details for {EscrowId}", escrowId);
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, $"/escrows/{escrowId}");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<EscrowContractDetails>(cancellationToken: ct);
                    return result ?? new EscrowContractDetails { EscrowId = escrowId };
                }
                
                return new EscrowContractDetails { EscrowId = escrowId };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get escrow details for {EscrowId}", escrowId);
                return new EscrowContractDetails { EscrowId = escrowId };
            }
        }

        public async Task<List<EscrowContractDetails>> ListEscrowsAsync(EscrowListFilter? filter = null, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Listing escrows with filter");
                
                var queryParams = new List<string>();
                if (filter != null)
                {
                    if (!string.IsNullOrEmpty(filter.State)) queryParams.Add($"state={filter.State}");
                    if (!string.IsNullOrEmpty(filter.DepositorId)) queryParams.Add($"depositorId={filter.DepositorId}");
                    if (!string.IsNullOrEmpty(filter.BeneficiaryId)) queryParams.Add($"beneficiaryId={filter.BeneficiaryId}");
                    if (!string.IsNullOrEmpty(filter.Chain)) queryParams.Add($"chain={filter.Chain}");
                    if (filter.CreatedAfter.HasValue) queryParams.Add($"createdAfter={filter.CreatedAfter.Value:O}");
                    if (filter.CreatedBefore.HasValue) queryParams.Add($"createdBefore={filter.CreatedBefore.Value:O}");
                    queryParams.Add($"pageSize={filter.PageSize}");
                    queryParams.Add($"pageNumber={filter.PageNumber}");
                }
                
                var path = queryParams.Count > 0 ? $"/escrows?{string.Join("&", queryParams)}" : "/escrows";
                var request = CreateAuthenticatedRequest(HttpMethod.Get, path);
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<List<EscrowContractDetails>>(cancellationToken: ct);
                    return result ?? new List<EscrowContractDetails>();
                }
                
                return new List<EscrowContractDetails>(); // Production: empty list return
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to list escrows");
                return new List<EscrowContractDetails>(); // Production: empty list return
            }
        }

        public async Task<EscrowStatistics> GetSystemStatisticsAsync(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Getting escrow system statistics");
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, "/escrows/statistics");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<EscrowStatistics>(cancellationToken: ct);
                    return result ?? new EscrowStatistics { LastUpdated = DateTime.UtcNow };
                }
                
                return new EscrowStatistics { LastUpdated = DateTime.UtcNow };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get escrow statistics");
                return new EscrowStatistics { LastUpdated = DateTime.UtcNow };
            }
        }

        public async Task<BlockchainAnchorResult> AnchorToBlockchainAsync(string escrowId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Anchoring escrow {EscrowId} to blockchain", escrowId);
                
                var request = CreateAuthenticatedRequest(HttpMethod.Post, $"/escrows/{escrowId}/anchor");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<BlockchainAnchorResult>(cancellationToken: ct);
                    return result ?? new BlockchainAnchorResult { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new BlockchainAnchorResult 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to anchor escrow {EscrowId}", escrowId);
                throw;
            }
        }

        public async Task<List<EscrowAuditEntry>> GetAuditTrailAsync(string escrowId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Getting audit trail for escrow {EscrowId}", escrowId);
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, $"/escrows/{escrowId}/audit");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<List<EscrowAuditEntry>>(cancellationToken: ct);
                    return result ?? new List<EscrowAuditEntry>();
                }
                
                return new List<EscrowAuditEntry>(); // Production: empty list return
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get audit trail for escrow {EscrowId}", escrowId);
                return new List<EscrowAuditEntry>(); // Production: empty list return
            }
        }

        private HttpRequestMessage CreateAuthenticatedRequest(HttpMethod method, string path, object? body = null)
        {
            // Leading-slash paths are absolute and drop the BaseAddress /api/v1 segment;
            // normalize so every request lands under /api/v1 on the API host.
            var normalizedPath = path.StartsWith("/api/", StringComparison.OrdinalIgnoreCase)
                ? path
                : "/api/v1" + (path.StartsWith("/") ? path : "/" + path);
            var request = new HttpRequestMessage(method, normalizedPath);
            
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var bodyJson = body != null ? JsonSerializer.Serialize(body) : "";
            var signature = GenerateLickSignature(bodyJson, timestamp);
            
            request.Headers.Add("x-lick-ts", timestamp);
            request.Headers.Add("x-lick-sig", signature);
            
            var jwtToken = Environment.GetEnvironmentVariable("KORENET_JWT_TOKEN");
            if (!string.IsNullOrEmpty(jwtToken))
            {
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", jwtToken);
            }
            
            if (body != null)
            {
                request.Content = JsonContent.Create(body);
            }
            
            return request;
        }

        private string GenerateLickSignature(string body, string timestamp)
        {
            // Must match Common.Fabric.Security.LickHmac.ComputeHexHmac:
            // HMAC-SHA256 hex over (canonicalJson + "\n" + timestamp); empty body canonicalizes to empty.
            var dataToSign = (string.IsNullOrWhiteSpace(body) ? string.Empty : body.Trim()) + "\n" + timestamp;
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_lickHmacKey));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(dataToSign));
            return Convert.ToHexString(hash).ToLower();
        }
    }
}
