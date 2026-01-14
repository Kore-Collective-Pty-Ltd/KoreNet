using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IModeValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateModeTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class ModeValidatorService : BaseEVMValidatorService, IModeValidatorService
    {
        private readonly string _usdtContractAddress = "0xd988097fb8612cc24eeC14542bC03424c656005f";

        public ModeValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Mode:NodeUrl"] ?? "https://mainnet.mode.network",
                   configuration["KoreChain:Validators:Mode:PrivateKey"])
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateModeTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xd988097fb8612cc24eeC14542bC03424c656005f");
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult { Success = false, Error = "Transaction hash cannot be null or empty" };
            }
            await Task.CompletedTask;
            // PRODUCTION: Transaction validation requires real Mode blockchain RPC query
            throw new InvalidOperationException(
                $"Transaction validation requires real Mode blockchain RPC query. " +
                $"TxHash: {txHash}. " +
                "No simulated Success=true validation results allowed in production.");
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            await Task.CompletedTask;
            // PRODUCTION: Validator status check requires real Mode node health check
            throw new InvalidOperationException(
                "Validator status check requires real Mode node health check. " +
                "No hardcoded true values allowed in production.");
        }
    }
}
