using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IStarknetValidatorService
    {
        Task<ValidatorTransactionResult> CreateStarknetTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class StarknetValidatorService : BaseNonEVMValidatorService, IStarknetValidatorService
    {
        public StarknetValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Starknet")
        {
        }

        public async Task<ValidatorTransactionResult> CreateStarknetTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateMockTransaction(toAddress, amount, currency);
        }
    }
}
