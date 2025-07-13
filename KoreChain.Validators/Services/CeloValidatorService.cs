using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface ICeloValidatorService
    {
        Task<ValidatorTransactionResult> CreateCeloTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class CeloValidatorService : BaseEVMValidatorService, ICeloValidatorService
    {
        private readonly string _usdtContractAddress = "0x48065fbBE25f71C9282ddf5e1cD6D6A887483D5e";

        public CeloValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Celo:NodeUrl"] ?? "https://forno.celo.org",
                   configuration["KoreChain:Validators:Celo:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateCeloTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x48065fbBE25f71C9282ddf5e1cD6D6A887483D5e");
        }
    }
}
