using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IBlastValidatorService
    {
        Task<ValidatorTransactionResult> CreateBlastTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class BlastValidatorService : BaseEVMValidatorService, IBlastValidatorService
    {
        private readonly string _usdtContractAddress = "0x4300000000000000000000000000000000000003";

        public BlastValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Blast:NodeUrl"] ?? "https://rpc.blast.io",
                   configuration["KoreChain:Validators:Blast:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateBlastTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x4300000000000000000000000000000000000003");
        }
    }
}
