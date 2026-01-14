using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IMantleValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateMantleTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class MantleValidatorService : BaseEVMValidatorService, IMantleValidatorService
    {
        private readonly string _usdtContractAddress = "0x201EBa5CC46D216Ce6DC03F6a759e8E766e956aE";

        public MantleValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Mantle:NodeUrl"] ?? "https://rpc.mantle.xyz",
                   configuration["KoreChain:Validators:Mantle:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateMantleTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x201EBa5CC46D216Ce6DC03F6a759e8E766e956aE");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            await Task.CompletedTask;
            // PRODUCTION: Transaction validation requires real Mantle blockchain RPC query
            throw new InvalidOperationException(
                $"Transaction validation requires real Mantle blockchain RPC query. " +
                $"TxHash: {txHash}. " +
                "No simulated Success=true validation results allowed in production.");
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            await Task.CompletedTask;
            // PRODUCTION: Validator status check requires real Mantle node health check
            throw new InvalidOperationException(
                "Validator status check requires real Mantle node health check. " +
                "No hardcoded true values allowed in production.");
        }
    }
}
