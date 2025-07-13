using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface ITezosValidatorService
    {
        Task<ValidatorTransactionResult> CreateTezosTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class TezosValidatorService : BaseNonEVMValidatorService, ITezosValidatorService
    {
        public TezosValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "Tezos")
        {
        }

        public async Task<ValidatorTransactionResult> CreateTezosTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateMockTransaction(toAddress, amount, currency);
        }
    }
}
