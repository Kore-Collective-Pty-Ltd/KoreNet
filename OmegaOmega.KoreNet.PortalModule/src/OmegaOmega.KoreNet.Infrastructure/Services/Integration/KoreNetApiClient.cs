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
    public class KoreNetApiClient : IKoreNetApiClient
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<KoreNetApiClient> _logger;
        private readonly KoreNetOptions _options;
        private readonly string _lickHmacKey;

        public KoreNetApiClient(
            HttpClient httpClient,
            ILogger<KoreNetApiClient> logger,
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

        public async Task<VaultResponse> GetVaultAsync(string vaultId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching vault {VaultId}", vaultId);
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, $"/vaults/{vaultId}");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<VaultResponse>(cancellationToken: ct);
                    return result ?? new VaultResponse { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new VaultResponse 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch vault {VaultId}", vaultId);
                return new VaultResponse { Success = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<VaultResponse> CreateVaultAsync(CreateVaultRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Creating vault for owner {OwnerId}", request.OwnerId);
                
                var httpRequest = CreateAuthenticatedRequest(HttpMethod.Post, "/vaults", request);
                var response = await _httpClient.SendAsync(httpRequest, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<VaultResponse>(cancellationToken: ct);
                    return result ?? new VaultResponse { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new VaultResponse 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create vault");
                return new VaultResponse { Success = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<List<VaultResponse>> ListVaultsAsync(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Listing all vaults");
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, "/vaults");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<List<VaultResponse>>(cancellationToken: ct);
                    return result ?? new List<VaultResponse>();
                }
                
                return new List<VaultResponse>(); // Production: empty list return
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to list vaults");
                return new List<VaultResponse>(); // Production: empty list return
            }
        }

        public async Task<TransferResponse> InitiateTransferAsync(TransferRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Initiating transfer from {Source} to {Destination}", 
                    request.SourceVaultId, request.DestinationVaultId);
                
                var httpRequest = CreateAuthenticatedRequest(HttpMethod.Post, "/transfers", request);
                var response = await _httpClient.SendAsync(httpRequest, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<TransferResponse>(cancellationToken: ct);
                    return result ?? new TransferResponse { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new TransferResponse 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initiate transfer");
                return new TransferResponse { Success = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<TransferResponse> GetTransferStatusAsync(string transferId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Getting transfer status for {TransferId}", transferId);
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, $"/transfers/{transferId}");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<TransferResponse>(cancellationToken: ct);
                    return result ?? new TransferResponse { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new TransferResponse 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get transfer status for {TransferId}", transferId);
                return new TransferResponse { Success = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<EscrowResponse> CreateEscrowAsync(EscrowRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Creating escrow for {Amount} {Currency}", request.Amount, request.Currency);
                
                var httpRequest = CreateAuthenticatedRequest(HttpMethod.Post, "/escrows", request);
                var response = await _httpClient.SendAsync(httpRequest, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<EscrowResponse>(cancellationToken: ct);
                    return result ?? new EscrowResponse { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new EscrowResponse 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create escrow");
                return new EscrowResponse { Success = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<EscrowResponse> GetEscrowAsync(string escrowId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Getting escrow {EscrowId}", escrowId);
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, $"/escrows/{escrowId}");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<EscrowResponse>(cancellationToken: ct);
                    return result ?? new EscrowResponse { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new EscrowResponse 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get escrow {EscrowId}", escrowId);
                return new EscrowResponse { Success = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<EscrowResponse> ReleaseEscrowAsync(string escrowId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Releasing escrow {EscrowId}", escrowId);
                
                var request = CreateAuthenticatedRequest(HttpMethod.Post, $"/escrows/{escrowId}/release");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<EscrowResponse>(cancellationToken: ct);
                    return result ?? new EscrowResponse { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new EscrowResponse 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to release escrow {EscrowId}", escrowId);
                return new EscrowResponse { Success = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<SettlementResponse> InitiateSettlementAsync(SettlementRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Initiating settlement for {Amount} {Currency}", request.Amount, request.Currency);
                
                var httpRequest = CreateAuthenticatedRequest(HttpMethod.Post, "/settlements", request);
                var response = await _httpClient.SendAsync(httpRequest, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<SettlementResponse>(cancellationToken: ct);
                    return result ?? new SettlementResponse { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new SettlementResponse 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initiate settlement");
                return new SettlementResponse { Success = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<SettlementResponse> GetSettlementStatusAsync(string settlementId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Getting settlement status for {SettlementId}", settlementId);
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, $"/settlements/{settlementId}");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<SettlementResponse>(cancellationToken: ct);
                    return result ?? new SettlementResponse { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new SettlementResponse 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get settlement status for {SettlementId}", settlementId);
                return new SettlementResponse { Success = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<ComplianceResponse> ValidateComplianceAsync(ComplianceRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Validating compliance for {EntityId}", request.EntityId);
                
                var httpRequest = CreateAuthenticatedRequest(HttpMethod.Post, "/compliance/validate", request);
                var response = await _httpClient.SendAsync(httpRequest, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<ComplianceResponse>(cancellationToken: ct);
                    return result ?? new ComplianceResponse { Success = false, ErrorMessage = "Empty response" };
                }
                
                return new ComplianceResponse 
                { 
                    Success = false, 
                    ErrorMessage = $"API returned {response.StatusCode}" 
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate compliance");
                return new ComplianceResponse { Success = false, ErrorMessage = ex.Message };
            }
        }

        public async Task<HealthResponse> GetHealthAsync(CancellationToken ct = default)
        {
            try
            {
                var response = await _httpClient.GetAsync("/health", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<HealthResponse>(cancellationToken: ct);
                    return result ?? new HealthResponse { IsHealthy = false };
                }
                
                return new HealthResponse { IsHealthy = false };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get health status");
                return new HealthResponse { IsHealthy = false };
            }
        }

        private HttpRequestMessage CreateAuthenticatedRequest(HttpMethod method, string path, object? body = null)
        {
            var request = new HttpRequestMessage(method, path);
            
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
            var dataToSign = body + timestamp;
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_lickHmacKey));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(dataToSign));
            return Convert.ToHexString(hash).ToLower();
        }
    }
}
