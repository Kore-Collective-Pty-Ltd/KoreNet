using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IOasisValidatorService
    {
        Task<ValidatorTransactionResult> CreateOasisTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class OasisValidatorService : BaseEVMValidatorService, IOasisValidatorService
    {
        private readonly string _usdtContractAddress = "0xdC19A122e268128B5eE20366299fc7b5b199C8e3";

        public OasisValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Oasis:NodeUrl"] ?? "https://emerald.oasis.dev",
                   configuration["KoreChain:Validators:Oasis:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateOasisTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xdC19A122e268128B5eE20366299fc7b5b199C8e3");
        }
    }
}
