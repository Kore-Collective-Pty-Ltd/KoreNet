using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using KoreNet.API.Models;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IRealTimeSettlementService
    {
        Task<SettlementResult> ProcessRealTimeSettlementAsync(SettlementRequest request);
        Task<SettlementResult> ProcessSettlementAsync(SettlementRequest request);
        Task<bool> ValidateSettlementEligibilityAsync(string transactionId);
        Task<SettlementStatus> GetSettlementStatusAsync(string settlementId);
        Task<decimal> CalculateFinalityAsync(string transactionId);
    }

    public class RealTimeSettlementService : IRealTimeSettlementService
    {
        private readonly ILogger<RealTimeSettlementService> _logger;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly HttpClient _httpClient;

        // Settlement rail base URLs resolved from configuration
        private string SettlementGatewayUrl => _configuration["SETTLEMENT_GATEWAY_URL"]
            ?? _configuration["KORENET_SETTLEMENT_URL"]
            ?? throw new InvalidOperationException("SETTLEMENT_GATEWAY_URL is not configured.");

        public RealTimeSettlementService(
            ILogger<RealTimeSettlementService> logger,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _httpClient = httpClientFactory.CreateClient("SettlementGateway");
        }

        public async Task<SettlementResult> ProcessRealTimeSettlementAsync(SettlementRequest request)
        {
            var settlementId = _koreIdService.GenerateKoreIdWithCustomPrefix("STL");
            var startedAt    = DateTime.UtcNow;

            _logger.LogInformation(
                "REAL_TIME_SETTLEMENT_START settlementId={SettlementId} transactionId={TransactionId} amount={Amount} currency={Currency} rail={Rail}",
                settlementId, request.TransactionId, request.Amount, request.Currency, request.SettlementRail);

            await _auditTrail.LogAsync("RealTimeSettlement.Initiated", new
            {
                settlementId,
                transactionId   = request.TransactionId,
                koreId          = request.TransactionKoreId,
                amount          = request.Amount,
                currency        = request.Currency,
                rail            = request.SettlementRail,
                priority        = request.Priority,
                complianceChecks= request.ComplianceChecks,
                initiatedAt     = startedAt,
            });

            try
            {
                // Build settlement payload
                var payload = new
                {
                    settlement_id      = settlementId,
                    transaction_id     = request.TransactionId,
                    transaction_kore_id= request.TransactionKoreId,
                    amount             = request.Amount,
                    currency           = request.Currency,
                    settlement_rail    = request.SettlementRail,
                    priority           = request.Priority,
                    compliance_checks  = request.ComplianceChecks,
                    idempotency_key    = settlementId,
                    timestamp          = startedAt.ToString("O"),
                    hmac               = ComputeHmac(settlementId, request.Amount, request.Currency),
                };

                var response = await _httpClient.PostAsJsonAsync(
                    $"{SettlementGatewayUrl}/settlements/process", payload);

                if (!response.IsSuccessStatusCode)
                {
                    var errorBody = await response.Content.ReadAsStringAsync();
                    _logger.LogError(
                        "REAL_TIME_SETTLEMENT_GATEWAY_ERROR settlementId={SettlementId} statusCode={StatusCode} body={Body}",
                        settlementId, (int)response.StatusCode, errorBody);

                    await _auditTrail.LogAsync("RealTimeSettlement.GatewayError", new
                    {
                        settlementId,
                        statusCode = (int)response.StatusCode,
                        error      = errorBody,
                    });

                    return new SettlementResult
                    {
                        Success       = false,
                        SettlementId  = settlementId,
                        Status        = "GATEWAY_ERROR",
                        Error         = $"Gateway returned {(int)response.StatusCode}: {errorBody}",
                        Timestamp     = DateTime.UtcNow.ToString("O"),
                    };
                }

                var gatewayResult = await response.Content.ReadFromJsonAsync<GatewaySettlementResponse>();
                if (gatewayResult is null ||
                    string.IsNullOrWhiteSpace(gatewayResult.Reference) ||
                    string.IsNullOrWhiteSpace(gatewayResult.Status))
                {
                    _logger.LogError("REAL_TIME_SETTLEMENT_INVALID_ACK settlementId={SettlementId}", settlementId);
                    return new SettlementResult
                    {
                        Success = false,
                        SettlementId = settlementId,
                        Status = "INVALID_GATEWAY_ACK",
                        Error = "Settlement gateway returned no reference or status acknowledgement.",
                        Timestamp = DateTime.UtcNow.ToString("O"),
                    };
                }
                var finalitySeconds = (DateTime.UtcNow - startedAt).TotalSeconds;

                _logger.LogInformation(
                    "REAL_TIME_SETTLEMENT_COMPLETE settlementId={SettlementId} gatewayRef={GatewayRef} finalitySeconds={FinalitySeconds:F4}",
                    settlementId, gatewayResult?.Reference, finalitySeconds);

                await _auditTrail.LogAsync("RealTimeSettlement.Completed", new
                {
                    settlementId,
                    gatewayReference    = gatewayResult?.Reference,
                    blockchainTxHash    = gatewayResult?.BlockchainTxHash,
                    finalitySeconds,
                    completedAt         = DateTime.UtcNow,
                });

                return new SettlementResult
                {
                    Success              = true,
                    SettlementId         = settlementId,
                    Reference            = gatewayResult.Reference,
                    Status               = gatewayResult.Status,
                    Timestamp            = DateTime.UtcNow.ToString("O"),
                    FinalityTimeSeconds  = finalitySeconds,
                    BlockchainTxHash     = gatewayResult.BlockchainTxHash ?? string.Empty,
                };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex,
                    "REAL_TIME_SETTLEMENT_NETWORK_ERROR settlementId={SettlementId}", settlementId);

                await _auditTrail.LogAsync("RealTimeSettlement.NetworkError", new
                {
                    settlementId,
                    error     = ex.Message,
                    erroredAt = DateTime.UtcNow,
                });

                return new SettlementResult
                {
                    Success      = false,
                    SettlementId = settlementId,
                    Status       = "NETWORK_ERROR",
                    Error        = ex.Message,
                    Timestamp    = DateTime.UtcNow.ToString("O"),
                };
            }
        }

        public Task<SettlementResult> ProcessSettlementAsync(SettlementRequest request)
            => ProcessRealTimeSettlementAsync(request);

        public async Task<bool> ValidateSettlementEligibilityAsync(string transactionId)
        {
            if (string.IsNullOrWhiteSpace(transactionId))
                return false;

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{SettlementGatewayUrl}/settlements/eligibility/{Uri.EscapeDataString(transactionId)}");

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning(
                        "SETTLEMENT_ELIGIBILITY_NEGATIVE transactionId={TransactionId} statusCode={StatusCode}",
                        transactionId, (int)response.StatusCode);
                    return false;
                }

                var result = await response.Content.ReadFromJsonAsync<EligibilityResponse>();
                return result?.Eligible == true;
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex,
                    "SETTLEMENT_ELIGIBILITY_CHECK_FAILED transactionId={TransactionId}", transactionId);
                // Fail-closed: if gateway is unreachable, reject
                return false;
            }
        }

        public async Task<SettlementStatus> GetSettlementStatusAsync(string settlementId)
        {
            if (string.IsNullOrWhiteSpace(settlementId))
                return new SettlementStatus { Status = "UNKNOWN", ProcessedAt = DateTime.UtcNow };

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{SettlementGatewayUrl}/settlements/{Uri.EscapeDataString(settlementId)}/status");

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning(
                        "SETTLEMENT_STATUS_FETCH_FAILED settlementId={SettlementId} statusCode={StatusCode}",
                        settlementId, (int)response.StatusCode);
                    return new SettlementStatus { Status = "UNKNOWN", ProcessedAt = DateTime.UtcNow };
                }

                var status = await response.Content.ReadFromJsonAsync<SettlementStatus>();
                return status ?? new SettlementStatus { Status = "UNKNOWN", ProcessedAt = DateTime.UtcNow };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex,
                    "SETTLEMENT_STATUS_NETWORK_ERROR settlementId={SettlementId}", settlementId);
                return new SettlementStatus { Status = "NETWORK_ERROR", ProcessedAt = DateTime.UtcNow };
            }
        }

        public async Task<decimal> CalculateFinalityAsync(string transactionId)
        {
            if (string.IsNullOrWhiteSpace(transactionId))
                return 0m;

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{SettlementGatewayUrl}/settlements/finality/{Uri.EscapeDataString(transactionId)}");

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning(
                        "CALCULATE_FINALITY_FAILED transactionId={TransactionId} statusCode={StatusCode}",
                        transactionId, (int)response.StatusCode);
                    return 0m;
                }

                var result = await response.Content.ReadFromJsonAsync<FinalityResponse>();
                return result?.FinalityTimeSeconds ?? 0m;
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex,
                    "CALCULATE_FINALITY_NETWORK_ERROR transactionId={TransactionId}", transactionId);
                return 0m;
            }
        }

        // ── Helpers ─────────────────────────────────────────────────────────────

        private string ComputeHmac(string settlementId, decimal amount, string currency)
        {
            var secret = _configuration["SETTLEMENT_HMAC_SECRET"] ?? string.Empty;
            if (string.IsNullOrWhiteSpace(secret))
            {
                _logger.LogWarning("SETTLEMENT_HMAC_SECRET not configured — skipping HMAC");
                return string.Empty;
            }
            var message = $"{settlementId}|{amount:F2}|{currency.ToUpperInvariant()}";
            var keyBytes = Encoding.UTF8.GetBytes(secret);
            var msgBytes = Encoding.UTF8.GetBytes(message);
            using var hmac = new HMACSHA256(keyBytes);
            return Convert.ToHexString(hmac.ComputeHash(msgBytes)).ToLowerInvariant();
        }

        // Gateway DTO contracts
        private sealed class GatewaySettlementResponse
        {
            public string Reference { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
            public string BlockchainTxHash { get; set; } = string.Empty;
        }

        private sealed class EligibilityResponse
        {
            public bool Eligible { get; set; }
            public string Reason { get; set; } = string.Empty;
        }

        private sealed class FinalityResponse
        {
            public decimal FinalityTimeSeconds { get; set; }
        }
    }

    public class SettlementRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string TransactionKoreId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SettlementRail { get; set; } = string.Empty;
        public string Priority { get; set; } = string.Empty;
        public Dictionary<string, object> ComplianceChecks { get; set; } = new();
    }

    public class SettlementResult
    {
        public bool Success { get; set; }
        public string SettlementId { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public double FinalityTimeSeconds { get; set; }
        public string BlockchainTxHash { get; set; } = string.Empty;
    }

    public class SettlementStatus
    {
        public string Status { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; }
    }
}

