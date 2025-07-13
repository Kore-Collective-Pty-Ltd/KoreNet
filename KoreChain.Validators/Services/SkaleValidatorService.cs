using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface ISkaleValidatorService
    {
        Task<ValidatorTransactionResult> CreateSkaleTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class SkaleValidatorService : BaseEVMValidatorService, ISkaleValidatorService
    {
        private readonly string _usdtContractAddress = "0x0000000000000000000000000000000000000000";

        public SkaleValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Skale:NodeUrl"] ?? "https://mainnet.skalenodes.com",
                   configuration["KoreChain:Validators:Skale:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateSkaleTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x0000000000000000000000000000000000000000");
        }
    }
}
