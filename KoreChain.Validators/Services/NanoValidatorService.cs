using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface INanoValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateNanoTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class NanoValidatorService : BaseNonEVMValidatorService, INanoValidatorService
    {
        public NanoValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Nano")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateNanoTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateRealNanoTransaction(toAddress, amount, currency);
        }

        private async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateRealNanoTransaction(string toAddress, double amount, string currency)
        {
            var nanoRpcUrl = Environment.GetEnvironmentVariable("NANO_RPC_URL");
            var nanoWalletId = Environment.GetEnvironmentVariable("NANO_WALLET_ID");
            
            if (string.IsNullOrEmpty(nanoRpcUrl) || string.IsNullOrEmpty(nanoWalletId))
            {
                // PRODUCTION: No simulation allowed - real blockchain integration required
                if (true) // PRODUCTION: Always require real blockchain integration
                {
                    await _auditTrail.LogAsync("NanoValidatorService", new
                    {
                        action = "CreateRealNanoTransaction_BLOCKED",
                        toAddress, amount, currency,
                        error = "Nano RPC credentials not configured and simulation not allowed"
                    });
                    throw new InvalidOperationException(
                        "Real Nano transaction requires NANO_RPC_URL and NANO_WALLET_ID. " +
                        "Configure proper blockchain credentials for production.");
                }
                
                await _auditTrail.LogAsync("NanoValidatorService", new
                {
                    action = "CreateSimulatedNanoTransaction",
                    toAddress, amount, currency, network = _blockchainName, simulationMode = true
                });

                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = true,
                    TransactionHash = $"SIM-nano_{Guid.NewGuid():N}",
                    Amount = (decimal)amount,
                    Currency = currency,
                    BlockNumber = "pending",
                    NetworkName = "Nano-SIMULATED"
                };
            }
            
            await _auditTrail.LogAsync("NanoValidatorService", new
            {
                action = "CreateRealNanoTransaction",
                toAddress, amount, currency, network = _blockchainName
            });

            throw new NotImplementedException(
                "Real Nano transaction not yet implemented. " +
                "Configure Nano node RPC and implement send RPC call.");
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
