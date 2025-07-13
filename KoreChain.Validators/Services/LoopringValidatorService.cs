using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface ILoopringValidatorService
    {
        Task<ValidatorTransactionResult> CreateLoopringTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class LoopringValidatorService : BaseEVMValidatorService, ILoopringValidatorService
    {
        private readonly string _usdtContractAddress = "0x0000000000000000000000000000000000000000";

        public LoopringValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Loopring:NodeUrl"] ?? "https://api3.loopring.io",
                   configuration["KoreChain:Validators:Loopring:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateLoopringTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x0000000000000000000000000000000000000000");
        }
    }
}
