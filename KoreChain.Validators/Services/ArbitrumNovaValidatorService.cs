using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IArbitrumNovaValidatorService
    {
        Task<ValidatorTransactionResult> CreateArbitrumNovaTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class ArbitrumNovaValidatorService : BaseEVMValidatorService, IArbitrumNovaValidatorService
    {
        private readonly string _usdtContractAddress = "0x750ba8b76187092B0D1E87E28daaf484d1b5273b";

        public ArbitrumNovaValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:ArbitrumNova:NodeUrl"] ?? "https://nova.arbitrum.io/rpc",
                   configuration["KoreChain:Validators:ArbitrumNova:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateArbitrumNovaTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x750ba8b76187092B0D1E87E28daaf484d1b5273b");
        }
    }
}
