using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface ITaikoValidatorService
    {
        Task<ValidatorTransactionResult> CreateTaikoTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class TaikoValidatorService : BaseEVMValidatorService, ITaikoValidatorService
    {
        private readonly string _usdtContractAddress = "0x07d83526730c7438048D55A4fc0b850e14612bb1";

        public TaikoValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Taiko:NodeUrl"] ?? "https://rpc.mainnet.taiko.xyz",
                   configuration["KoreChain:Validators:Taiko:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateTaikoTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x07d83526730c7438048D55A4fc0b850e14612bb1");
        }
    }
}
