using System;
using System.Collections.Generic;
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
        public class CardProcessorAdapter : ICardProcessorSourceAdapter
        {
            private readonly ILogger<CardProcessorAdapter> _logger;
            private readonly CardProcessorSystemConfig _config;

            public string SourceName => $"Card_{_config.Name}";
            public string SourceType => "CardProcessor";
            public string ProcessorName => _config.Name;
            public bool IsEnabled => _config.Enabled;

            public CardProcessorAdapter(
                ILogger<CardProcessorAdapter> logger,
                CardProcessorSystemConfig config)
            {
                _logger = logger;
                _config = config;
            }

        public async Task<bool> TestConnectionAsync(CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.StatementDbConnection))
            {
                _logger.LogWarning("Card processor adapter {Processor} is disabled or connection string is empty", ProcessorName);
                return false;
            }

            try
            {
                await using var connection = KoreDb.CreateResolved(_config.StatementDbConnection);
                await connection.OpenAsync(ct);
                var result = await connection.ExecuteScalarAsync<int>("SELECT 1", ct);
                return result == 1;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to test connection to {Processor} database", ProcessorName);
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
                result.ErrorMessage = $"Card processor adapter {ProcessorName} is disabled";
                return result;
            }

            var startTime = DateTime.UtcNow;

            try
            {
                _logger.LogInformation(
                    "Ingesting transactions from {Processor}. DateFrom: {DateFrom}, DateTo: {DateTo}",
                    ProcessorName, dateFrom, dateTo);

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
                    "Successfully ingested {Count} transactions from {Processor} in {Duration}ms",
                    result.RecordsIngested, ProcessorName, result.Duration.TotalMilliseconds);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to ingest transactions from {Processor}", ProcessorName);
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

            if (!IsEnabled || string.IsNullOrEmpty(_config.StatementDbConnection))
            {
                return transactions;
            }

            try
            {
                await using var connection = KoreDb.CreateResolved(_config.StatementDbConnection);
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
                        merchant_name as MerchantName,
                        merchant_category_code as MerchantCategoryCode,
                        merchant_country as MerchantCountry,
                        authorization_code as AuthorizationCode,
                        status as Status,
                        transaction_date as TransactionDate,
                        settlement_date as SettlementDate,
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

                var rows = await connection.QueryAsync<CardTransactionRow>(
                    sql, new { DateFrom = dateFrom, DateTo = dateTo, CardToken = cardToken });

                foreach (var row in rows)
                {
                    transactions.Add(new CardTransaction
                    {
                        TransactionId = row.TransactionId,
                        CardToken = row.CardToken,
                        AccountId = row.AccountId,
                        PanLastFour = row.PanLastFour,
                        TransactionType = row.TransactionType ?? "PURCHASE",
                        Amount = row.Amount,
                        Currency = row.Currency ?? "USD",
                        MerchantName = row.MerchantName,
                        MerchantCategoryCode = row.MerchantCategoryCode,
                        MerchantCountry = row.MerchantCountry,
                        AuthorizationCode = row.AuthorizationCode,
                        Status = row.Status ?? "UNKNOWN",
                        TransactionDate = row.TransactionDate,
                        SettlementDate = row.SettlementDate,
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
                _logger.LogError(ex, "Failed to get card transactions from {Processor}", ProcessorName);
            }

            return transactions;
        }

        public async Task<CardBalance> GetCardBalanceAsync(
            string cardToken,
            CancellationToken ct = default)
        {
            var balance = new CardBalance { CardToken = cardToken };

            if (!IsEnabled || string.IsNullOrEmpty(_config.StatementDbConnection))
            {
                return balance;
            }

            try
            {
                await using var connection = KoreDb.CreateResolved(_config.StatementDbConnection);
                await connection.OpenAsync(ct);

                var sql = @"
                    SELECT 
                        available_balance as AvailableBalance,
                        current_balance as CurrentBalance,
                        credit_limit as CreditLimit,
                        pending_amount as PendingAmount,
                        currency as Currency
                    FROM card_balances
                    WHERE card_token = @CardToken";

                var row = await connection.QueryFirstOrDefaultAsync<CardBalanceRow>(
                    sql, new { CardToken = cardToken });

                if (row != null)
                {
                    balance.AvailableBalance = row.AvailableBalance;
                    balance.CurrentBalance = row.CurrentBalance;
                    balance.CreditLimit = row.CreditLimit;
                    balance.PendingAmount = row.PendingAmount;
                    balance.Currency = row.Currency ?? "USD";
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get card balance from {Processor} for {CardToken}", ProcessorName, cardToken);
            }

            return balance;
        }

        private TransactionUnified MapToTransactionUnified(CardTransaction ctx)
        {
            var isCredit = ctx.TransactionType?.ToUpper() == "REFUND" || 
                          ctx.TransactionType?.ToUpper() == "CREDIT" ||
                          ctx.TransactionType?.ToUpper() == "CASHBACK";

            var transaction = new TransactionUnified
            {
                TransactionId = ctx.TransactionId,
                Reference = ctx.RetrievalReference ?? ctx.AuthorizationCode,
                Amount = Math.Abs(ctx.Amount),
                Currency = ctx.Currency,
                OriginalAmount = ctx.OriginalAmount,
                OriginalCurrency = ctx.OriginalCurrency,
                ExchangeRate = ctx.ExchangeRate,
                Type = TransactionType.CardTransaction,
                Direction = isCredit ? TransactionDirection.Inbound : TransactionDirection.Outbound,
                Status = MapStatus(ctx.Status),
                VisibilityState = MapVisibilityState(ctx.Status),
                CreatedAt = ctx.TransactionDate,
                ProcessedAt = ctx.TransactionDate,
                SettledAt = ctx.SettlementDate,
                SenderAccountId = ctx.AccountId,
                ReceiverName = ctx.MerchantName
            };

            transaction.SourceSystems.Add(SourceName);

            transaction.SourceMetadata["card_token"] = ctx.CardToken ?? string.Empty;
            transaction.SourceMetadata["pan_last_four"] = ctx.PanLastFour ?? string.Empty;
            transaction.SourceMetadata["merchant_category_code"] = ctx.MerchantCategoryCode ?? string.Empty;
            transaction.SourceMetadata["merchant_country"] = ctx.MerchantCountry ?? string.Empty;
            transaction.SourceMetadata["is_international"] = ctx.IsInternational;
            transaction.SourceMetadata["is_contactless"] = ctx.IsContactless;
            transaction.SourceMetadata["is_online"] = ctx.IsOnline;
            transaction.SourceMetadata["processor"] = ProcessorName;

            return transaction;
        }

        private TransactionStatus MapStatus(string status) => status.ToUpper() switch
        {
            "APPROVED" => TransactionStatus.Completed,
            "SETTLED" => TransactionStatus.Settled,
            "PENDING" => TransactionStatus.Pending,
            "DECLINED" => TransactionStatus.Rejected,
            "REVERSED" => TransactionStatus.Reversed,
            "REFUNDED" => TransactionStatus.Reversed,
            _ => TransactionStatus.Unknown
        };

        private VisibilityState MapVisibilityState(string status) => status.ToUpper() switch
        {
            "SETTLED" => VisibilityState.Spendable,
            "APPROVED" => VisibilityState.Available,
            "PENDING" => VisibilityState.Visible,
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
            public string? MerchantName { get; set; }
            public string? MerchantCategoryCode { get; set; }
            public string? MerchantCountry { get; set; }
            public string? AuthorizationCode { get; set; }
            public string? Status { get; set; }
            public DateTime TransactionDate { get; set; }
            public DateTime? SettlementDate { get; set; }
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
            public decimal? CreditLimit { get; set; }
            public decimal PendingAmount { get; set; }
            public string? Currency { get; set; }
        }
    }
}
