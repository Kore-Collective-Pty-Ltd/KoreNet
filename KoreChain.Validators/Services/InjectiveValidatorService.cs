using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IInjectiveValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateInjectiveTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class InjectiveValidatorService : BaseNonEVMValidatorService, IInjectiveValidatorService
    {
        public InjectiveValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Injective")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateInjectiveTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealInjectiveTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealInjectiveTransaction(string toAddress, double amount, string currency)
        {
            var injectiveGrpcUrl = Environment.GetEnvironmentVariable("INJECTIVE_GRPC_URL");
            var injectivePrivateKey = Environment.GetEnvironmentVariable("INJECTIVE_PRIVATE_KEY");
            
            if (string.IsNullOrEmpty(injectiveGrpcUrl) || string.IsNullOrEmpty(injectivePrivateKey))
            {
                // PRODUCTION: No simulation allowed - real blockchain integration required
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("InjectiveValidatorService", new
                    {
                        action = "CreateRealInjectiveTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Injective credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Injective transaction requires INJECTIVE_GRPC_URL and INJECTIVE_PRIVATE_KEY. " +
                        "Configure proper blockchain credentials for production.");
                }
                
                await _auditTrail.LogAsync("InjectiveValidatorService", new
                {
                    action = "CreateSimulatedInjectiveTransaction",
                    toAddress, amount, currency, network = _blockchainName, simulationMode = true
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = true,
                    TransactionHash = $"SIM-injective_{Guid.NewGuid():N}",
                    Amount = (decimal)amount,
                    Currency = currency,
                    BlockNumber = "pending",
                    NetworkName = "Injective-SIMULATED"
                };
            }
            
            await _auditTrail.LogAsync("InjectiveValidatorService", new
            {
                action = "CreateRealInjectiveTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            throw new NotImplementedException(
                "Real Injective transaction not yet implemented. " +
                "Configure Injective SDK and implement INJ transfer.");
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
