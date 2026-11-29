using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;

namespace OmniView.Ingestion.Adapters.Chain
{
    public class BitcoinChainAdapter : IChainIndexerSourceAdapter
    {
        private readonly ILogger<BitcoinChainAdapter> _logger;
        private readonly ChainIndexerConfig _config;
        private readonly HttpClient _httpClient;

        public string SourceName => "BitcoinChain";
        public string SourceType => "ChainIndexer";
        public string ChainName => "Bitcoin";
        public bool IsEnabled => _config.Enabled;

        public BitcoinChainAdapter(
            ILogger<BitcoinChainAdapter> logger,
            IOptions<OmniViewConfiguration> config,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            // Configuration binder appends configured entries after pre-populated defaults;
            // prefer the entry that actually carries configuration (non-empty RpcUrl).
            _config = config.Value.KoreNetSources.KoreChain.ChainIndexers
                .Where(c => c.Name == "BTC_INDEXER")
                .OrderByDescending(c => !string.IsNullOrEmpty(c.RpcUrl))
                .FirstOrDefault() ?? new ChainIndexerConfig { Enabled = false };
            _httpClient = httpClientFactory.CreateClient("BitcoinChain");
        }

        public async Task<bool> TestConnectionAsync(CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.RpcUrl))
            {
                _logger.LogWarning("Bitcoin chain adapter is disabled or RPC URL is empty");
                return false;
            }

            try
            {
                var request = new HttpRequestMessage(HttpMethod.Post, _config.RpcUrl);
                request.Content = new StringContent(
                    JsonSerializer.Serialize(new { jsonrpc = "1.0", id = "test", method = "getblockchaininfo", @params = Array.Empty<object>() }),
                    System.Text.Encoding.UTF8,
                    "application/json");

                if (!string.IsNullOrEmpty(_config.ApiKey))
                {
                    request.Headers.Add("Authorization", $"Bearer {_config.ApiKey}");
                }

                var response = await _httpClient.SendAsync(request, ct);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to test connection to Bitcoin node");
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
                result.ErrorMessage = "Bitcoin chain adapter is disabled";
                return result;
            }

            var startTime = DateTime.UtcNow;

            try
            {
                _logger.LogInformation(
                    "Ingesting transactions from Bitcoin chain. DateFrom: {DateFrom}, DateTo: {DateTo}",
                    dateFrom, dateTo);

                if (accountFilter != null && accountFilter.Count > 0)
                {
                    foreach (var address in accountFilter)
                    {
                        if (IsBitcoinAddress(address))
                        {
                            var chainTxs = await GetChainTransactionsAsync(dateFrom, dateTo, address, ct);
                            foreach (var chainTx in chainTxs)
                            {
                                var transaction = MapToTransactionUnified(chainTx);
                                result.Transactions.Add(transaction);
                            }
                        }
                    }
                }

                result.Success = true;
                result.RecordsIngested = result.Transactions.Count;
                result.Duration = DateTime.UtcNow - startTime;

                _logger.LogInformation(
                    "Successfully ingested {Count} transactions from Bitcoin chain in {Duration}ms",
                    result.RecordsIngested, result.Duration.TotalMilliseconds);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to ingest transactions from Bitcoin chain");
                result.Success = false;
                result.ErrorMessage = ex.Message;
                result.Duration = DateTime.UtcNow - startTime;
            }

            return result;
        }

        public async Task<List<ChainTransaction>> GetChainTransactionsAsync(
            DateTime dateFrom,
            DateTime dateTo,
            string? walletAddress = null,
            CancellationToken ct = default)
        {
            var transactions = new List<ChainTransaction>();

            if (!IsEnabled || string.IsNullOrEmpty(_config.RpcUrl) || string.IsNullOrEmpty(walletAddress))
            {
                return transactions;
            }

            try
            {
                _logger.LogInformation(
                    "Fetching Bitcoin transactions for address {Address} from {DateFrom} to {DateTo}",
                    walletAddress, dateFrom, dateTo);

                var apiUrl = $"{_config.RpcUrl}/address/{walletAddress}/txs";
                var request = new HttpRequestMessage(HttpMethod.Get, apiUrl);

                if (!string.IsNullOrEmpty(_config.ApiKey))
                {
                    request.Headers.Add("Authorization", $"Bearer {_config.ApiKey}");
                }

                var response = await _httpClient.SendAsync(request, ct);
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var txList = JsonSerializer.Deserialize<List<BitcoinTxResponse>>(content);

                    if (txList != null)
                    {
                        foreach (var tx in txList)
                        {
                            var timestamp = DateTimeOffset.FromUnixTimeSeconds(tx.status?.block_time ?? 0).UtcDateTime;
                            if (timestamp >= dateFrom && timestamp <= dateTo)
                            {
                                transactions.Add(new ChainTransaction
                                {
                                    TxHash = tx.txid ?? string.Empty,
                                    BlockNumber = tx.status?.block_height ?? 0,
                                    Timestamp = timestamp,
                                    FromAddress = walletAddress,
                                    ToAddress = GetOutputAddress(tx, walletAddress),
                                    Amount = CalculateAmount(tx, walletAddress),
                                    TokenSymbol = "BTC",
                                    Status = tx.status?.confirmed == true ? "CONFIRMED" : "PENDING",
                                    Confirmations = tx.status?.confirmed == true ? 6 : 0
                                });
                            }
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get chain transactions from Bitcoin for {Address}", walletAddress);
            }

            return transactions;
        }

        public async Task<decimal> GetWalletBalanceAsync(
            string walletAddress,
            string? tokenContract = null,
            CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.RpcUrl))
            {
                return 0m;
            }

            try
            {
                var apiUrl = $"{_config.RpcUrl}/address/{walletAddress}";
                var request = new HttpRequestMessage(HttpMethod.Get, apiUrl);

                if (!string.IsNullOrEmpty(_config.ApiKey))
                {
                    request.Headers.Add("Authorization", $"Bearer {_config.ApiKey}");
                }

                var response = await _httpClient.SendAsync(request, ct);
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var addressInfo = JsonSerializer.Deserialize<BitcoinAddressResponse>(content);

                    if (addressInfo != null)
                    {
                        var satoshis = addressInfo.chain_stats?.funded_txo_sum - addressInfo.chain_stats?.spent_txo_sum ?? 0;
                        return satoshis / 100_000_000m;
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get wallet balance from Bitcoin for {Address}", walletAddress);
            }

            return 0m;
        }

        public async Task<ChainTransactionStatus> GetTransactionStatusAsync(
            string txHash,
            CancellationToken ct = default)
        {
            var status = new ChainTransactionStatus { TxHash = txHash };

            if (!IsEnabled || string.IsNullOrEmpty(_config.RpcUrl))
            {
                status.Status = "UNKNOWN";
                return status;
            }

            try
            {
                var apiUrl = $"{_config.RpcUrl}/tx/{txHash}";
                var request = new HttpRequestMessage(HttpMethod.Get, apiUrl);

                if (!string.IsNullOrEmpty(_config.ApiKey))
                {
                    request.Headers.Add("Authorization", $"Bearer {_config.ApiKey}");
                }

                var response = await _httpClient.SendAsync(request, ct);
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var tx = JsonSerializer.Deserialize<BitcoinTxResponse>(content);

                    if (tx != null)
                    {
                        status.Status = tx.status?.confirmed == true ? "CONFIRMED" : "PENDING";
                        status.Confirmations = tx.status?.confirmed == true ? 6 : 0;
                        status.IsFinalized = tx.status?.confirmed == true;
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get transaction status from Bitcoin for {TxHash}", txHash);
                status.Status = "ERROR";
                status.ErrorMessage = ex.Message;
            }

            return status;
        }

        private TransactionUnified MapToTransactionUnified(ChainTransaction chainTx)
        {
            var transaction = new TransactionUnified
            {
                TransactionId = chainTx.TxHash,
                BlockchainNetwork = ChainName,
                BlockchainTxHash = chainTx.TxHash,
                BlockNumber = chainTx.BlockNumber,
                Confirmations = chainTx.Confirmations,
                SenderWalletAddress = chainTx.FromAddress,
                ReceiverWalletAddress = chainTx.ToAddress,
                Amount = chainTx.Amount,
                Currency = "BTC",
                Type = TransactionType.CryptoTransfer,
                Direction = TransactionDirection.Unknown,
                Status = MapStatus(chainTx.Status),
                VisibilityState = chainTx.Confirmations >= 6 ? VisibilityState.Spendable : VisibilityState.Dependable,
                CreatedAt = chainTx.Timestamp,
                ProcessedAt = chainTx.Timestamp
            };

            transaction.SourceSystems.Add(SourceName);
            return transaction;
        }

        private TransactionStatus MapStatus(string status) => status.ToUpper() switch
        {
            "CONFIRMED" => TransactionStatus.Completed,
            "PENDING" => TransactionStatus.Pending,
            "FAILED" => TransactionStatus.Failed,
            _ => TransactionStatus.Unknown
        };

        private bool IsBitcoinAddress(string address)
        {
            return address.StartsWith("1") || address.StartsWith("3") || 
                   address.StartsWith("bc1") || address.StartsWith("tb1");
        }

        private string GetOutputAddress(BitcoinTxResponse tx, string inputAddress)
        {
            if (tx.vout != null)
            {
                foreach (var output in tx.vout)
                {
                    if (output.scriptpubkey_address != inputAddress)
                    {
                        return output.scriptpubkey_address ?? string.Empty;
                    }
                }
            }
            return string.Empty; // Production: empty string return
        }

        private decimal CalculateAmount(BitcoinTxResponse tx, string address)
        {
            decimal amount = 0;
            if (tx.vout != null)
            {
                foreach (var output in tx.vout)
                {
                    if (output.scriptpubkey_address == address)
                    {
                        amount += output.value / 100_000_000m;
                    }
                }
            }
            return amount;
        }

        private class BitcoinTxResponse
        {
            public string? txid { get; set; }
            public BitcoinTxStatus? status { get; set; }
            public List<BitcoinVout>? vout { get; set; }
        }

        private class BitcoinTxStatus
        {
            public bool confirmed { get; set; }
            public long block_height { get; set; }
            public long block_time { get; set; }
        }

        private class BitcoinVout
        {
            public string? scriptpubkey_address { get; set; }
            public long value { get; set; }
        }

        private class BitcoinAddressResponse
        {
            public BitcoinChainStats? chain_stats { get; set; }
        }

        private class BitcoinChainStats
        {
            public long funded_txo_sum { get; set; }
            public long spent_txo_sum { get; set; }
        }
    }
}
