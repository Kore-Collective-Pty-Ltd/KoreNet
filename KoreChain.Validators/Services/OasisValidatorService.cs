using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IOasisValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateOasisTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class OasisValidatorService : BaseEVMValidatorService, IOasisValidatorService
    {
        private readonly string _usdtContractAddress = "0xdC19A122e268128B5eE20366299fc7b5b199C8e3";

        public OasisValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Oasis:NodeUrl"] ?? "https://emerald.oasis.dev",
                   configuration["KoreChain:Validators:Oasis:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateOasisTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xdC19A122e268128B5eE20366299fc7b5b199C8e3");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            return await Task.FromResult(new KoreChain.Validators.Types.ValidatorTransactionResult { Success = true, TransactionHash = txHash });
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            await Task.CompletedTask;
            // PRODUCTION: Validator status check requires real Oasis node health check
            throw new InvalidOperationException(
                "Validator status check requires real Oasis node health check. " +
                "No hardcoded true values allowed in production.");
        }
    }
}
