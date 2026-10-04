using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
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
    public class StripeAdapter : IPaymentGatewaySourceAdapter
    {
        private readonly ILogger<StripeAdapter> _logger;
        private readonly StripeConfig _config;
        private readonly HttpClient _httpClient;
        private readonly string _accountName;

        public string SourceName => $"Stripe_{_accountName}";
        public string SourceType => "PaymentGateway";
        public string GatewayName => "Stripe";
        public bool IsEnabled => _config.Enabled;

        public StripeAdapter(
            ILogger<StripeAdapter> logger,
            StripeConfig config,
            IHttpClientFactory httpClientFactory,
            string accountName)
        {
            _logger = logger;
            _config = config;
            _accountName = accountName;
            _httpClient = httpClientFactory.CreateClient($"Stripe_{accountName}");
            _httpClient.BaseAddress = new Uri("https://api.stripe.com/v1/");

            if (!string.IsNullOrEmpty(_config.SecretKey))
            {
                var authBytes = Encoding.ASCII.GetBytes($"{_config.SecretKey}:");
                _httpClient.DefaultRequestHeaders.Authorization =
                    new AuthenticationHeaderValue("Basic", Convert.ToBase64String(authBytes));
            }
        }

        public async Task<bool> TestConnectionAsync(CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.SecretKey))
            {
                _logger.LogWarning("Stripe adapter {Account} is disabled or secret key is empty", _accountName);
                return false;
            }

            try
            {
                var response = await _httpClient.GetAsync("balance", ct);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to test connection to Stripe API for {Account}", _accountName);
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
                result.ErrorMessage = $"Stripe adapter {_accountName} is disabled";
                return result;
            }

            var startTime = DateTime.UtcNow;

            try
            {
                _logger.LogInformation(
                    "Ingesting transactions from Stripe {Account}. DateFrom: {DateFrom}, DateTo: {DateTo}",
                    _accountName, dateFrom, dateTo);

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
                    "Successfully ingested {Count} transactions from Stripe {Account} in {Duration}ms",
                    result.RecordsIngested, _accountName, result.Duration.TotalMilliseconds);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to ingest transactions from Stripe {Account}", _accountName);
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
                var fromTimestamp = new DateTimeOffset(dateFrom).ToUnixTimeSeconds();
                var toTimestamp = new DateTimeOffset(dateTo).ToUnixTimeSeconds();
                string? startingAfter = null;
                var hasMore = true;

                while (hasMore)
                {
                    var url = $"charges?created[gte]={fromTimestamp}&created[lte]={toTimestamp}&limit=100";
                    if (!string.IsNullOrEmpty(startingAfter))
                    {
                        url += $"&starting_after={startingAfter}";
                    }

                    var response = await _httpClient.GetAsync(url, ct);
                    if (!response.IsSuccessStatusCode)
                    {
                        _logger.LogWarning("Stripe API returned {StatusCode} for {Account}", 
                            response.StatusCode, _accountName);
                        break;
                    }

                    var content = await response.Content.ReadAsStringAsync(ct);
                    var apiResponse = JsonSerializer.Deserialize<StripeListResponse>(content);

                    if (apiResponse?.data == null || apiResponse.data.Count == 0)
                    {
                        hasMore = false;
                        continue;
                    }

                    foreach (var charge in apiResponse.data)
                    {
                        transactions.Add(new GatewayTransaction
                        {
                            GatewayTransactionId = charge.id ?? string.Empty,
                            Reference = charge.payment_intent ?? charge.id ?? string.Empty,
                            Amount = (charge.amount ?? 0) / 100m,
                            Currency = charge.currency?.ToUpper() ?? "USD",
                            Status = MapStripeStatus(charge.status, charge.paid, charge.refunded),
                            Channel = charge.payment_method_details?.type ?? "card",
                            CustomerEmail = charge.receipt_email ?? charge.billing_details?.email,
                            CustomerId = charge.customer,
                            CreatedAt = DateTimeOffset.FromUnixTimeSeconds(charge.created ?? 0).UtcDateTime,
                            PaidAt = charge.paid == true ? 
                                DateTimeOffset.FromUnixTimeSeconds(charge.created ?? 0).UtcDateTime : null,
                            Metadata = charge.metadata ?? new Dictionary<string, object>()
                        });
                    }

                    hasMore = apiResponse.has_more;
                    if (apiResponse.data.Count > 0)
                    {
                        startingAfter = apiResponse.data[^1].id;
                    }
                }

                var payouts = await GetPayoutsAsync(dateFrom, dateTo, ct);
                transactions.AddRange(payouts);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get gateway transactions from Stripe API for {Account}", _accountName);
            }

            return transactions;
        }

        private async Task<List<GatewayTransaction>> GetPayoutsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            CancellationToken ct = default)
        {
            var transactions = new List<GatewayTransaction>();

            try
            {
                var fromTimestamp = new DateTimeOffset(dateFrom).ToUnixTimeSeconds();
                var toTimestamp = new DateTimeOffset(dateTo).ToUnixTimeSeconds();

                var url = $"payouts?created[gte]={fromTimestamp}&created[lte]={toTimestamp}&limit=100";
                var response = await _httpClient.GetAsync(url, ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var apiResponse = JsonSerializer.Deserialize<StripePayoutListResponse>(content);

                    if (apiResponse?.data != null)
                    {
                        foreach (var payout in apiResponse.data)
                        {
                            transactions.Add(new GatewayTransaction
                            {
                                GatewayTransactionId = payout.id ?? string.Empty,
                                Reference = payout.id ?? string.Empty,
                                Amount = (payout.amount ?? 0) / 100m,
                                Currency = payout.currency?.ToUpper() ?? "USD",
                                Status = payout.status ?? "unknown",
                                Channel = "payout",
                                CreatedAt = DateTimeOffset.FromUnixTimeSeconds(payout.created ?? 0).UtcDateTime,
                                PaidAt = payout.arrival_date.HasValue ?
                                    DateTimeOffset.FromUnixTimeSeconds(payout.arrival_date.Value).UtcDateTime : null,
                                Metadata = new Dictionary<string, object>
                                {
                                    ["type"] = "payout",
                                    ["destination"] = payout.destination ?? string.Empty
                                }
                            });
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get payouts from Stripe API for {Account}", _accountName);
            }

            return transactions;
        }

        private async Task<List<GatewayTransaction>> GetWebhookTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            CancellationToken ct = default)
        {
            var transactions = new List<GatewayTransaction>();

            if (string.IsNullOrEmpty(_config.WebhookDbConnection))
            {
                return transactions;
            }

            try
            {
                await using var connection = KoreDb.CreateResolved(_config.WebhookDbConnection);
                await connection.OpenAsync(ct);

                var sql = @"
                    SELECT 
                        event_id as EventId,
                        event_type as EventType,
                        charge_id as ChargeId,
                        amount as Amount,
                        currency as Currency,
                        status as Status,
                        customer_email as CustomerEmail,
                        received_at as ReceivedAt,
                        payload as PayloadJson
                    FROM stripe_webhooks
                    WHERE received_at >= @DateFrom AND received_at <= @DateTo
                    ORDER BY received_at ASC";

                var rows = await connection.QueryAsync<WebhookRow>(
                    sql, new { DateFrom = dateFrom, DateTo = dateTo });

                foreach (var row in rows)
                {
                    transactions.Add(new GatewayTransaction
                    {
                        GatewayTransactionId = row.ChargeId ?? row.EventId,
                        Reference = row.ChargeId ?? row.EventId,
                        Amount = row.Amount / 100m,
                        Currency = row.Currency?.ToUpper() ?? "USD",
                        Status = row.Status ?? "unknown",
                        CustomerEmail = row.CustomerEmail,
                        CreatedAt = row.ReceivedAt,
                        Metadata = ParseMetadata(row.PayloadJson)
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get webhook transactions from Stripe database for {Account}", _accountName);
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
                var response = await _httpClient.GetAsync($"charges/{transactionId}", ct);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var charge = JsonSerializer.Deserialize<StripeCharge>(content);

                    if (charge != null)
                    {
                        status.Status = MapStripeStatus(charge.status, charge.paid, charge.refunded);
                        status.GatewayStatus = charge.status;
                        status.Amount = (charge.amount ?? 0) / 100m;
                        status.Currency = charge.currency?.ToUpper() ?? "USD";
                        status.PaidAt = charge.paid == true ?
                            DateTimeOffset.FromUnixTimeSeconds(charge.created ?? 0).UtcDateTime : null;
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get transaction status from Stripe for {TransactionId}", transactionId);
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
                PaymentGateway = $"{GatewayName}_{_accountName}",
                GatewayTransactionId = gtx.GatewayTransactionId,
                GatewayStatus = gtx.Status,
                Reference = gtx.Reference,
                Amount = gtx.Amount,
                Currency = gtx.Currency,
                Type = gtx.Channel == "payout" ? TransactionType.Payout : TransactionType.PaymentGateway,
                Direction = gtx.Channel == "payout" ? TransactionDirection.Outbound : TransactionDirection.Inbound,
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

        private string MapStripeStatus(string? status, bool? paid, bool? refunded)
        {
            if (refunded == true) return "refunded";
            if (paid == true) return "succeeded";
            return status ?? "unknown";
        }

        private TransactionStatus MapStatus(string status) => status.ToLower() switch
        {
            "succeeded" => TransactionStatus.Completed,
            "pending" => TransactionStatus.Pending,
            "failed" => TransactionStatus.Failed,
            "refunded" => TransactionStatus.Reversed,
            "paid" => TransactionStatus.Completed,
            _ => TransactionStatus.Unknown
        };

        private VisibilityState MapVisibilityState(string status) => status.ToLower() switch
        {
            "succeeded" => VisibilityState.Spendable,
            "paid" => VisibilityState.Spendable,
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

        private class StripeListResponse
        {
            public List<StripeCharge>? data { get; set; }
            public bool has_more { get; set; }
        }

        private class StripePayoutListResponse
        {
            public List<StripePayout>? data { get; set; }
            public bool has_more { get; set; }
        }

        private class StripeCharge
        {
            public string? id { get; set; }
            public long? amount { get; set; }
            public string? currency { get; set; }
            public string? status { get; set; }
            public bool? paid { get; set; }
            public bool? refunded { get; set; }
            public long? created { get; set; }
            public string? payment_intent { get; set; }
            public string? customer { get; set; }
            public string? receipt_email { get; set; }
            public StripeBillingDetails? billing_details { get; set; }
            public StripePaymentMethodDetails? payment_method_details { get; set; }
            public Dictionary<string, object>? metadata { get; set; }
        }

        private class StripePayout
        {
            public string? id { get; set; }
            public long? amount { get; set; }
            public string? currency { get; set; }
            public string? status { get; set; }
            public long? created { get; set; }
            public long? arrival_date { get; set; }
            public string? destination { get; set; }
        }

        private class StripeBillingDetails
        {
            public string? email { get; set; }
        }

        private class StripePaymentMethodDetails
        {
            public string? type { get; set; }
        }

        private class WebhookRow
        {
            public string EventId { get; set; } = string.Empty;
            public string? EventType { get; set; }
            public string? ChargeId { get; set; }
            public decimal Amount { get; set; }
            public string? Currency { get; set; }
            public string? Status { get; set; }
            public string? CustomerEmail { get; set; }
            public DateTime ReceivedAt { get; set; }
            public string? PayloadJson { get; set; }
        }
    }
}
