using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IOptimismMainnetValidatorService
    {
        Task<ValidatorTransactionResult> CreateOptimismMainnetTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class OptimismMainnetValidatorService : BaseEVMValidatorService, IOptimismMainnetValidatorService
    {
        private readonly string _usdtContractAddress = "0x94b008aA00579c1307B0EF2c499aD98a8ce58e58";

        public OptimismMainnetValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:OptimismMainnet:NodeUrl"] ?? "https://mainnet.optimism.io",
                   configuration["KoreChain:Validators:OptimismMainnet:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateOptimismMainnetTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x94b008aA00579c1307B0EF2c499aD98a8ce58e58");
        }
    }
}
