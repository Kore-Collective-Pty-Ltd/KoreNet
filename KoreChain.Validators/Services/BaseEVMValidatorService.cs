using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public abstract class BaseEVMValidatorService
    {
        protected readonly IAuditTrail _auditTrail;
        protected readonly IConfiguration _configuration;
        protected readonly IEncryptionService _encryption;
        protected readonly string _blockchainName;
        protected readonly string _nodeUrl;
        protected readonly string _privateKey;

        protected BaseEVMValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption, string blockchainName, string nodeUrl, string privateKey = null)
        {
            _auditTrail = auditTrail;
            _configuration = configuration;
            _encryption = encryption;
            _blockchainName = blockchainName;
            _nodeUrl = nodeUrl;
            _privateKey = privateKey ?? string.Empty;
        }

        protected BaseEVMValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption, string nodeUrl, string privateKey)
            : this(auditTrail, configuration, encryption, "EVM", nodeUrl, privateKey)
        {
        }

        protected async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateSimulatedTransaction(string toAddress, double amount, string currency)
        {
            
            // This method should NEVER be called in production - fail hard with clear error
            await _auditTrail.LogAsync($"{_blockchainName}ValidatorService", new { 
                action = "CreateSimulatedTransaction_BLOCKED", 
                toAddress, 
                amount, 
                currency,
                error = "Simulation blocked in production mode",
                timestamp = DateTime.UtcNow
            });

            throw new InvalidOperationException(
                $"PRODUCTION ERROR: Simulated transactions are NOT allowed for {_blockchainName}. " +
                $"All blockchain transactions must be real operations with actual blockchain connectivity. " +
                $"Configure proper blockchain node credentials and implement real transaction broadcasting.");
        }

        protected async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateStandardEVMTransaction(string toAddress, double amount, string currency, string contractAddress)
        {
            // No broadcast path exists here: there is no signer, no nonce management and no
            // eth_sendRawTransaction call. Reporting Success would assert a transfer that never
            // happened, so this refuses instead.
            var nodeUrl = _nodeUrl ?? Environment.GetEnvironmentVariable($"{_blockchainName.ToUpper()}_NODE_URL");
            var privateKeyConfigured = !string.IsNullOrEmpty(
                _privateKey ?? Environment.GetEnvironmentVariable($"{_blockchainName.ToUpper()}_PRIVATE_KEY"));

            await _auditTrail.LogAsync($"{_blockchainName}ValidatorService", new
            {
                action = "CreateStandardEVMTransaction_REFUSED",
                toAddress,
                amount,
                currency,
                contractAddress,
                nodeUrlConfigured = !string.IsNullOrEmpty(nodeUrl),
                privateKeyConfigured,
                reason = "No broadcast implementation on this base; nothing was submitted to the chain"
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                Error = $"{_blockchainName} transfer was not submitted: this validator has no transaction broadcast implementation. "
                        + "Nothing was sent to the chain.",
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = _blockchainName
            };
        }

        public virtual async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            var nodeUrl = _nodeUrl ?? Environment.GetEnvironmentVariable($"{_blockchainName.ToUpper()}_NODE_URL");
            var receipt = await EvmTransactionVerifier.GetReceiptAsync(nodeUrl, txHash);

            await _auditTrail.LogAsync($"{_blockchainName}ValidatorService", new {
                action = "ValidateTransaction",
                txHash,
                validated = receipt.Confirmed,
                blockNumber = receipt.BlockNumber,
                error = receipt.Error
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = receipt.Confirmed,
                TransactionHash = txHash,
                BlockNumber = receipt.BlockNumber,
                GasUsed = receipt.GasUsed,
                Error = receipt.Error,
                NetworkName = _blockchainName
            };
        }

        public virtual async Task<bool> IsValidatorRunningAsync()
        {
            var nodeUrl = _nodeUrl ?? Environment.GetEnvironmentVariable($"{_blockchainName.ToUpper()}_NODE_URL");
            var reachable = await EvmTransactionVerifier.IsNodeReachableAsync(nodeUrl);

            await _auditTrail.LogAsync($"{_blockchainName}ValidatorService", new {
                action = "HealthCheck",
                nodeUrlConfigured = !string.IsNullOrEmpty(nodeUrl),
                reachable
            });

            return reachable;
        }
    }
}
