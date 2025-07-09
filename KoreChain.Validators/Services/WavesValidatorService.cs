using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IWavesValidatorService
    {
        Task<ValidatorTransactionResult> CreateWavesTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class WavesValidatorService : BaseNonEVMValidatorService, IWavesValidatorService
    {
        public WavesValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Waves")
        {
        }

        public async Task<ValidatorTransactionResult> CreateWavesTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateMockTransaction(toAddress, amount, currency);
        }
    }
}
