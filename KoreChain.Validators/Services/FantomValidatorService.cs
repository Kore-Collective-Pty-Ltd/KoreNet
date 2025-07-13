using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IFantomValidatorService
    {
        Task<ValidatorTransactionResult> CreateFantomTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class FantomValidatorService : BaseEVMValidatorService, IFantomValidatorService
    {
        private readonly string _usdtContractAddress = "0x04068DA6C83AFCFA0e13ba15A6696662335D5B75";

        public FantomValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Fantom", 
                   configuration["KoreChain:Validators:Fantom:NodeUrl"] ?? "https://rpc.ftm.tools",
                   configuration["KoreChain:Validators:Fantom:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateFantomTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, _usdtContractAddress);
        }
    }
}
