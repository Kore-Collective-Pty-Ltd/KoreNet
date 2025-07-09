using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IOptimismValidatorService
    {
        Task<ValidatorTransactionResult> CreateOptimismTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class OptimismValidatorService : BaseEVMValidatorService, IOptimismValidatorService
    {
        private readonly string _usdtContractAddress = "0x94b008aA00579c1307B0EF2c499aD98a8ce58e58";

        public OptimismValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Optimism", 
                   configuration["KoreChain:Validators:Optimism:NodeUrl"] ?? "https://mainnet.optimism.io",
                   configuration["KoreChain:Validators:Optimism:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateOptimismTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, _usdtContractAddress);
        }
    }
}
