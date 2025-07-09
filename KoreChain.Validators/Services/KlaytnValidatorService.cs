using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IKlaytnValidatorService
    {
        Task<ValidatorTransactionResult> CreateKlaytnTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class KlaytnValidatorService : BaseEVMValidatorService, IKlaytnValidatorService
    {
        private readonly string _usdtContractAddress = "0xcee8faf64bb97a73bb51e115aa89c17ffa8dd167";

        public KlaytnValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, configuration["KoreChain:Validators:Klaytn:NodeUrl"] ?? "https://public-node-api.klaytnapi.com/v1/cypress",
                   configuration["KoreChain:Validators:Klaytn:PrivateKey"])
        {
        }

        public async Task<ValidatorTransactionResult> CreateKlaytnTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateStandardEVMTransaction(toAddress, amount, currency, "0xcee8faf64bb97a73bb51e115aa89c17ffa8dd167");
        }
    }
}
