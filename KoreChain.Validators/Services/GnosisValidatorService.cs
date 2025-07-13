using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IGnosisValidatorService
    {
        Task<ValidatorTransactionResult> CreateGnosisTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class GnosisValidatorService : BaseEVMValidatorService, IGnosisValidatorService
    {
        private readonly string _usdtContractAddress = "0x4ECaBa5870353805a9F068101A40E0f32ed605C6";

        public GnosisValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Gnosis:NodeUrl"] ?? "https://rpc.gnosischain.com",
                   configuration["KoreChain:Validators:Gnosis:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateGnosisTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x4ECaBa5870353805a9F068101A40E0f32ed605C6");
        }
    }
}
