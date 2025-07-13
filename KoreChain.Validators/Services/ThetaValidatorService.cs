using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IThetaValidatorService
    {
        Task<ValidatorTransactionResult> CreateThetaTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class ThetaValidatorService : BaseEVMValidatorService, IThetaValidatorService
    {
        private readonly string _usdtContractAddress = "0x0000000000000000000000000000000000000000";

        public ThetaValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Theta:NodeUrl"] ?? "https://eth-rpc-api.thetatoken.org/rpc",
                   configuration["KoreChain:Validators:Theta:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateThetaTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x0000000000000000000000000000000000000000");
        }
    }
}
