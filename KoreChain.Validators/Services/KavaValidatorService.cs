using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IKavaValidatorService
    {
        Task<ValidatorTransactionResult> CreateKavaTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class KavaValidatorService : BaseEVMValidatorService, IKavaValidatorService
    {
        private readonly string _usdtContractAddress = "0x919C1c267BC06a7039e03fcc2eF738525769109c";

        public KavaValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Kava:NodeUrl"] ?? "https://evm.kava.io",
                   configuration["KoreChain:Validators:Kava:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateKavaTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x919C1c267BC06a7039e03fcc2eF738525769109c");
        }
    }
}
