using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IHarmonyValidatorService
    {
        Task<ValidatorTransactionResult> CreateHarmonyTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class HarmonyValidatorService : BaseEVMValidatorService, IHarmonyValidatorService
    {
        private readonly string _usdtContractAddress = "0x3C2B8Be99c50593081EAA2A724F0B8285F5aba8f";

        public HarmonyValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Harmony:NodeUrl"] ?? "https://api.harmony.one",
                   configuration["KoreChain:Validators:Harmony:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateHarmonyTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x3C2B8Be99c50593081EAA2A724F0B8285F5aba8f");
        }
    }
}
