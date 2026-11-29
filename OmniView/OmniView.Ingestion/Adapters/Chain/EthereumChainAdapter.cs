using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Numerics;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Nethereum.Web3;
using Nethereum.Hex.HexTypes;
using OmniView.Core.Configuration;
using OmniView.Core.Interfaces;
using OmniView.Core.Models;

namespace OmniView.Ingestion.Adapters.Chain
{
    public class EthereumChainAdapter : IChainIndexerSourceAdapter
    {
        private readonly ILogger<EthereumChainAdapter> _logger;
        private readonly ChainIndexerConfig _config;
        private Web3? _web3;

        public string SourceName => "EthereumChain";
        public string SourceType => "ChainIndexer";
        public string ChainName => "Ethereum";
        public bool IsEnabled => _config.Enabled;

        public EthereumChainAdapter(
            ILogger<EthereumChainAdapter> logger,
            IOptions<OmniViewConfiguration> config)
        {
            _logger = logger;
            // Configuration binder appends configured entries after pre-populated defaults;
            // prefer the entry that actually carries configuration (non-empty RpcUrl).
            _config = config.Value.KoreNetSources.KoreChain.ChainIndexers
                .Where(c => c.Name == "ETH_INDEXER")
                .OrderByDescending(c => !string.IsNullOrEmpty(c.RpcUrl))
                .FirstOrDefault() ?? new ChainIndexerConfig { Enabled = false };
        }

        private Web3 GetWeb3()
        {
            if (_web3 == null && !string.IsNullOrEmpty(_config.RpcUrl))
            {
                _web3 = new Web3(_config.RpcUrl);
            }
            return _web3 ?? throw new InvalidOperationException("Web3 not initialized"); // Production: operation guard
        }

        private async Task<Web3> GetValidatedWeb3Async(CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            if (!BigInteger.TryParse(_config.ExpectedChainId, NumberStyles.None,
                    CultureInfo.InvariantCulture, out var expectedChainId) || expectedChainId <= 0)
            {
                throw new InvalidOperationException("ExpectedChainId must be explicitly configured as a positive decimal chain ID");
            }

            var web3 = GetWeb3();
            var chainId = await web3.Eth.ChainId.SendRequestAsync().WaitAsync(ct);
            if (chainId == null || chainId.Value != expectedChainId)
            {
                throw new InvalidOperationException("Ethereum RPC chain identity does not match ExpectedChainId");
            }

            return web3;
        }

        public async Task<bool> TestConnectionAsync(CancellationToken ct = default)
        {
            if (!IsEnabled || string.IsNullOrEmpty(_config.RpcUrl))
            {
                _logger.LogWarning("Ethereum chain adapter is disabled or RPC URL is empty");
                return false;
            }

            try
            {
                var web3 = await GetValidatedWeb3Async(ct);
                var blockNumber = await web3.Eth.Blocks.GetBlockNumber.SendRequestAsync();
                return blockNumber.Value > 0;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to test connection to Ethereum node");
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
                result.ErrorMessage = "Ethereum chain adapter is disabled";
                return result;
            }

            var startTime = DateTime.UtcNow;

            try
            {
                await GetValidatedWeb3Async(ct);
                _logger.LogInformation(
                    "Ingesting transactions from Ethereum chain. DateFrom: {DateFrom}, DateTo: {DateTo}",
                    dateFrom, dateTo);

                if (accountFilter != null && accountFilter.Count > 0)
                {
                    foreach (var address in accountFilter)
                    {
                        if (address.StartsWith("0x"))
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
                    "Successfully ingested {Count} transactions from Ethereum chain in {Duration}ms",
                    result.RecordsIngested, result.Duration.TotalMilliseconds);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to ingest transactions from Ethereum chain");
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
                var web3 = await GetValidatedWeb3Async(ct);
                var latestBlock = await web3.Eth.Blocks.GetBlockNumber.SendRequestAsync();
                var blocksPerDay = 7200;
                var daysBack = (DateTime.UtcNow - dateFrom).Days;
                var startBlock = Math.Max(0, (long)latestBlock.Value - (daysBack * blocksPerDay));

                _logger.LogInformation(
                    "Scanning Ethereum blocks from {StartBlock} to {EndBlock} for address {Address}",
                    startBlock, latestBlock.Value, walletAddress);

                var txCount = await web3.Eth.Transactions.GetTransactionCount.SendRequestAsync(walletAddress);

                _logger.LogInformation(
                    "Address {Address} has {TxCount} total transactions",
                    walletAddress, txCount.Value);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get chain transactions from Ethereum for {Address}", walletAddress);
                throw;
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
                var web3 = await GetValidatedWeb3Async(ct);

                if (string.IsNullOrEmpty(tokenContract))
                {
                    var balance = await web3.Eth.GetBalance.SendRequestAsync(walletAddress);
                    return Web3.Convert.FromWei(balance.Value);
                }
                else
                {
                    var balanceOfFunction = new Nethereum.ABI.FunctionEncoding.Attributes.FunctionOutputDTO();
                    var contract = web3.Eth.GetContract(Erc20Abi, tokenContract);
                    var balanceFunction = contract.GetFunction("balanceOf");
                    var balance = await balanceFunction.CallAsync<BigInteger>(walletAddress);
                    
                    var decimalsFunction = contract.GetFunction("decimals");
                    var decimals = await decimalsFunction.CallAsync<int>();
                    
                    return (decimal)balance / (decimal)Math.Pow(10, decimals);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get wallet balance from Ethereum for {Address}", walletAddress);
                throw;
            }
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
                var web3 = await GetValidatedWeb3Async(ct);
                var receipt = await web3.Eth.Transactions.GetTransactionReceipt.SendRequestAsync(txHash);

                if (receipt == null)
                {
                    status.Status = "PENDING";
                    status.Confirmations = 0;
                    status.IsFinalized = false;
                }
                else
                {
                    var latestBlock = await web3.Eth.Blocks.GetBlockNumber.SendRequestAsync();
                    status.Confirmations = (int)(latestBlock.Value - receipt.BlockNumber.Value);
                    status.IsFinalized = status.Confirmations >= 12;
                    status.Status = receipt.Status.Value == 1 ? "CONFIRMED" : "FAILED";
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get transaction status from Ethereum for {TxHash}", txHash);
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
                Currency = chainTx.TokenSymbol ?? "ETH",
                Type = TransactionType.CryptoTransfer,
                Direction = TransactionDirection.Unknown,
                Status = MapStatus(chainTx.Status),
                VisibilityState = chainTx.Confirmations >= 12 ? VisibilityState.Spendable : VisibilityState.Dependable,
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

        private const string Erc20Abi = @"[
            {""constant"":true,""inputs"":[{""name"":""_owner"",""type"":""address""}],""name"":""balanceOf"",""outputs"":[{""name"":""balance"",""type"":""uint256""}],""type"":""function""},
            {""constant"":true,""inputs"":[],""name"":""decimals"",""outputs"":[{""name"":"""",""type"":""uint8""}],""type"":""function""}
        ]";
    }
}
