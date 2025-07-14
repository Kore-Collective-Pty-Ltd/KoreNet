using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IBaseValidatorService
    {
        Task<ValidatorTransactionResult> CreateBaseTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class BaseValidatorService : BaseEVMValidatorService, IBaseValidatorService
    {
        private readonly string _usdtContractAddress = "0xfde4C96c8593536E31F229EA8f37b2ADa2699bb2";

        public BaseValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Base", 
                   configuration["KoreChain:Validators:Base:NodeUrl"] ?? "https://mainnet.base.org",
                   configuration["KoreChain:Validators:Base:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateBaseTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xfde4C96c8593536E31F229EA8f37b2ADa2699bb2");
        }
    }
}
