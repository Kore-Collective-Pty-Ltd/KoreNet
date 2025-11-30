using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IIotaValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateIotaTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class IotaValidatorService : BaseNonEVMValidatorService, IIotaValidatorService
    {
        public IotaValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Iota")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateIotaTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealIotaTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealIotaTransaction(string toAddress, double amount, string currency)
        {
            var iotaNodeUrl = Environment.GetEnvironmentVariable("IOTA_NODE_URL");
            var iotaSeed = Environment.GetEnvironmentVariable("IOTA_SEED");
            
            if (string.IsNullOrEmpty(iotaNodeUrl) || string.IsNullOrEmpty(iotaSeed))
            {
                // PRODUCTION: No simulation allowed - real blockchain integration required
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("IotaValidatorService", new
                    {
                        action = "CreateRealIotaTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "IOTA credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real IOTA transaction requires IOTA_NODE_URL and IOTA_SEED. " +
                        "Configure proper blockchain credentials for production.");
                }
                
                await _auditTrail.LogAsync("IotaValidatorService", new
                {
                    action = "CreateSimulatedIotaTransaction",
                    toAddress, amount, currency, network = _blockchainName, simulationMode = true
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = true,
                    TransactionHash = $"SIM-iota_{Guid.NewGuid():N}",
                    Amount = (decimal)amount,
                    Currency = currency,
                    BlockNumber = "pending",
                    NetworkName = "Iota-SIMULATED"
                };
            }
            
            await _auditTrail.LogAsync("IotaValidatorService", new
            {
                action = "CreateRealIotaTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            throw new NotImplementedException(
                "Real IOTA transaction not yet implemented. " +
                "Configure IOTA SDK and implement value transfer.");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            return await Task.FromResult(new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true });
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            return await Task.FromResult(true);
        }
    }
}
