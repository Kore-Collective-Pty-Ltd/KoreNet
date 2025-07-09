using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IOmgNetworkValidatorService
    {
        Task<ValidatorTransactionResult> CreateOmgNetworkTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class OmgNetworkValidatorService : BaseEVMValidatorService, IOmgNetworkValidatorService
    {
        private readonly string _usdtContractAddress = "0x0000000000000000000000000000000000000000";

        public OmgNetworkValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:OmgNetwork:NodeUrl"] ?? "https://mainnet.omg.network",
                   configuration["KoreChain:Validators:OmgNetwork:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateOmgNetworkTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x0000000000000000000000000000000000000000");
        }
    }
}
