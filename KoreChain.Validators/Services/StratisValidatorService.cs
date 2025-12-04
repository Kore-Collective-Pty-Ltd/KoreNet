using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IStratisValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateStratisTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class StratisValidatorService : BaseNonEVMValidatorService, IStratisValidatorService
    {
        public StratisValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Stratis")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateStratisTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealStratisTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealStratisTransaction(string toAddress, double amount, string currency)
        {
            var stratisRpcUrl = Environment.GetEnvironmentVariable("STRATIS_RPC_URL");
            var stratisPrivateKey = Environment.GetEnvironmentVariable("STRATIS_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(stratisRpcUrl) || string.IsNullOrEmpty(stratisPrivateKey))
            {
                // PRODUCTION: No simulation allowed - real blockchain integration required
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("StratisValidatorService", new
                    {
                        action = "CreateRealStratisTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Stratis credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Stratis transaction requires STRATIS_RPC_URL and STRATIS_PRIVATE_KEY. " +
                        "Configure proper blockchain credentials for production.");
                }
                
                await _auditTrail.LogAsync("StratisValidatorService", new
                {
                    action = "CreateSimulatedStratisTransaction",
                    toAddress, amount, currency, network = _blockchainName, simulationMode = true
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = true,
                    TransactionHash = $"SIM-stratis_{Guid.NewGuid():N}",
                    Amount = (decimal)amount,
                    Currency = currency,
                    BlockNumber = "pending",
                    NetworkName = "Stratis-SIMULATED"
                };
            }
            
            await _auditTrail.LogAsync("StratisValidatorService", new
            {
                action = "CreateRealStratisTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            throw new NotImplementedException(
                "Real Stratis transaction not yet implemented. " +
                "Configure Stratis SDK and implement STRAX transfer.");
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
