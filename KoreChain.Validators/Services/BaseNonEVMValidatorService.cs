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

// Protocol-agnostic: this base cannot know how to query an arbitrary chain, so a subclass
        // that does not override this gets a denial rather than an unverified pass.
        public virtual async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            await _auditTrail.LogAsync($"{_blockchainName}ValidatorService", new {
                action = "ValidateTransaction",
                txHash,
                validated = false,
                error = "No chain verification implemented for this network"
            });

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = false,
                TransactionHash = txHash,
                Error = $"{_blockchainName} has no chain verification implemented; cannot confirm inclusion.",
                NetworkName = _blockchainName
            };
        }

        // Protocol-agnostic: this base has no way to probe an arbitrary non-EVM node, so a
        // subclass that does not override this reports unknown-as-not-running rather than a
        // health state it never measured.
        public virtual async Task<bool> IsValidatorRunningAsync()
        {
            await _auditTrail.LogAsync($"{_blockchainName}ValidatorService", new {
                action = "HealthCheck",
                running = false,
                reason = "No chain reachability probe implemented for this network"
            });

            return false;
        }
    }
}
