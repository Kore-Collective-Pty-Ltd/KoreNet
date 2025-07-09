using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IModeValidatorService
    {
        Task<ValidatorTransactionResult> CreateModeTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class ModeValidatorService : BaseEVMValidatorService, IModeValidatorService
    {
        private readonly string _usdtContractAddress = "0xd988097fb8612cc24eeC14542bC03424c656005f";

        public ModeValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Mode:NodeUrl"] ?? "https://mainnet.mode.network",
                   configuration["KoreChain:Validators:Mode:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateModeTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xd988097fb8612cc24eeC14542bC03424c656005f");
        }
    }
}
