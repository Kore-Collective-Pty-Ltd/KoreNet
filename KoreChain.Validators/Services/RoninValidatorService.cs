using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IRoninValidatorService
    {
        Task<ValidatorTransactionResult> CreateRoninTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class RoninValidatorService : BaseEVMValidatorService, IRoninValidatorService
    {
        private readonly string _usdtContractAddress = "0x0B7007c13325C48911F73A2daD5FA5dCBf808aDc";

        public RoninValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Ronin:NodeUrl"] ?? "https://api.roninchain.com/rpc",
                   configuration["KoreChain:Validators:Ronin:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateRoninTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x0B7007c13325C48911F73A2daD5FA5dCBf808aDc");
        }
    }
}
