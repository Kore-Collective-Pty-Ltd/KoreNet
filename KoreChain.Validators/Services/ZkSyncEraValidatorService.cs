using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IZkSyncEraValidatorService
    {
        Task<ValidatorTransactionResult> CreateZkSyncEraTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class ZkSyncEraValidatorService : BaseEVMValidatorService, IZkSyncEraValidatorService
    {
        private readonly string _usdtContractAddress = "0x493257fD37EDB34451f62EDf8D2a0C418852bA4C";

        public ZkSyncEraValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "ZkSyncEra",
                   configuration["KoreChain:Validators:ZkSyncEra:NodeUrl"] ?? "https://mainnet.era.zksync.io",
                   configuration["KoreChain:Validators:ZkSyncEra:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateZkSyncEraTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x493257fD37EDB34451f62EDf8D2a0C418852bA4C");
        }
    }
}
