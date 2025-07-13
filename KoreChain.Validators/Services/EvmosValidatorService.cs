using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IEvmosValidatorService
    {
        Task<ValidatorTransactionResult> CreateEvmosTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class EvmosValidatorService : BaseEVMValidatorService, IEvmosValidatorService
    {
        private readonly string _usdtContractAddress = "0xc2132D05D31c914a87C6611C10748AEb04B58e8F";

        public EvmosValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Evmos:NodeUrl"] ?? "https://eth.bd.evmos.org:8545",
                   configuration["KoreChain:Validators:Evmos:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateEvmosTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xc2132D05D31c914a87C6611C10748AEb04B58e8F");
        }
    }
}
