using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IStellarValidatorService
    {
        Task<ValidatorTransactionResult> CreateStellarTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class StellarValidatorService : BaseNonEVMValidatorService, IStellarValidatorService
    {
        public StellarValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Stellar")
        {
        }

        public async Task<ValidatorTransactionResult> CreateStellarTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateMockTransaction(toAddress, amount, currency);
        }
    }
}
