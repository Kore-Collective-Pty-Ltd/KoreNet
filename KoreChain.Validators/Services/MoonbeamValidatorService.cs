using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IMoonbeamValidatorService
    {
        Task<ValidatorTransactionResult> CreateMoonbeamTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class MoonbeamValidatorService : BaseEVMValidatorService, IMoonbeamValidatorService
    {
        private readonly string _usdtContractAddress = "0xFFFFFFfFea09FB06d082fd1275CD48b191cbCD1d";

        public MoonbeamValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Moonbeam", 
                   configuration["KoreChain:Validators:Moonbeam:NodeUrl"] ?? "https://rpc.api.moonbeam.network",
                   configuration["KoreChain:Validators:Moonbeam:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateMoonbeamTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, _usdtContractAddress);
        }
    }
}
