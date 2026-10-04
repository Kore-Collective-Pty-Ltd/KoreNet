using System;
using System.Collections.Generic;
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

namespace OmniView.Ingestion.Adapters.Vault
{
    public class KoreVaultAdapter : IVaultSourceAdapter
    {
        private readonly ILogger<KoreVaultAdapter> _logger;
        private readonly KoreVaultConfig _config;

        public string SourceName => "KoreVault";
        public string SourceType => "Vault";
        public bool IsEnabled => _config.Enabled;

        public KoreVaultAdapter(
            ILogger<KoreVaultAdapter> logger,
            IOptions<OmniViewConfiguration> config)
        {
            _logger = logger;
            _config = config.Value.KoreNetSources.KoreVault;
        }

        public async Task<bool> TestConnectionAsync(CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.ConnectionString))
            {
                _logger.LogWarning("KoreVault adapter is disabled or connection string is empty");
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
                _logger.LogError(ex, "Failed to test connection to KoreVault database");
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
                result.ErrorMessage = "KoreVault adapter is disabled";
                return result;
            }

            var startTime = DateTime.UtcNow;

            try
            {
                _logger.LogInformation(
                    "Ingesting transactions from KoreVault. DateFrom: {DateFrom}, DateTo: {DateTo}",
                    dateFrom, dateTo);

                var vaultTransactions = await GetVaultTransactionsAsync(dateFrom, dateTo, null, ct);

                foreach (var vt in vaultTransactions)
                {
                    if (accountFilter != null && accountFilter.Count > 0 &&
                        !accountFilter.Contains(vt.VaultId) &&
                        !accountFilter.Contains(vt.KoreId ?? ""))
                    {
                        continue;
                    }

                    var transaction = MapToTransactionUnified(vt);
                    result.Transactions.Add(transaction);
                }

                result.Success = true;
                result.RecordsIngested = result.Transactions.Count;
                result.Duration = DateTime.UtcNow - startTime;

                _logger.LogInformation(
                    "Successfully ingested {Count} transactions from KoreVault in {Duration}ms",
                    result.RecordsIngested, result.Duration.TotalMilliseconds);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to ingest transactions from KoreVault");
                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.Duration = DateTime.UtcNow - startTime;
            }

            return result;
        }

        public async Task<List<VaultTransaction>> GetVaultTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? vaultId = null,
            CancellationToken ct = default)
        {
            var transactions = new List<VaultTransaction>();

            if (!IsEnabled || string.IsNullOrEmpty(_config.ConnectionString))
            {
                return transactions;
            }

            try
            {
                await using var connection = KoreDb.CreateResolved(_config.ConnectionString);
                await connection.OpenAsync(ct);

                var sql = @"
                    SELECT 
                        transaction_id as TransactionId,
                        vault_id as VaultId,
                        kore_id as KoreId,
                        transaction_type as TransactionType,
                        amount as Amount,
                        currency as Currency,
                        status as Status,
                        created_at as CreatedAt,
                        completed_at as CompletedAt,
                        counterparty_vault_id as CounterpartyVaultId,
                        counterparty_wallet as CounterpartyWallet,
                        blockchain_tx_hash as BlockchainTxHash,
                        metadata as MetadataJson
                    FROM vault_transactions
                    WHERE created_at >= @DateFrom AND created_at <= @DateTo";

                if (!string.IsNullOrEmpty(vaultId))
                {
                    sql += " AND vault_id = @VaultId";
                }

                sql += " ORDER BY created_at ASC";

                var parameters = new { DateFrom = dateFrom, DateTo = dateTo, VaultId = vaultId };
                var rows = await connection.QueryAsync<VaultTransactionRow>(sql, parameters);

                foreach (var row in rows)
                {
                    transactions.Add(new VaultTransaction
                    {
                        TransactionId = row.TransactionId,
                        VaultId = row.VaultId,
                        KoreId = row.KoreId,
                        TransactionType = row.TransactionType ?? "UNKNOWN",
                        Amount = row.Amount,
                        Currency = row.Currency ?? "USD",
                        Status = row.Status ?? "UNKNOWN",
                        CreatedAt = row.CreatedAt,
                        CompletedAt = row.CompletedAt,
                        CounterpartyVaultId = row.CounterpartyVaultId,
                        CounterpartyWallet = row.CounterpartyWallet,
                        BlockchainTxHash = row.BlockchainTxHash,
                        Metadata = ParseMetadata(row.MetadataJson)
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get vault transactions from KoreVault");
            }

            return transactions;
        }

        public async Task<VaultBalance> GetVaultBalanceAsync(
            string vaultId,
            CancellationToken ct = default)
        {
            var balance = new VaultBalance { VaultId = vaultId };

            if (!IsEnabled || string.IsNullOrEmpty(_config.ConnectionString))
            {
                return balance;
            }

            try
            {
                await using var connection = KoreDb.CreateResolved(_config.ConnectionString);
                await connection.OpenAsync(ct);

                var sql = @"
                    SELECT 
                        total_balance as TotalBalance,
                        available_balance as AvailableBalance,
                        pending_balance as PendingBalance,
                        on_hold_balance as OnHoldBalance,
                        currency as Currency
                    FROM vault_balances
                    WHERE vault_id = @VaultId";

                var row = await connection.QueryFirstOrDefaultAsync<VaultBalanceRow>(
                    sql, new { VaultId = vaultId });

                if (row != null)
                {
                    balance.TotalBalance = row.TotalBalance;
                    balance.AvailableBalance = row.AvailableBalance;
                    balance.PendingBalance = row.PendingBalance;
                    balance.OnHoldBalance = row.OnHoldBalance;
                    balance.Currency = row.Currency ?? "USD";
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get vault balance from KoreVault for {VaultId}", vaultId);
            }

            return balance;
        }

        public async Task<List<VaultPairing>> GetVaultPairingsAsync(
            string vaultId,
            CancellationToken ct = default)
        {
            var pairings = new List<VaultPairing>();

            if (!IsEnabled || string.IsNullOrEmpty(_config.ConnectionString))
            {
                return pairings;
            }

            try
            {
                await using var connection = KoreDb.CreateResolved(_config.ConnectionString);
                await connection.OpenAsync(ct);

                var sql = @"
                    SELECT 
                        pairing_id as PairingId,
                        vault_id as VaultId,
                        paired_entity_type as PairedEntityType,
                        paired_entity_id as PairedEntityId,
                        status as Status,
                        paired_at as PairedAt
                    FROM vault_pairings
                    WHERE vault_id = @VaultId AND status = 'ACTIVE'";

                var rows = await connection.QueryAsync<VaultPairing>(sql, new { VaultId = vaultId });
                pairings.AddRange(rows);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get vault pairings from KoreVault for {VaultId}", vaultId);
            }

            return pairings;
        }

        private TransactionUnified MapToTransactionUnified(VaultTransaction vt)
        {
            var transaction = new TransactionUnified
            {
                TransactionId = vt.TransactionId,
                VaultId = vt.VaultId,
                KoreId = vt.KoreId,
                Amount = vt.Amount,
                Currency = vt.Currency,
                Type = MapTransactionType(vt.TransactionType),
                Direction = MapDirection(vt.TransactionType),
                Status = MapStatus(vt.Status),
                VisibilityState = MapVisibilityState(vt.Status),
                CreatedAt = vt.CreatedAt,
                ProcessedAt = vt.CreatedAt,
                CompletedAt = vt.CompletedAt,
                BlockchainTxHash = vt.BlockchainTxHash,
                ReceiverVaultId = vt.CounterpartyVaultId,
                ReceiverWalletAddress = vt.CounterpartyWallet
            };

            transaction.SourceSystems.Add(SourceName);

            if (vt.Metadata.TryGetValue("uetr", out var uetr))
            {
                transaction.Uetr = uetr?.ToString();
            }
            if (vt.Metadata.TryGetValue("escrow_address", out var escrow))
            {
                transaction.EscrowAddress = escrow?.ToString();
            }

            return transaction;
        }

        private TransactionType MapTransactionType(string type) => type.ToUpper() switch
        {
            "DEPOSIT" => TransactionType.VaultTransfer,
            "WITHDRAWAL" => TransactionType.VaultTransfer,
            "TRANSFER" => TransactionType.VaultTransfer,
            "CRYPTO_TRANSFER" => TransactionType.CryptoTransfer,
            "ESCROW_DEPOSIT" => TransactionType.EscrowDeposit,
            "ESCROW_RELEASE" => TransactionType.EscrowRelease,
            "FLASH_LOAN" => TransactionType.FlashLoan,
            "LIQUIDITY_BRIDGE" => TransactionType.LiquidityBridge,
            _ => TransactionType.VaultTransfer
        };

        private TransactionDirection MapDirection(string type) => type.ToUpper() switch
        {
            "DEPOSIT" => TransactionDirection.Inbound,
            "WITHDRAWAL" => TransactionDirection.Outbound,
            "TRANSFER" => TransactionDirection.Internal,
            _ => TransactionDirection.Unknown
        };

        private TransactionStatus MapStatus(string status) => status.ToUpper() switch
        {
            "PENDING" => TransactionStatus.Pending,
            "PROCESSING" => TransactionStatus.Processing,
            "COMPLETED" => TransactionStatus.Completed,
            "SETTLED" => TransactionStatus.Settled,
            "FAILED" => TransactionStatus.Failed,
            "CANCELLED" => TransactionStatus.Cancelled,
            "ON_HOLD" => TransactionStatus.OnHold,
            _ => TransactionStatus.Unknown
        };

        private VisibilityState MapVisibilityState(string status) => status.ToUpper() switch
        {
            "COMPLETED" => VisibilityState.Available,
            "SETTLED" => VisibilityState.Spendable,
            "PENDING" => VisibilityState.Visible,
            "PROCESSING" => VisibilityState.Dependable,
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
                return System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(json)
                    ?? new Dictionary<string, object>();
            }
            catch
            {
                return new Dictionary<string, object>(); // Production: empty dictionary return
            }
        }

        private class VaultTransactionRow
        {
            public string TransactionId { get; set; } = string.Empty;
            public string VaultId { get; set; } = string.Empty;
            public string? KoreId { get; set; }
            public string? TransactionType { get; set; }
            public decimal Amount { get; set; }
            public string? Currency { get; set; }
            public string? Status { get; set; }
            public DateTime CreatedAt { get; set; }
            public DateTime? CompletedAt { get; set; }
            public string? CounterpartyVaultId { get; set; }
            public string? CounterpartyWallet { get; set; }
            public string? BlockchainTxHash { get; set; }
            public string? MetadataJson { get; set; }
        }

        private class VaultBalanceRow
        {
            public decimal TotalBalance { get; set; }
            public decimal AvailableBalance { get; set; }
            public decimal PendingBalance { get; set; }
            public decimal OnHoldBalance { get; set; }
            public string? Currency { get; set; }
        }
    }
}
