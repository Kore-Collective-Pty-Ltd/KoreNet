using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IMaticPlasmaValidatorService
    {
        Task<ValidatorTransactionResult> CreateMaticPlasmaTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class MaticPlasmaValidatorService : BaseEVMValidatorService, IMaticPlasmaValidatorService
    {
        private readonly string _usdtContractAddress = "0xc2132D05D31c914a87C6611C10748AEb04B58e8F";

        public MaticPlasmaValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:MaticPlasma:NodeUrl"] ?? "https://rpc-mainnet.matic.network",
                   configuration["KoreChain:Validators:MaticPlasma:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateMaticPlasmaTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xc2132D05D31c914a87C6611C10748AEb04B58e8F");
        }
    }
}
