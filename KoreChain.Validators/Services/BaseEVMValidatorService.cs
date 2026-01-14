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
            // PRODUCTION: Simulation is NOT allowed - all transactions must be real blockchain operations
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
            // PRODUCTION: Validate configuration before attempting transaction
            var nodeUrl = _nodeUrl ?? Environment.GetEnvironmentVariable($"{_blockchainName.ToUpper()}_NODE_URL");
            var privateKey = _privateKey ?? Environment.GetEnvironmentVariable($"{_blockchainName.ToUpper()}_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(nodeUrl) || string.IsNullOrEmpty(privateKey))
            {
                await _auditTrail.LogAsync($"{_blockchainName}ValidatorConfigError", new
                {
                    toAddress,
                    amount,
                    currency,
                    contractAddress,
                    nodeUrlConfigured = !string.IsNullOrEmpty(nodeUrl),
                    privateKeyConfigured = !string.IsNullOrEmpty(privateKey),
                    note = "PRODUCTION: Missing required configuration for real blockchain transfer"
                });
                
                throw new InvalidOperationException(
                    $"{_blockchainName} transfer requires node URL and private key configuration. " +
                    $"No simulated/fake transaction hashes allowed in production. " +
                    $"Configure KoreChain:Validators:{_blockchainName}:NodeUrl and KoreChain:Validators:{_blockchainName}:PrivateKey.");
            }
            
            await _auditTrail.LogAsync($"{_blockchainName}ValidatorTransactionAttempt", new
            {
                toAddress,
                amount,
                currency,
                contractAddress,
                note = $"PRODUCTION: Attempting real {_blockchainName} transfer via RPC"
            });
            
            // PRODUCTION: Must use real Web3/Nethereum integration for EVM transfer
            throw new InvalidOperationException(
                $"{_blockchainName} transfer execution requires real Nethereum/Web3 integration. " +
                $"No simulated/fake transaction hashes allowed in production. " +
                $"ToAddress: {toAddress}, Amount: {amount}, Contract: {contractAddress}");
        }

        public virtual async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            await _auditTrail.LogAsync($"{_blockchainName}ValidatorService", new { 
                action = "ValidateTransaction", 
                txHash 
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = true,
                TransactionHash = txHash,
                NetworkName = _blockchainName
            };
        }

        public virtual async Task<bool> IsValidatorRunningAsync()
        {
            await _auditTrail.LogAsync($"{_blockchainName}ValidatorService", new { 
                action = "HealthCheck" 
            });

            return true;
        }
    }
}
