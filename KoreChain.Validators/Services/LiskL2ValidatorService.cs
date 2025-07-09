using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface ILiskL2ValidatorService
    {
        Task<ValidatorTransactionResult> CreateLiskL2TransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class LiskL2ValidatorService : BaseEVMValidatorService, ILiskL2ValidatorService
    {
        private readonly string _usdtContractAddress = "0x05D032ac25d322df992303dCa074EE7392C117b9";

        public LiskL2ValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:LiskL2:NodeUrl"] ?? "https://rpc.api.lisk.com",
                   configuration["KoreChain:Validators:LiskL2:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateLiskL2TransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x05D032ac25d322df992303dCa074EE7392C117b9");
        }
    }
}
