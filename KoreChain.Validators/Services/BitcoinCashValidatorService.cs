using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IBitcoinCashValidatorService
    {
        Task<ValidatorTransactionResult> CreateBitcoinCashTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class BitcoinCashValidatorService : BaseNonEVMValidatorService, IBitcoinCashValidatorService
    {
        public BitcoinCashValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "BitcoinCash")
        {
        }

        public async Task<ValidatorTransactionResult> CreateBitcoinCashTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateMockTransaction(toAddress, amount, currency);
        }
    }
}
