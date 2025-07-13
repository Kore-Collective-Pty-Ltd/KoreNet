using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IFraxValidatorService
    {
        Task<ValidatorTransactionResult> CreateFraxTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class FraxValidatorService : BaseEVMValidatorService, IFraxValidatorService
    {
        private readonly string _usdtContractAddress = "0xFc00000000000000000000000000000000000001";

        public FraxValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Frax:NodeUrl"] ?? "https://rpc.frax.com",
                   configuration["KoreChain:Validators:Frax:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateFraxTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xFc00000000000000000000000000000000000001");
        }
    }
}
