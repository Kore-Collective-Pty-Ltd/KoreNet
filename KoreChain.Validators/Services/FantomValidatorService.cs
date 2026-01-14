using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IFantomValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateFantomTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class FantomValidatorService : BaseEVMValidatorService, IFantomValidatorService
    {
        private readonly string _usdtContractAddress = "0x04068DA6C83AFCFA0e13ba15A6696662335D5B75";

        public FantomValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption,
                   configuration["KoreChain:Validators:Fantom:NodeUrl"] ?? "https://rpc.ftm.tools",
                   "250")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateFantomTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, _usdtContractAddress);
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash)
        {
            if (string.IsNullOrWhiteSpace(txHash))
            {
                return new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = false,
                    Error = "Transaction hash cannot be null or empty"
                };
            }
            await Task.CompletedTask;
            // PRODUCTION: Transaction validation requires real Fantom blockchain RPC query
            throw new InvalidOperationException(
                $"Transaction validation requires real Fantom blockchain RPC query. " +
                $"TxHash: {txHash}. " +
                "No simulated Success=true validation results allowed in production.");
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            await Task.CompletedTask;
            // PRODUCTION: Validator status check requires real Fantom node health check
            throw new InvalidOperationException(
                "Validator status check requires real Fantom node health check. " +
                "No hardcoded true values allowed in production.");
        }
    }
}
