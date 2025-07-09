using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IArbitrumOneValidatorService
    {
        Task<ValidatorTransactionResult> CreateArbitrumOneTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class ArbitrumOneValidatorService : BaseEVMValidatorService, IArbitrumOneValidatorService
    {
        private readonly string _usdtContractAddress = "0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9";

        public ArbitrumOneValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:ArbitrumOne:NodeUrl"] ?? "https://arb1.arbitrum.io/rpc",
                   configuration["KoreChain:Validators:ArbitrumOne:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateArbitrumOneTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9");
        }
    }
}
