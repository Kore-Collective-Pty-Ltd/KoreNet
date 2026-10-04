using System;
using System.Collections.Generic;
using System.Data;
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

namespace OmniView.Ingestion.Adapters.CoreLedger
{
    public class KoreLedgerAdapter : ICoreLedgerSourceAdapter
    {
        private readonly ILogger<KoreLedgerAdapter> _logger;
        private readonly CoreLedgerConfig _config;

        public string SourceName => "KoreLedger";
        public string SourceType => "CoreLedger";
        public bool IsEnabled => _config.Enabled;

        public KoreLedgerAdapter(
            ILogger<KoreLedgerAdapter> logger,
            IOptions<OmniViewConfiguration> config)
        {
            _logger = logger;
            _config = config.Value.KoreNetSources.CoreLedger;
        }

        public async Task<bool> TestConnectionAsync(CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.ConnectionString))
            {
                _logger.LogWarning("KoreLedger adapter is disabled or connection string is empty");
                return false;
            }

            try
            {
                await using var connection = KoreDb.CreateResolved(_config.ConnectionString);
                await connection.OpenAsync(ct);
                var result = await connection.ExecuteScalarAsync<int>("SELECT 1", ct);
                return result == 1;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to test connection to KoreLedger database");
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
                result.ErrorMessage = "KoreLedger adapter is disabled";
                return result;
            }

            var startTime = DateTime.UtcNow;

            try
            {
                _logger.LogInformation(
                    "Ingesting transactions from KoreLedger. DateFrom: {DateFrom}, DateTo: {DateTo}",
                    dateFrom, dateTo);

                var entries = await GetLedgerEntriesAsync(dateFrom, dateTo, null, ct);

                foreach (var entry in entries)
                {
                    if (accountFilter != null && accountFilter.Count > 0 &&
                        !accountFilter.Contains(entry.AccountId))
                    {
                        continue;
                    }

                    var transaction = MapToTransactionUnified(entry);
                    result.Transactions.Add(transaction);
                }

                result.Success = true;
                result.RecordsIngested = result.Transactions.Count;
                result.Duration = DateTime.UtcNow - startTime;

                _logger.LogInformation(
                    "Successfully ingested {Count} transactions from KoreLedger in {Duration}ms",
                    result.RecordsIngested, result.Duration.TotalMilliseconds);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to ingest transactions from KoreLedger");
                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.Duration = DateTime.UtcNow - startTime;
            }

            return result;
        }

        public async Task<List<LedgerEntry>> GetLedgerEntriesAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? accountId = null,
            CancellationToken ct = default)
        {
            var entries = new List<LedgerEntry>();

            if (!IsEnabled || string.IsNullOrEmpty(_config.ConnectionString))
            {
                return entries;
            }

            try
            {
                await using var connection = KoreDb.CreateResolved(_config.ConnectionString);
                await connection.OpenAsync(ct);

                var sql = @"
                    SELECT 
                        entry_id as EntryId,
                        account_id as AccountId,
                        transaction_id as TransactionId,
                        amount as Amount,
                        currency as Currency,
                        entry_type as EntryType,
                        posted_at as PostedAt,
                        value_date as ValueDate,
                        narrative as Narrative,
                        reference as Reference,
                        metadata as MetadataJson
                    FROM ledger_entries
                    WHERE posted_at >= @DateFrom AND posted_at <= @DateTo";

                if (!string.IsNullOrEmpty(accountId))
                {
                    sql += " AND account_id = @AccountId";
                }

                sql += " ORDER BY posted_at ASC";

                var parameters = new { DateFrom = dateFrom, DateTo = dateTo, AccountId = accountId };
                var rows = await connection.QueryAsync<LedgerEntryRow>(sql, parameters);

                foreach (var row in rows)
                {
                    entries.Add(new LedgerEntry
                    {
                        EntryId = row.EntryId,
                        AccountId = row.AccountId,
                        TransactionId = row.TransactionId,
                        Amount = row.Amount,
                        Currency = row.Currency ?? "USD",
                        EntryType = row.EntryType ?? "UNKNOWN",
                        PostedAt = row.PostedAt,
                        ValueDate = row.ValueDate,
                        Narrative = row.Narrative,
                        Reference = row.Reference,
                        Metadata = ParseMetadata(row.MetadataJson)
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get ledger entries from KoreLedger");
            }

            return entries;
        }

        public async Task<decimal> GetAccountBalanceAsync(
            string accountId,
            DateTime asOf,
            CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.ConnectionString))
            {
                return 0m;
            }

            try
            {
                await using var connection = KoreDb.CreateResolved(_config.ConnectionString);
                await connection.OpenAsync(ct);

                var sql = @"
                    SELECT COALESCE(SUM(
                        CASE WHEN entry_type = 'CREDIT' THEN amount
                             WHEN entry_type = 'DEBIT' THEN -amount
                             ELSE 0 END
                    ), 0) as Balance
                    FROM ledger_entries
                    WHERE account_id = @AccountId AND posted_at <= @AsOf";

                var balance = await connection.ExecuteScalarAsync<decimal>(
                    sql, new { AccountId = accountId, AsOf = asOf });

                return balance;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get account balance from KoreLedger for {AccountId}", accountId);
                return 0m;
            }
        }

        private TransactionUnified MapToTransactionUnified(LedgerEntry entry)
        {
            var transaction = new TransactionUnified
            {
                TransactionId = entry.TransactionId ?? entry.EntryId,
                SenderAccountId = entry.EntryType == "DEBIT" ? entry.AccountId : null,
                ReceiverAccountId = entry.EntryType == "CREDIT" ? entry.AccountId : null,
                Amount = Math.Abs(entry.Amount),
                Currency = entry.Currency,
                Type = TransactionType.InternalTransfer,
                Direction = entry.EntryType == "CREDIT" ? TransactionDirection.Inbound : TransactionDirection.Outbound,
                Status = TransactionStatus.Completed,
                VisibilityState = VisibilityState.Visible,
                CreatedAt = entry.PostedAt,
                ProcessedAt = entry.PostedAt,
                CompletedAt = entry.PostedAt,
                VisibleAt = entry.PostedAt,
                Narrative = entry.Narrative,
                Reference = entry.Reference
            };

            transaction.SourceSystems.Add(SourceName);

            if (entry.Metadata.TryGetValue("kore_id", out var koreId))
            {
                transaction.KoreId = koreId?.ToString();
            }
            if (entry.Metadata.TryGetValue("vault_id", out var vaultId))
            {
                transaction.VaultId = vaultId?.ToString();
            }
            if (entry.Metadata.TryGetValue("uetr", out var uetr))
            {
                transaction.Uetr = uetr?.ToString();
            }

            return transaction;
        }

        private Dictionary<string, object> ParseMetadata(string? json)
        {
            if (string.IsNullOrEmpty(json))
            {
                return new Dictionary<string, object>(); // Production: empty dictionary return
            }

            try
            {
                return System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(json)
                    ?? new Dictionary<string, object>();
            }
            catch
            {
                return new Dictionary<string, object>(); // Production: empty dictionary return
            }
        }

        private class LedgerEntryRow
        {
            public string EntryId { get; set; } = string.Empty;
            public string AccountId { get; set; } = string.Empty;
            public string? TransactionId { get; set; }
            public decimal Amount { get; set; }
            public string? Currency { get; set; }
            public string? EntryType { get; set; }
            public DateTime PostedAt { get; set; }
            public DateTime? ValueDate { get; set; }
            public string? Narrative { get; set; }
            public string? Reference { get; set; }
            public string? MetadataJson { get; set; }
        }
    }
}
