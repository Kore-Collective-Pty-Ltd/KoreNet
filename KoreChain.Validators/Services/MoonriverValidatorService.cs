using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IMoonriverValidatorService
    {
        Task<ValidatorTransactionResult> CreateMoonriverTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class MoonriverValidatorService : BaseEVMValidatorService, IMoonriverValidatorService
    {
        private readonly string _usdtContractAddress = "0xB44a9B6905aF7c801311e8F4E76932ee959c663C";

        public MoonriverValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Moonriver:NodeUrl"] ?? "https://rpc.api.moonriver.moonbeam.network",
                   configuration["KoreChain:Validators:Moonriver:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateMoonriverTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xB44a9B6905aF7c801311e8F4E76932ee959c663C");
        }
    }
}
