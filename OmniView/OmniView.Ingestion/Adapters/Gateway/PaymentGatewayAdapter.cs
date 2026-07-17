using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;

namespace OmniView.Ingestion.Adapters.Gateway
{
    public class PaymentGatewayAdapter : IPaymentGatewaySourceAdapter
    {
        private readonly ILogger<PaymentGatewayAdapter> _logger;
        private readonly GatewayConfig _config;
        private readonly HttpClient _httpClient;

        public string SourceName => $"Gateway_{_config.Name}";
        public string SourceType => "PaymentGateway";
        public string GatewayName => _config.Name;
        public bool IsEnabled => _config.Enabled;

        public PaymentGatewayAdapter(
            ILogger<PaymentGatewayAdapter> logger,
            GatewayConfig config,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _config = config;
            _httpClient = httpClientFactory.CreateClient($"Gateway_{config.Name}");

            if (!string.IsNullOrEmpty(_config.BaseUrl))
            {
                _httpClient.BaseAddress = new Uri(_config.BaseUrl);
            }
        }

        public async Task<bool> TestConnectionAsync(CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.BaseUrl))
            {
                _logger.LogWarning("Gateway adapter {Gateway} is disabled or base URL is empty", GatewayName);
                return false;
            }

            try
            {
                await AuthenticateAsync(ct);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to test connection to {Gateway} API", GatewayName);
                return false;
            }
        }

        public async Task<SourceIngestionResult> IngestTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            List<string>? accountFilter = null,
            CancellationToken ct = default)
        {
            var result = new SourceIngestionResult
            {
                SourceName = SourceName
            };

            if (!IsEnabled)
            {
                result.Success = false;
                result.ErrorMessage = $"Gateway adapter {GatewayName} is disabled";
                return result;
            }

            var startTime = DateTime.UtcNow;

            try
            {
                _logger.LogInformation(
                    "Ingesting transactions from {Gateway}. DateFrom: {DateFrom}, DateTo: {DateTo}",
                    GatewayName, dateFrom, dateTo);

                var gatewayTxs = await GetGatewayTransactionsAsync(dateFrom, dateTo, ct);

                foreach (var gtx in gatewayTxs)
                {
                    if (accountFilter != null && accountFilter.Count > 0 &&
                        !accountFilter.Contains(gtx.CustomerId ?? ""))
                    {
                        continue;
                    }

                    var transaction = MapToTransactionUnified(gtx);
                    result.Transactions.Add(transaction);
                }

                result.Success = true;
                result.RecordsIngested = result.Transactions.Count;
                result.Duration = DateTime.UtcNow - startTime;

                _logger.LogInformation(
                    "Successfully ingested {Count} transactions from {Gateway} in {Duration}ms",
                    result.RecordsIngested, GatewayName, result.Duration.TotalMilliseconds);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to ingest transactions from {Gateway}", GatewayName);
                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.Duration = DateTime.UtcNow - startTime;
            }

            return result;
        }

        public async Task<List<GatewayTransaction>> GetGatewayTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            CancellationToken ct = default)
        {
            var transactions = new List<GatewayTransaction>();

            if (!IsEnabled || string.IsNullOrEmpty(_config.BaseUrl))
            {
                return transactions;
            }

            try
            {
                var token = await AuthenticateAsync(ct);
                if (string.IsNullOrEmpty(token))
                {
                    _logger.LogWarning("Failed to authenticate with {Gateway}", GatewayName);
                    return transactions;
                }

                _httpClient.DefaultRequestHeaders.Authorization =
                    new AuthenticationHeaderValue("Bearer", token);

                var url = $"payments?from={dateFrom:yyyy-MM-ddTHH:mm:ssZ}&to={dateTo:yyyy-MM-ddTHH:mm:ssZ}";

                var response = await _httpClient.GetAsync(url, ct);
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var apiResponse = JsonSerializer.Deserialize<GatewayApiResponse>(content,
                        new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (apiResponse?.Payments != null)
                    {
                        foreach (var payment in apiResponse.Payments)
                        {
                            transactions.Add(new GatewayTransaction
                            {
                                TransactionId = payment.PaymentId ?? string.Empty,
                                GatewayTransactionId = payment.PaymentId,
                                GatewayName = GatewayName,
                                TransactionType = payment.PaymentMethod ?? "PAYMENT",
                                Channel = "API",
                                Amount = payment.Amount ?? 0,
                                Currency = payment.Currency ?? "USD",
                                Status = payment.Status ?? "UNKNOWN",
                                CustomerId = payment.CustomerId,
                                CustomerEmail = payment.CustomerEmail,
                                PaymentMethod = payment.PaymentMethod,
                                CreatedAt = payment.CreatedAt ?? DateTime.UtcNow,
                                CompletedAt = payment.CompletedAt,
                                PaidAt = payment.CompletedAt,
                                Reference = payment.Reference,
                                Metadata = payment.Metadata != null 
                                    ? new Dictionary<string, object>(payment.Metadata.Select(kv => new KeyValuePair<string, object>(kv.Key, kv.Value)))
                                    : new Dictionary<string, object>()
                            });
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get transactions from {Gateway} API", GatewayName);
            }

            return transactions;
        }

        public async Task<GatewayTransactionStatus> GetTransactionStatusAsync(
            string transactionId,
            CancellationToken ct = default)
        {
            var status = new GatewayTransactionStatus
            {
                TransactionId = transactionId
            };

            if (!IsEnabled || string.IsNullOrEmpty(_config.BaseUrl))
            {
                status.Status = "UNKNOWN";
                status.ErrorMessage = "Gateway adapter is disabled";
                return status;
            }

            try
            {
                var token = await AuthenticateAsync(ct);
                if (string.IsNullOrEmpty(token))
                {
                    status.Status = "UNKNOWN";
                    status.ErrorMessage = "Authentication failed";
                    return status;
                }

                _httpClient.DefaultRequestHeaders.Authorization =
                    new AuthenticationHeaderValue("Bearer", token);

                var response = await _httpClient.GetAsync($"payments/{transactionId}", ct);
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var payment = JsonSerializer.Deserialize<GatewayPayment>(content,
                        new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (payment != null)
                    {
                        status.Status = payment.Status ?? "UNKNOWN";
                        status.GatewayStatus = payment.Status;
                        status.Amount = payment.Amount;
                        status.Currency = payment.Currency;
                        status.PaidAt = payment.CompletedAt;
                    }
                }
                else
                {
                    status.Status = "NOT_FOUND";
                    status.ErrorCode = response.StatusCode.ToString();
                    status.ErrorMessage = $"Transaction not found: {response.StatusCode}";
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get transaction status for {TransactionId} from {Gateway}", transactionId, GatewayName);
                status.Status = "ERROR";
                status.ErrorMessage = ex.Message;
            }

            return status;
        }

        private async Task<string?> AuthenticateAsync(CancellationToken ct = default)
        {
            if (_config.AuthType?.ToUpper() == "API_KEY")
            {
                return _config.ApiKey;
            }

            try
            {
                var tokenUrl = $"{_config.BaseUrl}/oauth/token";
                var content = new FormUrlEncodedContent(new Dictionary<string, string>
                {
                    ["grant_type"] = "client_credentials",
                    ["client_id"] = _config.ClientId ?? string.Empty,
                    ["client_secret"] = _config.ClientSecret ?? string.Empty
                });

                var response = await _httpClient.PostAsync(tokenUrl, content, ct);
                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var tokenResponse = JsonSerializer.Deserialize<OAuthTokenResponse>(responseContent,
                        new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    return tokenResponse?.AccessToken;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to authenticate with {Gateway}", GatewayName);
            }

            return null;
        }

        private TransactionUnified MapToTransactionUnified(GatewayTransaction gtx)
        {
            var transaction = new TransactionUnified
            {
                TransactionId = gtx.TransactionId,
                Reference = gtx.Reference,
                Amount = gtx.Amount,
                Currency = gtx.Currency,
                Type = TransactionType.GatewayPayment,
                Direction = TransactionDirection.Inbound,
                Status = MapStatus(gtx.Status),
                VisibilityState = MapVisibilityState(gtx.Status),
                CreatedAt = gtx.CreatedAt,
                ProcessedAt = gtx.CreatedAt,
                CompletedAt = gtx.CompletedAt
            };

            transaction.SourceSystems.Add(SourceName);

            transaction.SourceMetadata["gateway_name"] = gtx.GatewayName;
            transaction.SourceMetadata["customer_id"] = gtx.CustomerId ?? "";
            transaction.SourceMetadata["payment_method"] = gtx.PaymentMethod ?? "";
            transaction.SourceMetadata["channel"] = gtx.Channel ?? "";

            return transaction;
        }

        private TransactionStatus MapStatus(string? status) => status?.ToUpper() switch
        {
            "SUCCEEDED" or "COMPLETED" or "CAPTURED" => TransactionStatus.Completed,
            "PENDING" or "PROCESSING" => TransactionStatus.Pending,
            "FAILED" => TransactionStatus.Failed,
            "CANCELLED" or "VOIDED" => TransactionStatus.Cancelled,
            "REFUNDED" => TransactionStatus.Reversed,
            "DISPUTED" => TransactionStatus.OnHold,
            _ => TransactionStatus.Unknown
        };

        private VisibilityState MapVisibilityState(string? status) => status?.ToUpper() switch
        {
            "SUCCEEDED" or "COMPLETED" or "CAPTURED" => VisibilityState.Available,
            "PENDING" or "PROCESSING" => VisibilityState.Visible,
            "DISPUTED" => VisibilityState.NotVisible,
            _ => VisibilityState.NotVisible
        };

        private class GatewayApiResponse
        {
            public List<GatewayPayment>? Payments { get; set; }
            public int? TotalCount { get; set; }
            public bool? HasMore { get; set; }
        }

        private class GatewayPayment
        {
            public string? PaymentId { get; set; }
            public string? CustomerId { get; set; }
            public decimal? Amount { get; set; }
            public string? Currency { get; set; }
            public string? Status { get; set; }
            public string? PaymentMethod { get; set; }
            public DateTime? CreatedAt { get; set; }
            public DateTime? CompletedAt { get; set; }
            public string? Reference { get; set; }
            public string? CustomerEmail { get; set; }
            public Dictionary<string, string>? Metadata { get; set; }
        }

        private class OAuthTokenResponse
        {
            public string? AccessToken { get; set; }
            public string? TokenType { get; set; }
            public int? ExpiresIn { get; set; }
        }
    }

    public class GatewayConfig
    {
        public string Name { get; set; } = string.Empty;
        public bool Enabled { get; set; }
        public string? BaseUrl { get; set; }
        public string? AuthType { get; set; }
        public string? ApiKey { get; set; }
        public string? ClientId { get; set; }
        public string? ClientSecret { get; set; }
    }
}
