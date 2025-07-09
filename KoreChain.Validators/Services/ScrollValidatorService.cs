using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IScrollValidatorService
    {
        Task<ValidatorTransactionResult> CreateScrollTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class ScrollValidatorService : BaseEVMValidatorService, IScrollValidatorService
    {
        private readonly string _usdtContractAddress = "0xf55BEC9cafDbE8730f096Aa55dad6D22d44099Df";

        public ScrollValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Scroll:NodeUrl"] ?? "https://rpc.scroll.io",
                   configuration["KoreChain:Validators:Scroll:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateScrollTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xf55BEC9cafDbE8730f096Aa55dad6D22d44099Df");
        }
    }
}
