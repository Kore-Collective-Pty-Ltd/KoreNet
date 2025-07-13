using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IInternetComputerValidatorService
    {
        Task<ValidatorTransactionResult> CreateInternetComputerTransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }

    public class InternetComputerValidatorService : BaseNonEVMValidatorService, IInternetComputerValidatorService
    {
        public InternetComputerValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, "InternetComputer")
        {
        }

        public async Task<ValidatorTransactionResult> CreateInternetComputerTransactionAsync(string toAddress, double amount, string currency)
        {
            return await CreateMockTransaction(toAddress, amount, currency);
        }
    }
}
