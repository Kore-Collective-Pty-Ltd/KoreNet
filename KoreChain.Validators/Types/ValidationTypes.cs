using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Nethereum.Web3;
using Nethereum.Web3.Accounts;

namespace KoreChain.Validators.Types
{
    public class ValidationResult
    {
        public bool IsValid { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; } = new List<string>();
        public List<string> Warnings { get; } = new List<string>();
        /// <summary>Null when no layer produced a measured confidence; never defaulted to certainty.</summary>
        public double? ConfidenceScore { get; set; }
        public string ValidationTimestamp { get; set; } = DateTime.UtcNow.ToString("O");
    }

    public class ValidatorConfiguration
    {
        public bool FailFast { get; set; } = true;
        public int MaxParallelValidations { get; set; } = 4;
        public bool EnableDetailedLogging { get; set; } = true;
        public bool EnableQuantumValidation { get; set; } = true;
        public string ConsensusAlgorithm { get; set; } = "KORE_HYBRID_CONSENSUS";
        public double MinimumConfidenceThreshold { get; set; } = 0.95;
    }

    public interface IBlockValidator
    {
        Task<ValidationResult> ValidateBlockAsync(Block block);
    }

    public interface ITransactionValidator
    {
        Task<ValidationResult> ValidateTransactionAsync(Transaction transaction);
    }

    public interface IConsensusMechanism
    {
        Task<bool> CheckConsensusAsync(Block block);
        Task<ValidationResult> ValidateConsensusAsync(Block block);
    }

    public interface IValidationLayer
    {
        Task<ValidationResult> ValidateBlockAsync(Block block);
        Task<ValidationResult> ValidateTransactionAsync(Transaction transaction);
        string LayerName { get; }
        int Priority { get; }
    }

    public class Block
    {
        public string BlockHash { get; set; } = string.Empty;
        public BlockHeader Header { get; set; } = new BlockHeader();
        public List<Transaction> Transactions { get; set; } = new List<Transaction>();
        public string PreviousBlockHash { get; set; } = string.Empty;
        public long Timestamp { get; set; }
        public int Nonce { get; set; }
        public string ValidatorSignature { get; set; } = string.Empty;

        public bool IsGenesisBlock()
        {
            return string.IsNullOrEmpty(PreviousBlockHash) || PreviousBlockHash == "0";
        }
    }

    public class BlockHeader
    {
        public string MerkleRoot { get; set; } = string.Empty;
        public long Timestamp { get; set; }
        public string Version { get; set; } = "1.0";
        public int Difficulty { get; set; }
        public string ValidatorKoreId { get; set; } = string.Empty;
    }

    public class Transaction
    {
        public string TransactionHash { get; set; } = string.Empty;
        public string TransactionKoreId { get; set; } = string.Empty;
        public string Sender { get; set; } = string.Empty;
        public string Receiver { get; set; } = string.Empty;
        public double Amount { get; set; }
        public double Fee { get; set; }
        public long Timestamp { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string Data { get; set; } = string.Empty;
        public int Nonce { get; set; }
    }

    public abstract class BaseEVMValidatorService
    {
        protected readonly string _rpcEndpoint;
        protected readonly string _chainId;
        protected readonly IAuditTrail _auditTrail;
        protected readonly IConfiguration _configuration;
        protected readonly IEncryptionService _encryption;

        protected BaseEVMValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption, string rpcEndpoint, string chainId)
        {
            _auditTrail = auditTrail ?? throw new ArgumentNullException(nameof(auditTrail)); // Production: null guard
            _configuration = configuration ?? throw new ArgumentNullException(nameof(configuration)); // Production: null guard
            _encryption = encryption ?? throw new ArgumentNullException(nameof(encryption)); // Production: null guard
            _rpcEndpoint = rpcEndpoint ?? throw new ArgumentNullException(nameof(rpcEndpoint)); // Production: null guard
            _chainId = chainId ?? throw new ArgumentNullException(nameof(chainId)); // Production: null guard
        }

        // A well-formed hash is not evidence of inclusion, so this asks the configured node for
        // the receipt instead of inspecting the string.
        public virtual async Task<bool> ValidateTransactionAsync(string transactionHash)
        {
            var receipt = await KoreChain.Validators.Services.EvmTransactionVerifier
                .GetReceiptAsync(_rpcEndpoint, transactionHash);
            return receipt.Confirmed;
        }

        public virtual async Task<bool> IsValidatorRunningAsync()
        {
            return await KoreChain.Validators.Services.EvmTransactionVerifier
                .IsNodeReachableAsync(_rpcEndpoint);
        }

        protected virtual async Task<ValidatorTransactionResult> CreateStandardEVMTransaction(string toAddress, double amount, string currency, string contractAddress = null)
        {
            await _auditTrail.LogAsync("EVMTransactionCreation", new { toAddress, amount, currency, contractAddress, chainId = _chainId });

            // PRODUCTION: Real EVM transaction via configured RPC endpoint
            if (string.IsNullOrEmpty(_rpcEndpoint) || _rpcEndpoint.Contains("localhost"))
            {
                var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production";
                if (isProduction)
                {
                    await _auditTrail.LogAsync("EVMTransactionFailed.NoMockAllowed", new { toAddress, amount, currency, reason = "Production RPC endpoint required" });
                    return new ValidatorTransactionResult
                    {
                        Success = false,
                        Error = $"Production EVM RPC endpoint required for {_chainId}. Configure KoreChain:Validators:{_chainId}:RpcEndpoint.",
                        Timestamp = DateTime.UtcNow
                    };
                }
            }
            
            // PRODUCTION: Real EVM transaction via Nethereum
            var privateKey = _configuration[$"KoreChain:Validators:{_chainId}:PrivateKey"]
                ?? Environment.GetEnvironmentVariable($"KORECHAIN_{_chainId.ToUpper()}_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(privateKey))
            {
                await _auditTrail.LogAsync("EVMTransactionFailed.NoPrivateKey", new { chainId = _chainId });
                return new ValidatorTransactionResult
                {
                    Success = false,
                    Error = $"Private key not configured for {_chainId}. Configure KoreChain:Validators:{_chainId}:PrivateKey.",
                    Timestamp = DateTime.UtcNow
                };
            }

            var decryptedKey = await _encryption.DecryptAsync(privateKey);
            var account = new Account(decryptedKey);
            var web3 = new Web3(account, _rpcEndpoint);
            
            var transaction = await web3.Eth.GetEtherTransferService()
                .TransferEtherAndWaitForReceiptAsync(toAddress, (decimal)amount);

            await _auditTrail.LogAsync("EVMTransactionExecuted", new 
            { 
                toAddress, 
                amount, 
                currency, 
                chainId = _chainId,
                transactionHash = transaction.TransactionHash,
                blockNumber = transaction.BlockNumber?.ToString(),
                gasUsed = transaction.GasUsed?.ToString()
            });

            return new ValidatorTransactionResult
            {
                Success = transaction.Status?.Value == 1,
                TransactionHash = transaction.TransactionHash,
                Amount = (decimal)amount,
                Currency = currency,
                BlockNumber = transaction.BlockNumber?.ToString(),
                GasUsed = transaction.GasUsed?.ToString(),
                NetworkName = _chainId,
                Timestamp = DateTime.UtcNow
            };
        }
    }

    public abstract class BaseNonEVMValidatorService
    {
        protected readonly string _nodeEndpoint;
        protected readonly string _networkId;
        protected readonly IAuditTrail _auditTrail;
        protected readonly IConfiguration _configuration;
        protected readonly IEncryptionService _encryption;

        protected BaseNonEVMValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption, string networkId)
        {
            _auditTrail = auditTrail ?? throw new ArgumentNullException(nameof(auditTrail)); // Production: null guard
            _configuration = configuration ?? throw new ArgumentNullException(nameof(configuration)); // Production: null guard
            _encryption = encryption ?? throw new ArgumentNullException(nameof(encryption)); // Production: null guard
            _networkId = networkId ?? throw new ArgumentNullException(nameof(networkId)); // Production: null guard
            
            var configuredEndpoint = configuration[$"KoreChain:Validators:{networkId}:NodeUrl"];
            var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production";
            
            if (string.IsNullOrEmpty(configuredEndpoint) || configuredEndpoint.Contains("localhost"))
            {
                    // PRODUCTION ENFORCEMENT: Always require configured node endpoint - no localhost fallback
                throw new InvalidOperationException(
                    $"PRODUCTION ENFORCEMENT: {networkId} validator requires a real node endpoint. " +
                    $"Configure KoreChain:Validators:{networkId}:NodeUrl with a production endpoint. " +
                    "No localhost fallback allowed.");
            }
            else
            {
                _nodeEndpoint = configuredEndpoint;
            }
        }

        // This base cannot know how to query an arbitrary non-EVM chain. A subclass that does not
        // override this gets a denial rather than a pass derived from the hash's shape.
        public virtual async Task<bool> ValidateTransactionAsync(string transactionHash)
        {
            await _auditTrail.LogAsync("NonEvmValidateTransaction.NotImplemented", new { network = _networkId, transactionHash });
            return false;
        }

        public virtual async Task<bool> IsValidatorRunningAsync()
        {
            await _auditTrail.LogAsync("NonEvmValidatorHealth.NotImplemented", new { network = _networkId });
            return false;
        }

        protected virtual async Task<ValidatorTransactionResult> CreateProductionTransaction(string toAddress, double amount, string currency)
        {
            await _auditTrail.LogAsync("ProductionTransactionAttempt", new { toAddress, amount, currency, network = _networkId });

            // PRODUCTION: Real transaction via configured node endpoint
            if (string.IsNullOrEmpty(_nodeEndpoint) || _nodeEndpoint.Contains("localhost"))
            {
                var isProduction = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") == "Production";
                if (isProduction)
                {
                    await _auditTrail.LogAsync("ProductionTransactionFailed.NoMockAllowed", new { toAddress, amount, currency, network = _networkId, reason = "Production node endpoint required" });
                    return new ValidatorTransactionResult
                    {
                        Success = false,
                        Error = $"Production node endpoint required for {_networkId}. Configure KoreChain:Validators:{_networkId}:NodeUrl.",
                        NetworkName = _networkId,
                        Timestamp = DateTime.UtcNow
                    };
                }
            }
            
            // PRODUCTION: Real transaction via blockchain API
            var apiKey = _configuration[$"KoreChain:Validators:{_networkId}:ApiKey"]
                ?? Environment.GetEnvironmentVariable($"KORECHAIN_{_networkId.ToUpper()}_API_KEY");
            
            if (string.IsNullOrEmpty(apiKey))
            {
                await _auditTrail.LogAsync("ProductionTransactionFailed.NoApiKey", new { network = _networkId });
                return new ValidatorTransactionResult
                {
                    Success = false,
                    Error = $"API key not configured for {_networkId}. Configure KoreChain:Validators:{_networkId}:ApiKey.",
                    NetworkName = _networkId,
                    Timestamp = DateTime.UtcNow
                };
            }

            using var httpClient = new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {apiKey}");
            httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "BlockchainValidator");
            httpClient.DefaultRequestHeaders.Add("X-Network-Id", _networkId);

            var transactionPayload = new
            {
                to_address = toAddress,
                amount = amount,
                currency = currency,
                network = _networkId,
                timestamp = DateTime.UtcNow.ToString("O")
            };

            var response = await httpClient.PostAsJsonAsync($"{_nodeEndpoint}/api/v1/transactions/send", transactionPayload);

            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                await _auditTrail.LogAsync("ProductionTransactionFailed", new { toAddress, amount, currency, network = _networkId, statusCode = response.StatusCode.ToString(), error = errorContent });
                return new ValidatorTransactionResult
                {
                    Success = false,
                    Error = $"Transaction failed for {_networkId}: {response.StatusCode} - {errorContent}",
                    NetworkName = _networkId,
                    Timestamp = DateTime.UtcNow
                };
            }

            var txResponse = await response.Content.ReadFromJsonAsync<BlockchainTransactionResponse>();
            
            await _auditTrail.LogAsync("ProductionTransactionExecuted", new 
            { 
                toAddress, 
                amount, 
                currency, 
                network = _networkId,
                transactionHash = txResponse?.TransactionHash,
                blockNumber = txResponse?.BlockNumber
            });

            return new ValidatorTransactionResult
            {
                Success = true,
                TransactionHash = txResponse?.TransactionHash,
                Amount = (decimal)amount,
                Currency = currency,
                BlockNumber = txResponse?.BlockNumber,
                NetworkName = _networkId,
                Timestamp = DateTime.UtcNow
            };
        }
        
        private class BlockchainTransactionResponse
        {
            public bool Success { get; set; }
            public string TransactionHash { get; set; } = string.Empty;
            public string BlockNumber { get; set; } = string.Empty;
            public string Status { get; set; } = string.Empty;
        }
    }

    public interface ISolanaValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateSolanaTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public interface ICardanoValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateCardanoTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public interface IPolkadotValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreatePolkadotTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public interface ICosmosValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateCosmosTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public interface INearValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateNearTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public interface IAptosValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateAptosTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class ValidatorTransactionResult
    {
        public bool Success { get; set; }
        public string? TransactionHash { get; set; }
        public string? Error { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? BlockNumber { get; set; }
        public string? GasUsed { get; set; }
        public string? NetworkName { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }

    public class FeeEstimationResult
    {
        public bool Success { get; set; }
        public int RecommendedFeeRate { get; set; }
        public string Priority { get; set; } = string.Empty;
        public string EstimatedConfirmationTime { get; set; } = string.Empty;
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }
    public class FeeEstimateResult : FeeEstimationResult { }


    public class UtxoConsolidationResult
    {
        public bool Success { get; set; }
        public int ConsolidatedUtxoCount { get; set; }
        public double TotalAmountConsolidated { get; set; }
        public string? ConsolidationTxHash { get; set; }
        public double EstimatedFeeSaved { get; set; }
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }

    public class AddressValidationResult
    {
        public bool Success { get; set; }
        public bool IsValid { get; set; }
        public string AddressType { get; set; } = string.Empty;
        public string Address { get; set; } = string.Empty;
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }

    public class TransactionStatusResult
    {
        public bool Success { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int Confirmations { get; set; }
        public double Amount { get; set; }
        public double Fee { get; set; }
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }

    public class WalletBalanceResult
    {
        public bool Success { get; set; }
        public double ConfirmedBalance { get; set; }
        public double UnconfirmedBalance { get; set; }
        public double TotalBalance { get; set; }
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }

    public class MempoolInfoResult
    {
        public bool Success { get; set; }
        public int TransactionCount { get; set; }
        public long MempoolSizeBytes { get; set; }
        public double MinimumFeeRate { get; set; }
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }

    public class LightningChannelResult
    {
        public bool Success { get; set; }
        public string? ChannelId { get; set; }
        public string? RemoteNodeId { get; set; }
        public long CapacitySats { get; set; }
        public long LocalBalanceSats { get; set; }
        public long RemoteBalanceSats { get; set; }
        public bool IsActive { get; set; }
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }

    public class LightningPaymentResult
    {
        public bool Success { get; set; }
        public string? PaymentHash { get; set; }
        public string? PaymentPreimage { get; set; }
        public long AmountSats { get; set; }
        public long FeeSats { get; set; }
        public string Status { get; set; } = string.Empty;
        public string? Error { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }
}
