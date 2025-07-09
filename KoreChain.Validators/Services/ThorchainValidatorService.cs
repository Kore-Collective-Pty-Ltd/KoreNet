using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IThorchainValidatorService
    {
        Task<ValidatorTransactionResult> CreateThorchainTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class ThorchainValidatorService : BaseNonEVMValidatorService, IThorchainValidatorService
    {
        public ThorchainValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Thorchain")
        {
        }

        public async Task<ValidatorTransactionResult> CreateThorchainTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateMockTransaction(toAddress, amount, currency);
        }
    }
}
