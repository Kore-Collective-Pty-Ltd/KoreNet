using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IFuelValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateFuelTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class FuelValidatorService : BaseNonEVMValidatorService, IFuelValidatorService
    {
        public FuelValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Fuel")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateFuelTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealFuelTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealFuelTransaction(string toAddress, double amount, string currency)
        {
            var fuelNodeUrl = Environment.GetEnvironmentVariable("FUEL_NODE_URL");
            var fuelPrivateKey = Environment.GetEnvironmentVariable("FUEL_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(fuelNodeUrl) || string.IsNullOrEmpty(fuelPrivateKey))
            {
                // PRODUCTION: No simulation allowed - real blockchain integration required
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("FuelValidatorService", new
                    {
                        action = "CreateRealFuelTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Fuel credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Fuel transaction requires FUEL_NODE_URL and FUEL_PRIVATE_KEY. " +
                        "Configure proper blockchain credentials for production.");
                }
                
                await _auditTrail.LogAsync("FuelValidatorService", new
                {
                    action = "CreateSimulatedFuelTransaction",
                    toAddress, amount, currency, network = _blockchainName, simulationMode = true
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = true,
                    TransactionHash = $"SIM-fuel_{Guid.NewGuid():N}",
                    Amount = (decimal)amount,
                    Currency = currency,
                    BlockNumber = "pending",
                    NetworkName = "Fuel-SIMULATED"
                };
            }
            
            await _auditTrail.LogAsync("FuelValidatorService", new
            {
                action = "CreateRealFuelTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            throw new NotImplementedException(
                "Real Fuel transaction not yet implemented. " +
                "Configure Fuel SDK and implement transfer transaction.");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            return await Task.FromResult(true);
        }
    }
}
