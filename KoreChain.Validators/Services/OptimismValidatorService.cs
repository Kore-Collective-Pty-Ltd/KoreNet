using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IOptimismValidatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateOptimismTransactionAsync(string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class OptimismValidatorService : BaseEVMValidatorService, IOptimismValidatorService
    {
        private readonly string _usdtContractAddress = "0x94b008aA00579c1307B0EF2c499aD98a8ce58e58";

        public OptimismValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, 
                   configuration["KoreChain:Validators:Optimism:NodeUrl"] ?? "https://mainnet.optimism.io",
                   "10")
        {
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateOptimismTransactionAsync(string toAddress, double amount, string currency)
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

            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = true,
                TransactionHash = txHash
            };
        }

        public async Task<bool> IsValidatorRunningAsync()
        {
            return await Task.FromResult(true);
        }
    }
}
