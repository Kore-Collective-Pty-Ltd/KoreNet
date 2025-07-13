using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface ICartesiValidatorService
    {
        Task<ValidatorTransactionResult> CreateCartesiTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class CartesiValidatorService : BaseEVMValidatorService, ICartesiValidatorService
    {
        private readonly string _usdtContractAddress = "0x0000000000000000000000000000000000000000";

        public CartesiValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Cartesi:NodeUrl"] ?? "https://rpc.cartesi.io",
                   configuration["KoreChain:Validators:Cartesi:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateCartesiTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0x0000000000000000000000000000000000000000");
        }
    }
}
