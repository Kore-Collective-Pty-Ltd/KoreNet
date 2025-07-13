using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IMetisValidatorService
    {
        Task<ValidatorTransactionResult> CreateMetisTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class MetisValidatorService : BaseEVMValidatorService, IMetisValidatorService
    {
        private readonly string _usdtContractAddress = "0xbB06DCA3AE6887fAbF931640f67cab3e3a16F4dC";

        public MetisValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Metis:NodeUrl"] ?? "https://andromeda.metis.io/?owner=1088",
                   configuration["KoreChain:Validators:Metis:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateMetisTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xbB06DCA3AE6887fAbF931640f67cab3e3a16F4dC");
        }
    }
}
