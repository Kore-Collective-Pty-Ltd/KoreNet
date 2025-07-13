using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IMantleValidatorService
    {
        Task<ValidatorTransactionResult> CreateMantleTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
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

        public async Task<ValidatorTransactionResult> CreateMantleTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x201EBa5CC46D216Ce6DC03F6a759e8E766e956aE");
        }
    }
}
