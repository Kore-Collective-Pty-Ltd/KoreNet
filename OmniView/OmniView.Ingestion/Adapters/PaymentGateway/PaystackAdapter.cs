using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Dapper;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Npgsql;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace OmniView.Ingestion.Adapters.PaymentGateway
{
    public class PaystackAdapter : IPaymentGatewaySourceAdapter
    {
        private readonly ILogger<PaystackAdapter> _logger;
        private readonly PaystackConfig _config;
        private readonly HttpClient _httpClient;

        public string SourceName => "Paystack";
        public string SourceType => "PaymentGateway";
        public string GatewayName => "Paystack";
        public bool IsEnabled => _config.Enabled;

        public PaystackAdapter(
            ILogger<PaystackAdapter> logger,
            IOptions<OmniViewConfiguration> config,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _config = config.Value.PaymentGateways.Paystack;
            _httpClient = httpClientFactory.CreateClient("Paystack");
            
            if (!string.IsNullOrEmpty(_config.SecretKey))
            {
                _httpClient.DefaultRequestHeaders.Authorization = 
                    new AuthenticationHeaderValue("Bearer", _config.SecretKey);
            }
        }

        public async Task<bool> TestConnectionAsync(CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.SecretKey))
            {
                _logger.LogWarning("Paystack adapter is disabled or secret key is empty");
                return false;
            }

            try
            {
                var response = await _httpClient.GetAsync($"{_config.ApiBaseUrl}/balance", ct);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to test connection to Paystack API");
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
                result.ErrorMessage = "Paystack adapter is disabled";
                return result;
            }

            var startTime = DateTime.UtcNow;

            try
            {
                _logger.LogInformation(
                    "Ingesting transactions from Paystack. DateFrom: {DateFrom}, DateTo: {DateTo}",
                    dateFrom, dateTo);

                var gatewayTxs = await GetGatewayTransactionsAsync(dateFrom, dateTo, ct);

                foreach (var gtx in gatewayTxs)
                {
                    var transaction = MapToTransactionUnified(gtx);
                    result.Transactions.Add(transaction);
                }

                var webhookTxs = await GetWebhookTransactionsAsync(dateFrom, dateTo, ct);
                foreach (var wtx in webhookTxs)
                {
                    if (!result.Transactions.Exists(t => t.GatewayTransactionId == wtx.GatewayTransactionId))
                    {
                        var transaction = MapToTransactionUnified(wtx);
                        result.Transactions.Add(transaction);
                    }
                }

                result.Success = true;
                result.RecordsIngested = result.Transactions.Count;
                result.Duration = DateTime.UtcNow - startTime;

                _logger.LogInformation(
                    "Successfully ingested {Count} transactions from Paystack in {Duration}ms",
                    result.RecordsIngested, result.Duration.TotalMilliseconds);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to ingest transactions from Paystack");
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

            if (!IsEnabled || string.IsNullOrEmpty(_config.SecretKey))
            {
                return transactions;
            }

            try
            {
                var page = 1;
                var perPage = 100;
                var hasMore = true;

                while (hasMore)
                {
                    var url = $"{_config.ApiBaseUrl}/transaction?" +
                              $"from={dateFrom:yyyy-MM-ddTHH:mm:ssZ}&" +
                              $"to={dateTo:yyyy-MM-ddTHH:mm:ssZ}&" +
                              $"page={page}&perPage={perPage}";

                    var response = await _httpClient.GetAsync(url, ct);
                    if (!response.IsSuccessStatusCode)
                    {
                        _logger.LogWarning("Paystack API returned {StatusCode}", response.StatusCode);
                        break;
                    }

                    var content = await response.Content.ReadAsStringAsync(ct);
                    var apiResponse = JsonSerializer.Deserialize<PaystackListResponse>(content);

                    if (apiResponse?.data == null || apiResponse.data.Count == 0)
                    {
                        hasMore = false;
                        continue;
                    }

                    foreach (var tx in apiResponse.data)
                    {
                        transactions.Add(new GatewayTransaction
                        {
                            GatewayTransactionId = tx.id?.ToString() ?? string.Empty,
                            Reference = tx.reference ?? string.Empty,
                            Amount = (tx.amount ?? 0) / 100m,
                            Currency = tx.currency ?? "NGN",
                            Status = tx.status ?? "unknown",
                            Channel = tx.channel ?? "unknown",
                            CustomerEmail = tx.customer?.email,
                            CustomerId = tx.customer?.id?.ToString(),
                            CreatedAt = tx.created_at ?? DateTime.UtcNow,
                            PaidAt = tx.paid_at,
                            Metadata = tx.metadata ?? new Dictionary<string, object>()
                        });
                    }

                    hasMore = apiResponse.data.Count == perPage;
                    page++;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get gateway transactions from Paystack API");
            }

            return transactions;
        }

        private async Task<List<GatewayTransaction>> GetWebhookTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            CancellationToken ct = default)
        {
            var transactions = new List<GatewayTransaction>();

            if (string.IsNullOrEmpty(_config.WebhookLogDbConnection))
            {
                return transactions;
            }

            try
            {
                await using var connection = KoreDb.CreateResolved(_config.WebhookLogDbConnection);
                await connection.OpenAsync(ct);

                var sql = @"
                    SELECT 
                        event_id as EventId,
                        event_type as EventType,
                        transaction_reference as Reference,
                        amount as Amount,
                        currency as Currency,
                        status as Status,
                        customer_email as CustomerEmail,
                        received_at as ReceivedAt,
                        payload as PayloadJson
                    FROM paystack_webhooks
                    WHERE received_at >= @DateFrom AND received_at <= @DateTo
                    ORDER BY received_at ASC";

                var rows = await connection.QueryAsync<WebhookRow>(
                    sql, new { DateFrom = dateFrom, DateTo = dateTo });

                foreach (var row in rows)
                {
                    transactions.Add(new GatewayTransaction
                    {
                        GatewayTransactionId = row.EventId,
                        Reference = row.Reference ?? string.Empty,
                        Amount = row.Amount / 100m,
                        Currency = row.Currency ?? "NGN",
                        Status = row.Status ?? "unknown",
                        CustomerEmail = row.CustomerEmail,
                        CreatedAt = row.ReceivedAt,
                        Metadata = ParseMetadata(row.PayloadJson)
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get webhook transactions from Paystack database");
            }

            return transactions;
        }

        public async Task<GatewayTransactionStatus> GetTransactionStatusAsync(
            string transactionId,
            CancellationToken ct = default)
        {
            var status = new GatewayTransactionStatus { TransactionId = transactionId };

            if (!IsEnabled || string.IsNullOrEmpty(_config.SecretKey))
            {
                status.Status = "UNKNOWN";
                return status;
            }

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_config.ApiBaseUrl}/transaction/verify/{transactionId}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var apiResponse = JsonSerializer.Deserialize<PaystackVerifyResponse>(content);

                    if (apiResponse?.data != null)
                    {
                        status.Status = apiResponse.data.status?.ToUpper() ?? "UNKNOWN";
                        status.GatewayStatus = apiResponse.data.gateway_response;
                        status.Amount = (apiResponse.data.amount ?? 0) / 100m;
                        status.Currency = apiResponse.data.currency ?? "NGN";
                        status.PaidAt = apiResponse.data.paid_at;
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get transaction status from Paystack for {TransactionId}", transactionId);
                status.Status = "ERROR";
                status.ErrorMessage = ex.Message;
            }

            return status;
        }

        private TransactionUnified MapToTransactionUnified(GatewayTransaction gtx)
        {
            var transaction = new TransactionUnified
            {
                TransactionId = gtx.GatewayTransactionId,
                PaymentGateway = GatewayName,
                GatewayTransactionId = gtx.GatewayTransactionId,
                GatewayStatus = gtx.Status,
                Reference = gtx.Reference,
                Amount = gtx.Amount,
                Currency = gtx.Currency,
                Type = TransactionType.PaymentGateway,
                Direction = TransactionDirection.Inbound,
                Status = MapStatus(gtx.Status),
                VisibilityState = MapVisibilityState(gtx.Status),
                CreatedAt = gtx.CreatedAt,
                ProcessedAt = gtx.PaidAt ?? gtx.CreatedAt,
                CompletedAt = gtx.PaidAt,
                ReceiverEmail = gtx.CustomerEmail
            };

            transaction.SourceSystems.Add(SourceName);

            if (gtx.Metadata.TryGetValue("kore_id", out var koreId))
            {
                transaction.KoreId = koreId?.ToString();
            }
            if (gtx.Metadata.TryGetValue("vault_id", out var vaultId))
            {
                transaction.VaultId = vaultId?.ToString();
            }

            return transaction;
        }

        private TransactionStatus MapStatus(string status) => status.ToLower() switch
        {
            "success" => TransactionStatus.Completed,
            "pending" => TransactionStatus.Pending,
            "failed" => TransactionStatus.Failed,
            "abandoned" => TransactionStatus.Cancelled,
            "reversed" => TransactionStatus.Reversed,
            _ => TransactionStatus.Unknown
        };

        private VisibilityState MapVisibilityState(string status) => status.ToLower() switch
        {
            "success" => VisibilityState.Spendable,
            "pending" => VisibilityState.Visible,
            _ => VisibilityState.NotVisible
        };

        private Dictionary<string, object> ParseMetadata(string? json)
        {
            if (string.IsNullOrEmpty(json))
            {
                return new Dictionary<string, object>(); // Production: empty dictionary return
            }

            try
            {
                return JsonSerializer.Deserialize<Dictionary<string, object>>(json)
                    ?? new Dictionary<string, object>();
            }
            catch
            {
                return new Dictionary<string, object>(); // Production: empty dictionary return
            }
        }

        private class PaystackListResponse
        {
            public bool status { get; set; }
            public string? message { get; set; }
            public List<PaystackTransaction>? data { get; set; }
        }

        private class PaystackVerifyResponse
        {
            public bool status { get; set; }
            public string? message { get; set; }
            public PaystackTransaction? data { get; set; }
        }

        private class PaystackTransaction
        {
            public long? id { get; set; }
            public string? reference { get; set; }
            public long? amount { get; set; }
            public string? currency { get; set; }
            public string? status { get; set; }
            public string? channel { get; set; }
            public string? gateway_response { get; set; }
            public DateTime? created_at { get; set; }
            public DateTime? paid_at { get; set; }
            public PaystackCustomer? customer { get; set; }
            public Dictionary<string, object>? metadata { get; set; }
        }

        private class PaystackCustomer
        {
            public long? id { get; set; }
            public string? email { get; set; }
        }

        private class WebhookRow
        {
            public string EventId { get; set; } = string.Empty;
            public string? EventType { get; set; }
            public string? Reference { get; set; }
            public decimal Amount { get; set; }
            public string? Currency { get; set; }
            public string? Status { get; set; }
            public string? CustomerEmail { get; set; }
            public DateTime ReceivedAt { get; set; }
            public string? PayloadJson { get; set; }
        }
    }
}
