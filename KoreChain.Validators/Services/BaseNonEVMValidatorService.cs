using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public abstract class BaseNonEVMValidatorService
    {
        protected readonly IAuditTrail _auditTrail;
        protected readonly IConfiguration _configuration;
        protected readonly IEncryptionService _encryption;
        protected readonly string _blockchainName;

        protected BaseNonEVMValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption, string blockchainName)
        {
            _auditTrail = auditTrail;
            _configuration = configuration;
            _encryption = encryption;
            _blockchainName = blockchainName;
        }

        protected async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateSimulatedTransaction(string toAddress, double amount, string currency)
        {
            var ackEnvVar = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK");
            if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException(
                    $"Real {_blockchainName} blockchain integration required for production transactions. " +
                    "Configure blockchain node credentials or set KORENET_DEMO_ACK=yes for simulation mode.");
            }

            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var transactionData = $"SIMULATED-{toAddress}_{amount}_{currency}_{timestamp}";
            var hash = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(transactionData));
            var transactionHash = $"SIM-0x{Convert.ToHexString(hash).ToLower()}";

            await _auditTrail.LogAsync($"{_blockchainName}ValidatorService", new { 
                action = "CreateSimulatedTransaction", 
                toAddress, 
                amount, 
                currency, 
                transactionHash,
                simulationMode = true
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = true,
                TransactionHash = transactionHash,
                Amount = (decimal)amount,
                Currency = currency,
                NetworkName = $"{_blockchainName}-SIMULATED"
            };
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
