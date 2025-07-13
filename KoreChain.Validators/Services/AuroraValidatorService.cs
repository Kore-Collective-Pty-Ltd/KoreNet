using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IAuroraValidatorService
    {
        Task<ValidatorTransactionResult> CreateAuroraTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class AuroraValidatorService : BaseEVMValidatorService, IAuroraValidatorService
    {
        private readonly string _usdtContractAddress = "0x4988a896b1227218e4A686fdE5EabdcAbd91571f";

        public AuroraValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Aurora:NodeUrl"] ?? "https://mainnet.aurora.dev",
                   configuration["KoreChain:Validators:Aurora:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateAuroraTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x4988a896b1227218e4A686fdE5EabdcAbd91571f");
        }
    }
}
