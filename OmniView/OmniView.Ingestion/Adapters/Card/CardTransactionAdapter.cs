using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Dapper;
using Microsoft.Extensions.Logging;
using Npgsql;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace OmniView.Ingestion.Adapters.Card
{
    public class CardTransactionAdapter : ICardProcessorSourceAdapter
    {
        private readonly ILogger<CardTransactionAdapter> _logger;
        private readonly CardSystemConfig _config;
        private readonly HttpClient _httpClient;

        public string SourceName => "CardSystem";
        public string SourceType => "Card";
        public string ProcessorName => _config.ProcessorName ?? "KoreCard";
        public bool IsEnabled => _config.Enabled;

        public CardTransactionAdapter(
            ILogger<CardTransactionAdapter> logger,
            CardSystemConfig config,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _config = config;
            _httpClient = httpClientFactory.CreateClient("CardSystem");

            if (!string.IsNullOrEmpty(_config.BaseUrl))
            {
                _httpClient.BaseAddress = new Uri(_config.BaseUrl);
            }
        }

        public async Task<bool> TestConnectionAsync(CancellationToken ct = default)
        {
            if (!IsEnabled)
            {
                _logger.LogWarning("Card adapter is disabled");
                return false;
            }

            try
            {
                if (!string.IsNullOrEmpty(_config.ConnectionString))
                {
                    await using var connection = KoreDb.CreateResolved(_config.ConnectionString);
                    await connection.OpenAsync(ct);
                    var result = await connection.ExecuteScalarAsync<int>("SELECT 1", ct);
                    return result == 1;
                }

                if (!string.IsNullOrEmpty(_config.BaseUrl))
                {
                    var token = await AuthenticateAsync(ct);
                    return !string.IsNullOrEmpty(token);
                }

                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to test connection to Card system");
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
                result.ErrorMessage = "Card adapter is disabled";
                return result;
            }

            var startTime = DateTime.UtcNow;

            try
            {
                _logger.LogInformation(
                    "Ingesting card transactions. DateFrom: {DateFrom}, DateTo: {DateTo}",
                    dateFrom, dateTo);

                var cardTxs = await GetCardTransactionsAsync(dateFrom, dateTo, null, ct);

                foreach (var ctx in cardTxs)
                {
                    if (accountFilter != null && accountFilter.Count > 0 &&
                        !accountFilter.Contains(ctx.CardToken ?? "") &&
                        !accountFilter.Contains(ctx.AccountId ?? ""))
                    {
                        continue;
                    }

                    var transaction = MapToTransactionUnified(ctx);
                    result.Transactions.Add(transaction);
                }

                result.Success = true;
                result.RecordsIngested = result.Transactions.Count;
                result.Duration = DateTime.UtcNow - startTime;

                _logger.LogInformation(
                    "Successfully ingested {Count} card transactions in {Duration}ms",
                    result.RecordsIngested, result.Duration.TotalMilliseconds);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to ingest card transactions");
                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.Duration = DateTime.UtcNow - startTime;
            }

            return result;
        }

        public async Task<List<CardTransaction>> GetCardTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? cardToken = null,
            CancellationToken ct = default)
        {
            var transactions = new List<CardTransaction>();

            if (!IsEnabled)
            {
                return transactions;
            }

            if (!string.IsNullOrEmpty(_config.ConnectionString))
            {
                transactions = await GetTransactionsFromDatabaseAsync(dateFrom, dateTo, cardToken, ct);
            }
            else if (!string.IsNullOrEmpty(_config.BaseUrl))
            {
                transactions = await GetTransactionsFromApiAsync(dateFrom, dateTo, cardToken, ct);
            }

            return transactions;
        }

        private async Task<List<CardTransaction>> GetTransactionsFromDatabaseAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? cardToken,
            CancellationToken ct)
        {
            var transactions = new List<CardTransaction>();

            try
            {
                await using var connection = KoreDb.CreateResolved(_config.ConnectionString);
                await connection.OpenAsync(ct);

                var sql = @"
                    SELECT 
                        transaction_id as TransactionId,
                        card_token as CardToken,
                        account_id as AccountId,
                        pan_last_four as PanLastFour,
                        transaction_type as TransactionType,
                        amount as Amount,
                        currency as Currency,
                        status as Status,
                        merchant_name as MerchantName,
                        merchant_category as MerchantCategory,
                        merchant_category_code as MerchantCategoryCode,
                        merchant_country as MerchantCountry,
                        transaction_date as TransactionDate,
                        settlement_date as SettlementDate,
                        authorization_code as AuthorizationCode,
                        original_amount as OriginalAmount,
                        original_currency as OriginalCurrency,
                        exchange_rate as ExchangeRate,
                        fee_amount as FeeAmount,
                        is_international as IsInternational,
                        is_contactless as IsContactless,
                        is_online as IsOnline,
                        response_code as ResponseCode,
                        retrieval_reference as RetrievalReference
                    FROM card_transactions
                    WHERE transaction_date >= @DateFrom AND transaction_date <= @DateTo";

                if (!string.IsNullOrEmpty(cardToken))
                {
                    sql += " AND card_token = @CardToken";
                }

                sql += " ORDER BY transaction_date ASC";

                var parameters = new { DateFrom = dateFrom, DateTo = dateTo, CardToken = cardToken };
                var rows = await connection.QueryAsync<CardTransactionRow>(sql, parameters);

                foreach (var row in rows)
                {
                    transactions.Add(new CardTransaction
                    {
                        TransactionId = row.TransactionId,
                        ProcessorName = ProcessorName,
                        CardToken = row.CardToken ?? string.Empty,
                        AccountId = row.AccountId,
                        PanLastFour = row.PanLastFour,
                        TransactionType = row.TransactionType ?? "PURCHASE",
                        Amount = row.Amount,
                        Currency = row.Currency ?? "USD",
                        Status = row.Status ?? "UNKNOWN",
                        MerchantName = row.MerchantName,
                        MerchantCategory = row.MerchantCategory,
                        MerchantCategoryCode = row.MerchantCategoryCode,
                        MerchantCountry = row.MerchantCountry,
                        TransactionDate = row.TransactionDate,
                        SettlementDate = row.SettlementDate,
                        AuthorizationCode = row.AuthorizationCode,
                        OriginalAmount = row.OriginalAmount,
                        OriginalCurrency = row.OriginalCurrency,
                        ExchangeRate = row.ExchangeRate,
                        FeeAmount = row.FeeAmount,
                        IsInternational = row.IsInternational,
                        IsContactless = row.IsContactless,
                        IsOnline = row.IsOnline,
                        ResponseCode = row.ResponseCode,
                        RetrievalReference = row.RetrievalReference
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get card transactions from database");
            }

            return transactions;
        }

        private async Task<List<CardTransaction>> GetTransactionsFromApiAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? cardToken,
            CancellationToken ct)
        {
            var transactions = new List<CardTransaction>();

            try
            {
                var token = await AuthenticateAsync(ct);
                if (string.IsNullOrEmpty(token))
                {
                    _logger.LogWarning("Failed to authenticate with Card API");
                    return transactions;
                }

                _httpClient.DefaultRequestHeaders.Authorization =
                    new AuthenticationHeaderValue("Bearer", token);

                var url = $"transactions?from={dateFrom:yyyy-MM-ddTHH:mm:ssZ}&to={dateTo:yyyy-MM-ddTHH:mm:ssZ}";
                if (!string.IsNullOrEmpty(cardToken))
                {
                    url += $"&cardToken={cardToken}";
                }

                var response = await _httpClient.GetAsync(url, ct);
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var apiResponse = JsonSerializer.Deserialize<CardApiResponse>(content,
                        new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                    if (apiResponse?.Transactions != null)
                    {
                        foreach (var tx in apiResponse.Transactions)
                        {
                            transactions.Add(new CardTransaction
                            {
                                TransactionId = tx.TransactionId ?? string.Empty,
                                ProcessorName = ProcessorName,
                                CardToken = tx.CardToken ?? string.Empty,
                                AccountId = tx.AccountId,
                                PanLastFour = tx.PanLastFour,
                                TransactionType = tx.TransactionType ?? "PURCHASE",
                                Amount = tx.Amount ?? 0,
                                Currency = tx.Currency ?? "USD",
                                Status = tx.Status ?? "UNKNOWN",
                                MerchantName = tx.MerchantName,
                                MerchantCategory = tx.MerchantCategory,
                                MerchantCategoryCode = tx.MerchantCategoryCode,
                                MerchantCountry = tx.MerchantCountry,
                                TransactionDate = tx.TransactionDate ?? DateTime.UtcNow,
                                SettlementDate = tx.SettlementDate,
                                AuthorizationCode = tx.AuthorizationCode,
                                OriginalAmount = tx.OriginalAmount,
                                OriginalCurrency = tx.OriginalCurrency,
                                ExchangeRate = tx.ExchangeRate,
                                FeeAmount = tx.FeeAmount,
                                IsInternational = tx.IsInternational ?? false,
                                IsContactless = tx.IsContactless ?? false,
                                IsOnline = tx.IsOnline ?? false,
                                ResponseCode = tx.ResponseCode,
                                RetrievalReference = tx.RetrievalReference
                            });
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get card transactions from API");
            }

            return transactions;
        }

        public async Task<CardBalance> GetCardBalanceAsync(
            string cardToken,
            CancellationToken ct = default)
        {
            var balance = new CardBalance { CardToken = cardToken };

            if (!IsEnabled)
            {
                return balance;
            }

            try
            {
                if (!string.IsNullOrEmpty(_config.ConnectionString))
                {
                    await using var connection = KoreDb.CreateResolved(_config.ConnectionString);
                    await connection.OpenAsync(ct);

                    var sql = @"
                        SELECT 
                            available_balance as AvailableBalance,
                            current_balance as CurrentBalance,
                            pending_balance as PendingBalance,
                            credit_limit as CreditLimit,
                            currency as Currency
                        FROM card_balances
                        WHERE card_token = @CardToken";

                    var row = await connection.QueryFirstOrDefaultAsync<CardBalanceRow>(
                        sql, new { CardToken = cardToken });

                    if (row != null)
                    {
                        balance.AvailableBalance = row.AvailableBalance;
                        balance.CurrentBalance = row.CurrentBalance;
                        balance.PendingBalance = row.PendingBalance;
                        balance.CreditLimit = row.CreditLimit;
                        balance.Currency = row.Currency ?? "USD";
                    }
                }
                else if (!string.IsNullOrEmpty(_config.BaseUrl))
                {
                    var token = await AuthenticateAsync(ct);
                    if (!string.IsNullOrEmpty(token))
                    {
                        _httpClient.DefaultRequestHeaders.Authorization =
                            new AuthenticationHeaderValue("Bearer", token);

                        var response = await _httpClient.GetAsync($"cards/{cardToken}/balance", ct);
                        if (response.IsSuccessStatusCode)
                        {
                            var content = await response.Content.ReadAsStringAsync(ct);
                            var apiBalance = JsonSerializer.Deserialize<CardBalanceApiResponse>(content,
                                new JsonSerializerOptions { PropertyNameCaseInsensitive = true });

                            if (apiBalance != null)
                            {
                                balance.AvailableBalance = apiBalance.AvailableBalance ?? 0;
                                balance.CurrentBalance = apiBalance.CurrentBalance ?? 0;
                                balance.PendingBalance = apiBalance.PendingBalance;
                                balance.CreditLimit = apiBalance.CreditLimit;
                                balance.Currency = apiBalance.Currency ?? "USD";
                            }
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get card balance for {CardToken}", cardToken);
            }

            return balance;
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
                _logger.LogError(ex, "Failed to authenticate with Card API");
            }

            return null;
        }

        private TransactionUnified MapToTransactionUnified(CardTransaction ctx)
        {
            var isCredit = ctx.TransactionType?.ToUpper() == "REFUND" ||
                          ctx.TransactionType?.ToUpper() == "CREDIT";

            var transaction = new TransactionUnified
            {
                TransactionId = ctx.TransactionId,
                Amount = Math.Abs(ctx.Amount),
                Currency = ctx.Currency,
                Type = TransactionType.CardPayment,
                Direction = isCredit ? TransactionDirection.Inbound : TransactionDirection.Outbound,
                Status = MapStatus(ctx.Status),
                VisibilityState = MapVisibilityState(ctx.Status),
                CreatedAt = ctx.TransactionDate,
                ProcessedAt = ctx.TransactionDate,
                SettledAt = ctx.SettlementDate,
                ReceiverName = ctx.MerchantName,
                Narrative = $"{ctx.MerchantName} - {ctx.MerchantCountry}"
            };

            transaction.SourceSystems.Add(SourceName);

            transaction.SourceMetadata["card_token"] = ctx.CardToken;
            transaction.SourceMetadata["pan_last_four"] = ctx.PanLastFour ?? "";
            transaction.SourceMetadata["merchant_category_code"] = ctx.MerchantCategoryCode ?? "";
            transaction.SourceMetadata["authorization_code"] = ctx.AuthorizationCode ?? "";
            transaction.SourceMetadata["is_international"] = ctx.IsInternational.ToString();
            transaction.SourceMetadata["is_contactless"] = ctx.IsContactless.ToString();
            transaction.SourceMetadata["is_online"] = ctx.IsOnline.ToString();

            if (ctx.IsInternational && ctx.ExchangeRate.HasValue)
            {
                transaction.SourceMetadata["exchange_rate"] = ctx.ExchangeRate.Value.ToString();
                transaction.SourceMetadata["original_amount"] = ctx.OriginalAmount?.ToString() ?? "";
                transaction.SourceMetadata["original_currency"] = ctx.OriginalCurrency ?? "";
            }

            return transaction;
        }

        private TransactionStatus MapStatus(string? status) => status?.ToUpper() switch
        {
            "SETTLED" => TransactionStatus.Settled,
            "COMPLETED" => TransactionStatus.Completed,
            "PENDING" or "AUTHORIZED" => TransactionStatus.Pending,
            "DECLINED" or "FAILED" => TransactionStatus.Failed,
            "REVERSED" or "REFUNDED" => TransactionStatus.Reversed,
            "CANCELLED" or "VOIDED" => TransactionStatus.Cancelled,
            _ => TransactionStatus.Unknown
        };

        private VisibilityState MapVisibilityState(string? status) => status?.ToUpper() switch
        {
            "SETTLED" => VisibilityState.Spendable,
            "COMPLETED" => VisibilityState.Available,
            "PENDING" or "AUTHORIZED" => VisibilityState.Visible,
            _ => VisibilityState.NotVisible
        };

        private class CardTransactionRow
        {
            public string TransactionId { get; set; } = string.Empty;
            public string? CardToken { get; set; }
            public string? AccountId { get; set; }
            public string? PanLastFour { get; set; }
            public string? TransactionType { get; set; }
            public decimal Amount { get; set; }
            public string? Currency { get; set; }
            public string? Status { get; set; }
            public string? MerchantName { get; set; }
            public string? MerchantCategory { get; set; }
            public string? MerchantCategoryCode { get; set; }
            public string? MerchantCountry { get; set; }
            public DateTime TransactionDate { get; set; }
            public DateTime? SettlementDate { get; set; }
            public string? AuthorizationCode { get; set; }
            public decimal? OriginalAmount { get; set; }
            public string? OriginalCurrency { get; set; }
            public decimal? ExchangeRate { get; set; }
            public decimal? FeeAmount { get; set; }
            public bool IsInternational { get; set; }
            public bool IsContactless { get; set; }
            public bool IsOnline { get; set; }
            public string? ResponseCode { get; set; }
            public string? RetrievalReference { get; set; }
        }

        private class CardBalanceRow
        {
            public decimal AvailableBalance { get; set; }
            public decimal CurrentBalance { get; set; }
            public decimal? PendingBalance { get; set; }
            public decimal? CreditLimit { get; set; }
            public string? Currency { get; set; }
        }

        private class CardApiResponse
        {
            public List<CardApiTransaction>? Transactions { get; set; }
        }

        private class CardApiTransaction
        {
            public string? TransactionId { get; set; }
            public string? CardToken { get; set; }
            public string? AccountId { get; set; }
            public string? PanLastFour { get; set; }
            public string? TransactionType { get; set; }
            public decimal? Amount { get; set; }
            public string? Currency { get; set; }
            public string? Status { get; set; }
            public string? MerchantName { get; set; }
            public string? MerchantCategory { get; set; }
            public string? MerchantCategoryCode { get; set; }
            public string? MerchantCountry { get; set; }
            public DateTime? TransactionDate { get; set; }
            public DateTime? SettlementDate { get; set; }
            public string? AuthorizationCode { get; set; }
            public decimal? OriginalAmount { get; set; }
            public string? OriginalCurrency { get; set; }
            public decimal? ExchangeRate { get; set; }
            public decimal? FeeAmount { get; set; }
            public bool? IsInternational { get; set; }
            public bool? IsContactless { get; set; }
            public bool? IsOnline { get; set; }
            public string? ResponseCode { get; set; }
            public string? RetrievalReference { get; set; }
        }

        private class CardBalanceApiResponse
        {
            public decimal? AvailableBalance { get; set; }
            public decimal? CurrentBalance { get; set; }
            public decimal? PendingBalance { get; set; }
            public decimal? CreditLimit { get; set; }
            public string? Currency { get; set; }
        }

        private class OAuthTokenResponse
        {
            public string? AccessToken { get; set; }
            public string? TokenType { get; set; }
            public int? ExpiresIn { get; set; }
        }
    }

    public class CardSystemConfig
    {
        public bool Enabled { get; set; }
        public string? ProcessorName { get; set; }
        public string? ConnectionString { get; set; }
        public string? BaseUrl { get; set; }
        public string? AuthType { get; set; }
        public string? ApiKey { get; set; }
        public string? ClientId { get; set; }
        public string? ClientSecret { get; set; }
    }
}
