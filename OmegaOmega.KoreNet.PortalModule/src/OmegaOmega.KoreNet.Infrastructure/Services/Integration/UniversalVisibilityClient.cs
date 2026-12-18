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
    public class UniversalVisibilityClient : IUniversalVisibilityClient
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<UniversalVisibilityClient> _logger;
        private readonly KoreNetOptions _options;
        private readonly string _lickHmacKey;

        public UniversalVisibilityClient(
            HttpClient httpClient,
            ILogger<UniversalVisibilityClient> logger,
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

        public async Task<SystemDashboardData> GetSystemDashboardAsync(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching system dashboard data");
                
                var escrowMetrics = await GetEscrowMetricsAsync(ct);
                var settlementMetrics = await GetSettlementMetricsAsync(ct);
                var paymentMetrics = await GetPaymentMetricsAsync(ct);
                var systemHealth = await GetSystemHealthAsync(ct);
                var activeAlerts = await GetActiveAlertsAsync(null, ct);
                var globalMeshStatus = await GetGlobalMeshStatusAsync(ct);
                var blockchainMetrics = await GetBlockchainMetricsAsync(ct);

                return new SystemDashboardData
                {
                    EscrowMetrics = escrowMetrics,
                    SettlementMetrics = settlementMetrics,
                    PaymentMetrics = paymentMetrics,
                    SystemHealth = systemHealth,
                    ActiveAlerts = activeAlerts,
                    GlobalMeshStatus = globalMeshStatus,
                    BlockchainMetrics = blockchainMetrics,
                    RefreshedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch system dashboard");
                return new SystemDashboardData { RefreshedAt = DateTime.UtcNow };
            }
        }

        public async Task<EscrowVisibilityData> GetEscrowVisibilityAsync(string escrowId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching escrow visibility for {EscrowId}", escrowId);
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, $"/visibility/escrows/{escrowId}");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<EscrowVisibilityData>(cancellationToken: ct);
                    return result ?? CreateDefaultEscrowVisibility(escrowId);
                }
                
                return CreateDefaultEscrowVisibility(escrowId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch escrow visibility for {EscrowId}", escrowId);
                return CreateDefaultEscrowVisibility(escrowId);
            }
        }

        public async Task<SettlementTrackingData> TrackSettlementAsync(string settlementId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Tracking settlement {SettlementId}", settlementId);
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, $"/visibility/settlements/{settlementId}");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<SettlementTrackingData>(cancellationToken: ct);
                    return result ?? CreateDefaultSettlementTracking(settlementId);
                }
                
                return CreateDefaultSettlementTracking(settlementId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to track settlement {SettlementId}", settlementId);
                return CreateDefaultSettlementTracking(settlementId);
            }
        }

        public async Task<List<AlertData>> GetActiveAlertsAsync(AlertSeverity? severity = null, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching active alerts with severity: {Severity}", severity?.ToString() ?? "ALL");
                
                var path = severity.HasValue 
                    ? $"/visibility/alerts?severity={severity.Value}" 
                    : "/visibility/alerts";
                    
                var request = CreateAuthenticatedRequest(HttpMethod.Get, path);
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<List<AlertData>>(cancellationToken: ct);
                    return result ?? new List<AlertData>();
                }
                
                return new List<AlertData>(); // Production: empty list return
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch active alerts");
                return new List<AlertData>(); // Production: empty list return
            }
        }

        public async Task<ComplianceVisibilityData> GetComplianceVisibilityAsync(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching compliance visibility data");
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, "/visibility/compliance");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<ComplianceVisibilityData>(cancellationToken: ct);
                    return result ?? CreateDefaultComplianceVisibility();
                }
                
                return CreateDefaultComplianceVisibility();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch compliance visibility");
                return CreateDefaultComplianceVisibility();
            }
        }

        public async Task<TransactionFlowData> TraceTransactionFlowAsync(string transactionId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Tracing transaction flow for {TransactionId}", transactionId);
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, $"/visibility/transactions/{transactionId}/flow");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<TransactionFlowData>(cancellationToken: ct);
                    return result ?? CreateDefaultTransactionFlow(transactionId);
                }
                
                return CreateDefaultTransactionFlow(transactionId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to trace transaction flow for {TransactionId}", transactionId);
                return CreateDefaultTransactionFlow(transactionId);
            }
        }

        public async Task<SystemHealthData> GetSystemHealthAsync(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching system health data");
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, "/visibility/health");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<SystemHealthData>(cancellationToken: ct);
                    return result ?? CreateDefaultSystemHealth();
                }
                
                return CreateDefaultSystemHealth();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch system health");
                return CreateDefaultSystemHealth();
            }
        }

        public async Task<GlobalMeshStatus> GetGlobalMeshStatusAsync(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching global mesh status");
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, "/visibility/globalmesh");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<GlobalMeshStatus>(cancellationToken: ct);
                    return result ?? CreateDefaultGlobalMeshStatus();
                }
                
                return CreateDefaultGlobalMeshStatus();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch global mesh status");
                return CreateDefaultGlobalMeshStatus();
            }
        }

        public async Task<List<ModuleHealthStatus>> GetAllModulesHealthAsync(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching all modules health");
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, "/visibility/modules/health");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<List<ModuleHealthStatus>>(cancellationToken: ct);
                    return result ?? new List<ModuleHealthStatus>();
                }
                
                return new List<ModuleHealthStatus>(); // Production: empty list return
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch modules health");
                return new List<ModuleHealthStatus>(); // Production: empty list return
            }
        }

        public async Task<VisibilityULLBroadcastStatus> GetULLBroadcastStatusAsync(string broadcastId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Fetching ULL broadcast status for {BroadcastId}", broadcastId);
                
                var request = CreateAuthenticatedRequest(HttpMethod.Get, $"/visibility/ull/broadcasts/{broadcastId}");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<VisibilityULLBroadcastStatus>(cancellationToken: ct);
                    return result ?? new VisibilityULLBroadcastStatus { BroadcastId = broadcastId };
                }
                
                return new VisibilityULLBroadcastStatus { BroadcastId = broadcastId };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to fetch ULL broadcast status for {BroadcastId}", broadcastId);
                return new VisibilityULLBroadcastStatus { BroadcastId = broadcastId };
            }
        }

        private async Task<EscrowMetrics> GetEscrowMetricsAsync(CancellationToken ct)
        {
            try
            {
                var request = CreateAuthenticatedRequest(HttpMethod.Get, "/visibility/metrics/escrows");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<EscrowMetrics>(cancellationToken: ct);
                    return result ?? new EscrowMetrics();
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to fetch escrow metrics");
            }
            return new EscrowMetrics();
        }

        private async Task<SettlementMetrics> GetSettlementMetricsAsync(CancellationToken ct)
        {
            try
            {
                var request = CreateAuthenticatedRequest(HttpMethod.Get, "/visibility/metrics/settlements");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<SettlementMetrics>(cancellationToken: ct);
                    return result ?? new SettlementMetrics();
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to fetch settlement metrics");
            }
            return new SettlementMetrics();
        }

        private async Task<PaymentMetrics> GetPaymentMetricsAsync(CancellationToken ct)
        {
            try
            {
                var request = CreateAuthenticatedRequest(HttpMethod.Get, "/visibility/metrics/payments");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<PaymentMetrics>(cancellationToken: ct);
                    return result ?? new PaymentMetrics();
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to fetch payment metrics");
            }
            return new PaymentMetrics();
        }

        private async Task<BlockchainMetrics> GetBlockchainMetricsAsync(CancellationToken ct)
        {
            try
            {
                var request = CreateAuthenticatedRequest(HttpMethod.Get, "/visibility/metrics/blockchain");
                var response = await _httpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<BlockchainMetrics>(cancellationToken: ct);
                    return result ?? new BlockchainMetrics();
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to fetch blockchain metrics");
            }
            return new BlockchainMetrics();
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

        private static EscrowVisibilityData CreateDefaultEscrowVisibility(string escrowId) => new()
        {
            EscrowId = escrowId,
            State = "UNKNOWN",
            CreatedAt = DateTime.UtcNow
        };

        private static SettlementTrackingData CreateDefaultSettlementTracking(string settlementId) => new()
        {
            SettlementId = settlementId,
            Status = "UNKNOWN",
            StartedAt = DateTime.UtcNow
        };

        private static ComplianceVisibilityData CreateDefaultComplianceVisibility() => new()
        {
            OverallComplianceScore = 0,
            CertificationStatus = "UNKNOWN"
        };

        private static TransactionFlowData CreateDefaultTransactionFlow(string transactionId) => new()
        {
            TransactionId = transactionId,
            CurrentStatus = "UNKNOWN"
        };

        private static SystemHealthData CreateDefaultSystemHealth() => new()
        {
            OverallHealth = "UNKNOWN",
            LastUpdated = DateTime.UtcNow
        };

        private static GlobalMeshStatus CreateDefaultGlobalMeshStatus() => new()
        {
            TotalNodes = 0,
            ActiveNodes = 0,
            LastSyncAt = DateTime.UtcNow
        };
    }
}
